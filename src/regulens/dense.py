"""BGE-M3 embedding and persistent Qdrant retrieval."""
from contextlib import contextmanager
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
import json
from math import isfinite
from time import perf_counter
from uuid import uuid4

from .retrieval_data import IndexStateError, KEYWORD_FIELDS, contextual_text, point_id, write_json
from .retrieval_models import ModelInferenceError, model_revision

WEIGHTS = "pytorch_model.bin"
SCHEMA_VERSION = 1


class VectorStoreError(RuntimeError):
    """The configured remote Qdrant operation failed."""


class Embedder:
    def __init__(self, models, config):
        self.models, self.config = models, config

    @property
    def identity(self):
        try:
            transformers_version = version("transformers")
        except PackageNotFoundError as exc:
            raise ModelInferenceError("Install requirements-stage03.txt in the regulens environment") from exc
        return {
            "name": self.config.name, "revision_sha256": model_revision(self.config.path, WEIGHTS),
            "max_length": self.config.max_length, "pooling": "cls", "l2_normalized": True,
            "dtype": "float16", "transformers": transformers_version, "context_format": 1,
        }

    def encode(self, texts, metrics=None):
        def vectors(torch, output):
            cls = output.last_hidden_state[:, 0].float()
            return torch.nn.functional.normalize(cls, p=2, dim=1)

        return self.models.run(self.config, "embedding", texts, vectors, metrics)


@contextmanager
def _remote_errors(url):
    from qdrant_client.http.exceptions import ApiException

    try:
        yield
    except (ApiException, OSError) as exc:
        raise VectorStoreError(f"Qdrant operation failed at {url}: {exc}") from exc


def _client(config):
    from qdrant_client import QdrantClient

    client = QdrantClient(url=config.url, timeout=config.timeout_seconds,
                          prefer_grpc=False, trust_env=False, check_compatibility=False)
    try:
        with _remote_errors(config.url):
            client.info()
    except BaseException:
        client.close()
        raise
    return client


def _identity(config, corpus, embedder):
    return {
        **corpus.identity, "schema_version": SCHEMA_VERSION,
        "collection": config.collection, "qdrant_url": config.url,
        "embedding": embedder.identity,
    }


def _read_manifest(config, identity):
    try:
        manifest = json.loads(config.manifest.read_text(encoding="utf-8"))
        if any(manifest.get(key) != value for key, value in identity.items()):
            raise IndexStateError("Dense manifest is stale. Run the Stage 03 index build")
        if not manifest["physical_collection"].startswith(config.collection + "__"):
            raise IndexStateError("Dense manifest refers to an unexpected Qdrant collection")
        return manifest
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise IndexStateError("Dense manifest is missing or unreadable. Run the Stage 03 index build") from exc


def _check_schema(client, manifest):
    from qdrant_client import models

    name = manifest["physical_collection"]
    if not client.collection_exists(name):
        raise IndexStateError("Published Qdrant collection is missing. Run the Stage 03 index build")
    info = client.get_collection(name)
    vector = info.config.params.vectors
    if (not isinstance(vector, models.VectorParams) or vector.size != manifest["dimension"]
            or vector.distance != models.Distance.COSINE
            or info.config.metadata != {"regulens": manifest}
            or any(field not in info.payload_schema
                   or info.payload_schema[field].data_type != models.PayloadSchemaType.KEYWORD
                   for field in KEYWORD_FIELDS)
            or client.count(name, exact=True).count != manifest["chunk_count"]):
        raise IndexStateError("Qdrant schema, metadata or point count differs from the dense manifest")
    return info


def _verify_points(client, manifest, chunks):
    name = manifest["physical_collection"]
    expected = {point_id(chunk["chunk_id"]): chunk for chunk in chunks}
    offset = None
    while True:
        points, offset = client.scroll(name, offset=offset, limit=128, with_payload=True, with_vectors=True)
        for point in points:
            if (expected.pop(str(point.id), None) != point.payload or not isinstance(point.vector, list)
                    or len(point.vector) != manifest["dimension"]
                    or not isfinite(norm_squared := sum(x * x for x in point.vector))
                    or abs(norm_squared - 1.0) > 0.001):
                raise IndexStateError(f"Qdrant point differs from the Stage 02 snapshot: {point.id}")
        if offset is None:
            break
    if expected:
        raise IndexStateError(f"Qdrant missing {len(expected)} expected points")


def build_dense(config, corpus, chunks, embedder):
    from qdrant_client import models

    identity = _identity(config, corpus, embedder)
    client = _client(config)
    try:
        with _remote_errors(config.url):
            try:
                current = _read_manifest(config, identity)
                _check_schema(client, current)
                _verify_points(client, current, chunks)
                return current, {"reused": True}
            except IndexStateError:
                pass

            started = perf_counter()
            timings = {}
            vectors = embedder.encode([contextual_text(chunk) for chunk in chunks], timings)
            dimension = len(vectors[0])
            if not dimension or len(vectors) != len(chunks) or any(len(v) != dimension for v in vectors):
                raise IndexStateError("Embedding response does not match the source corpus")
            name = f"{config.collection}__{corpus.path.name[:12]}_{uuid4().hex[:12]}"
            manifest = {
                **identity, "physical_collection": name, "dimension": dimension,
                "chunk_count": len(chunks),
                "built_at_utc": datetime.now(timezone.utc).isoformat(),
                "embedding_batch_size": config.embedding.batch_size,
            }
            client.create_collection(
                name, vectors_config=models.VectorParams(size=dimension, distance=models.Distance.COSINE),
                metadata={"regulens": manifest},
            )
            for field in KEYWORD_FIELDS:
                client.create_payload_index(name, field, models.PayloadSchemaType.KEYWORD, wait=True)
            for offset in range(0, len(chunks), 64):
                points = [
                    models.PointStruct(id=point_id(chunk["chunk_id"]), vector=vector, payload=chunk)
                    for chunk, vector in zip(chunks[offset:offset + 64], vectors[offset:offset + 64], strict=True)
                ]
                client.upsert(name, points, wait=True)
            _check_schema(client, manifest)
            _verify_points(client, manifest, chunks)
            write_json(config.manifest, manifest)
            timings.update(reused=False, total_ms=(perf_counter() - started) * 1000)
            return manifest, timings
    finally:
        client.close()


class DenseIndex:
    def __init__(self, config, corpus, embedder):
        self.config, self.embedder = config, embedder
        manifest = _read_manifest(config, _identity(config, corpus, embedder))
        client = _client(config)
        try:
            with _remote_errors(config.url):
                _check_schema(client, manifest)
        except BaseException:
            client.close()
            raise
        self.client, self.manifest = client, manifest

    def search(self, query, limit, filters, metrics=None):
        vector, = self.embedder.encode([query], metrics)
        return self.search_vector(vector, limit, filters, metrics)

    def search_vector(self, vector, limit, filters, metrics=None):
        from qdrant_client import models

        if len(vector) != self.manifest["dimension"]:
            raise IndexStateError("Query embedding dimension differs from the index")
        conditions = [models.FieldCondition(key=key, match=models.MatchValue(value=value))
                      for key, value in filters.items()]
        started = perf_counter()
        with _remote_errors(self.config.url):
            hits = self.client.query_points(
                self.manifest["physical_collection"], query=vector, limit=limit,
                query_filter=models.Filter(must=conditions) if conditions else None,
                with_payload=True, with_vectors=False,
            ).points
        if metrics is not None:
            metrics["qdrant_ms"] = (perf_counter() - started) * 1000
        return [(hit.payload, hit.score) for hit in hits]

    def verify(self, chunks):
        with _remote_errors(self.config.url):
            return _verify_points(self.client, self.manifest, chunks)

    def close(self):
        self.client.close()

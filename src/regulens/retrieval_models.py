"""Offline CUDA model loading and single-model GPU residency."""
from dataclasses import dataclass
from functools import lru_cache
import hashlib
from pathlib import Path
from threading import RLock
from time import perf_counter

from .retrieval_data import hash_file


class ModelInferenceError(RuntimeError):
    """Local model loading or CUDA inference failed."""


@lru_cache(maxsize=32)
def _fingerprint(files):
    digest = hashlib.sha256()
    for path, _size, _mtime in files:
        digest.update(path.name.encode("utf-8"))
        digest.update(bytes.fromhex(hash_file(path)))
    return digest.hexdigest()


def model_revision(path: Path, weights: str) -> str:
    names = ("config.json", "tokenizer.json", "tokenizer_config.json", weights)
    files = []
    try:
        for name in names:
            file = path / name
            stat = file.stat()
            files.append((file, stat.st_size, stat.st_mtime_ns))
        for name in ("special_tokens_map.json", "sentencepiece.bpe.model"):
            file = path / name
            if file.is_file():
                stat = file.stat()
                files.append((file, stat.st_size, stat.st_mtime_ns))
        return _fingerprint(tuple(files))
    except OSError as exc:
        raise ModelInferenceError(f"Incomplete or unreadable local checkpoint: {path}: {exc}") from exc


@dataclass
class CachedModel:
    tokenizer: object
    model: object


class CudaModels:
    def __init__(self):
        self.cache = {}
        self.active = None
        self.lock = RLock()

    def run(self, config, role, inputs, transform, metrics=None):
        try:
            import torch
            from transformers import AutoModel, AutoModelForSequenceClassification, AutoTokenizer
        except ImportError as exc:
            raise ModelInferenceError("Install CUDA PyTorch and the retrieval extra in the regulens environment") from exc
        with self.lock:
            try:
                if not torch.cuda.is_available():
                    raise ModelInferenceError("CUDA is unavailable in the regulens environment")
                if self.active is not None and self.active != role:
                    self.cache[self.active].model.to("cpu")
                    self.active = None
                    torch.cuda.empty_cache()

                torch.cuda.reset_peak_memory_stats()
                start = perf_counter()
                cold = role not in self.cache
                if cold:
                    if not config.path.is_dir():
                        raise ModelInferenceError(f"Missing local model directory: {config.path}")
                    is_reranker = role == "reranker"
                    factory = AutoModelForSequenceClassification if is_reranker else AutoModel
                    tokenizer = AutoTokenizer.from_pretrained(
                        config.path, local_files_only=True, trust_remote_code=False,
                    )
                    model = factory.from_pretrained(
                        config.path, local_files_only=True, trust_remote_code=False,
                        use_safetensors=is_reranker, dtype=torch.float16,
                    ).eval()
                    self.cache[role] = CachedModel(tokenizer, model)
                loaded = self.cache[role]
                load_ms = (perf_counter() - start) * 1000 if cold else 0.0

                start = perf_counter()
                transfer = self.active != role
                if transfer:
                    loaded.model.to("cuda")
                    torch.cuda.synchronize()
                    self.active = role
                transfer_ms = (perf_counter() - start) * 1000 if transfer else 0.0

                start = perf_counter()
                results = []
                with torch.inference_mode():
                    for offset in range(0, len(inputs), config.batch_size):
                        batch = inputs[offset:offset + config.batch_size]
                        tokens = loaded.tokenizer(
                            batch, padding=True, truncation=True, max_length=config.max_length,
                            return_tensors="pt",
                        ).to("cuda")
                        output = transform(torch, loaded.model(**tokens))
                        if not output.isfinite().all().item():
                            raise ModelInferenceError(f"{role} produced non-finite scores")
                        results.extend(output.cpu().tolist())
                if metrics is not None:
                    metrics[role] = {
                        "model_load_ms": load_ms, "gpu_transfer_ms": transfer_ms,
                        "inference_ms": (perf_counter() - start) * 1000,
                        "gpu": torch.cuda.get_device_name(),
                        "peak_allocated_mib": torch.cuda.max_memory_allocated() / 2**20,
                        "peak_reserved_mib": torch.cuda.max_memory_reserved() / 2**20,
                    }
                return results
            except (OSError, RuntimeError, ValueError) as exc:
                if isinstance(exc, ModelInferenceError):
                    raise
                # A failed device transfer can leave a partly resident module.
                failed = self.cache.pop(role, None)
                if failed is not None:
                    failed.model.to("cpu")
                if self.active == role:
                    self.active = None
                torch.cuda.empty_cache()
                raise ModelInferenceError(f"{role} failed using {config.path}: {exc}") from exc

    def close(self):
        with self.lock:
            if self.active is not None:
                import torch
                self.cache[self.active].model.to("cpu")
                self.active = None
                torch.cuda.empty_cache()
            self.cache.clear()

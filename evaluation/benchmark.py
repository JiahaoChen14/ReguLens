"""Select untouched upstream QA pairs and remap references against the active law."""
import json
from pathlib import Path
from collections import Counter

from pydantic import BaseModel
from regulens.external_benchmark import prepare, read_jsonl
from regulens.knowledge import CONSOLIDATED
from regulens.knowledge_build import ROOT
from regulens.retrieval_data import Corpus, hash_file

DATA = ROOT / "evaluation/datasets"
AUDIT = DATA / "candidate/v2"
RELEASE = DATA / "original_20260727.jsonl"
SPLIT_VERSION = "1.0.0-draft.3"
EXTERNAL = ROOT / "data/evaluation/external"


class Question(BaseModel):
    question_id: str
    split: str
    question: str
    reference: str
    type: str
    source_file: str
    gold_refs: list[str]
    evidence: list[str]
    ref_chunks: dict[str, list[str]]
    source_keys: list[str]
    document_version: str = "001.001.0"

    @property
    def answerable(self):
        return self.type != "unanswerable"


def build_cases(chunks):
    manifest = json.loads((AUDIT / "manifest.json").read_bytes())
    for name in ("audit.jsonl", "candidate.jsonl", "evidence.jsonl", "deleted.jsonl"):
        if hash_file(AUDIT / name) != manifest["outputs"][name]:
            raise ValueError(f"Changed Stage 12.3 source: {name}")
    if {r["chunk_id"] for r in read_jsonl(AUDIT / "deleted.jsonl")} & chunks.keys():
        raise ValueError("Snapshot still contains deleted provisions")
    _, pairs, mappings = prepare(EXTERNAL / "eu_ai_act_qa_original", EXTERNAL / "eu_ai_act_qa_bilingual",
                                ROOT / "tests/fixtures/external_benchmark", list(chunks.values()))
    decisions = {r["upstream"]["id"]: r for r in read_jsonl(AUDIT / "audit.jsonl")}
    splits = {r["group_id"]: r["split"] for r in read_jsonl(AUDIT / "candidate.jsonl")}
    source = DATA / f"agent_quality_v{SPLIT_VERSION}.jsonl"
    if verify_release(source)["dataset_version"] != SPLIT_VERSION:
        raise ValueError(f"Unexpected split source version: {source.name}")
    legacy = {r["upstream_question_id"]: r["split"] for r in read_jsonl(source)}
    refs = {"dev": set(), "test": set()}
    cases = []
    for pair, mapped in zip(pairs, mappings, strict=True):
        key = pair["question_id"]
        audit = decisions[key]
        refusal = pair["query_type"] == "unanswerable"
        if audit["decision"] != ("Out of Scope" if refusal else "Current Version Compatible"):
            continue
        if key == "x47":  # Art. 55(1) shares its atomic text with locked m10.
            continue
        split = splits[key]
        if legacy.get(key, split) != split or mapped["upstream_stale"] or mapped["status"] != (
                "diagnostic" if refusal else "mapped"):
            raise ValueError(f"Invalid split, version or evidence for {key}")
        groups = {ref["gold_ref"]: [c["chunk_id"] for c in ref["chunks"]] for ref in mapped["references"]}
        if list(groups) != pair["gold_refs"] or bool(groups) == refusal or not all(groups.values()):
            raise ValueError(f"Invalid reference mapping for {key}")
        refs[split].update(mapped["gold_chunk_ids"])
        cases.append(Question(question_id=key, question=pair["query_en"], reference=pair["reference"],
                              type=pair["query_type"], split=split, source_file=pair["source_file"],
                              evidence=pair["evidence"], gold_refs=pair["gold_refs"], ref_chunks=groups,
                              source_keys=audit["source_keys"]))
    if refs["dev"] & refs["test"] or len(cases) != len({q.question_id for q in cases}):
        raise ValueError("Cross-split evidence or duplicate question")
    return sorted(cases, key=lambda q: (q.split, q.question_id))


def load_cases(chunks, *, create=False):
    cases = build_cases(chunks)
    data = "".join(q.model_dump_json() + "\n" for q in cases).encode()
    if create and not RELEASE.exists():
        with RELEASE.open("xb") as stream:
            stream.write(data)
    if data != RELEASE.read_bytes():
        raise ValueError("Original QA or reference mapping changed. Use a new dataset version.")
    release = json.loads(RELEASE.with_suffix(".manifest.json").read_bytes())
    if (release["sha256"] != hash_file(RELEASE) or release["locked_test"] is not True
            or release["dataset_version"] != RELEASE.stem
            or release["split"] != {k: [q.question_id for q in cases if q.split == k] for k in ("dev", "test")}):
        raise ValueError("Frozen QA manifest mismatch")
    return cases


def verify_release(dataset):
    release = json.loads(dataset.with_suffix(".manifest.json").read_bytes())
    if release["locked_test"] is not True or release["sha256"] != hash_file(dataset):
        raise ValueError(f"Historical release mismatch: {dataset.name}")
    return release


def validate_releases():
    """Verify historical releases independently, never rebind their Gold."""
    for path in sorted(DATA.glob("agent_quality*.manifest.json")):
        dataset = path.with_name(path.name.removesuffix(".manifest.json") + ".jsonl")
        release = verify_release(dataset)
        yield release["dataset_version"], release["sha256"]


if __name__ == "__main__":
    corpus = Corpus.active()
    cases = load_cases({c["chunk_id"]: c for c in corpus.chunks()}, create=True)
    print(CONSOLIDATED, hash_file(RELEASE), Counter((q.split, q.type) for q in cases))
    for split in ("dev", "test"):
        print(split, *(q.question_id for q in cases if q.split == split))

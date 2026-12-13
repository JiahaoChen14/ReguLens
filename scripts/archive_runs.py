"""Build a new, reviewable snapshot of local runs. Never modify originals."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from audit_credentials import TOKEN

ROOT = Path("experiments/runs")
ARCHIVE_ROOT = Path("evaluation/runs")  # Historical member names
PRIVATE = re.compile(rb"(?i)\b[a-z]:[\\/]+(?:AI|users|home|program files)[\\/]|/home/[^/]+/|/Users/[^/]+/")
KEY = re.compile(rb'''(?i)api_key["']?\s*[:=]\s*["']?[\w-]{12,}''')


def digest(data):
    return sha256(data).hexdigest()


GROUPS = {"dev", "test", "pilot", "exploratory", "incomplete", "history"}


def archive_path(path):
    """Retain historical paths in the file index and ZIP members."""
    relative = path.relative_to(ROOT)
    if relative.parts[0] in GROUPS:
        relative = Path(*relative.parts[1:])
    return (ARCHIVE_ROOT / relative).as_posix()


def run_roots():
    for group in sorted(ROOT.iterdir()):
        if group.name in GROUPS:
            yield from sorted(group.iterdir())
        else:
            yield group


def capture(path, files):
    m = json.loads(path.read_bytes())
    record = {k: m[k] for k in ("started_at", "finished_at", "started_at_utc", "finished_at_utc",
              "split", "dataset_sha256", "dataset_version", "knowledge_snapshot", "agent_model",
              "git_commit", "git_dirty", "profile", "strategy", "model_options", "retrieval",
              "agent", "prompt_sha256", "question_ids") if k in m}
    record["source"] = archive_path(path.parent)
    record["manifest_sha256"] = files[archive_path(path)]["sha256"]
    if "observations" not in m or not isinstance(m["observations"], dict):
        record["status"] = "legacy/custom"
        return record
    ids = m["observations"]
    checks = [files.get(archive_path(path.parent / "observations" / (qid + ".json")), {}).get("sha256") == h
              for qid, h in ids.items()]
    record["observations_verified"] = sum(checks)
    record["status"] = "captured" if (all(checks) and ids and m.get("finished_at")
                                      and set(ids) == set(m["question_ids"])) else "incomplete"
    for label, sub in (("python", "codex/python"), ("codex", "codex/scores"), ("old_judge", "scores")):
        result = path.parent / sub / "results.json"
        if not result.exists():
            continue
        obj = json.loads(result.read_bytes())
        rows = obj["cases"]
        summary = obj["summary"]
        record[label] = {
            "linked": obj.get("manifest_sha256") == record["manifest_sha256"],
            "evaluator_sha256": obj.get("evaluator_sha256"),
            "reviews": sum(bool(r.get("judge")) for r in rows),
            "published_answerable": sum(r["answerable"] and r["status"] == "answered" for r in rows),
            "status": summary["status"], "citation_valid": summary["citation_valid"],
            "retrieval": summary["retrieval"]}
        if label != "python":
            record[label].update(correct_complete=summary["correct_complete"],
                                 correct_refusal=summary["correct_refusal"])
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    out = parser.parse_args().destination
    out.mkdir(parents=True, exist_ok=False)
    files, packs = {}, {}
    complete = {"20261212_145700", "20261212_171252", "20261213_141824",
                "20261213_163805", "20261213_170735", "20261213_172813"}
    for root in sorted(run_roots(), key=archive_path):
        compact = root.name.startswith(("baseline_", "dev_")) and not any(t in root.name for t in complete)
        paths = sorted(root.rglob("*")) if root.is_dir() else [root]
        pack = out / (root.name + ".zip")
        with ZipFile(pack, "x") as z:
            for p in paths:
                if not p.is_file() or "__pycache__" in p.parts:
                    continue
                data = p.read_bytes()
                item = files[archive_path(p)] = {"sha256": digest(data), "bytes": len(data)}
                if p.suffix not in {".json", ".jsonl", ".md", ".csv", ".py", ".toml"} or root.name == "custom":
                    item["excluded"] = "local-only"
                elif compact and ("observations" in p.parts or "tasks" in p.parts):
                    item["excluded"] = "indexed-only"
                elif TOKEN.search(data) or KEY.search(data) or PRIVATE.search(data):
                    item["excluded"] = "privacy"
                elif len(data) > 12_000_000 and "observations" not in p.parts:
                    item["excluded"] = "large-trace"
                else:
                    z.writestr(ZipInfo(Path(archive_path(p)).relative_to(ARCHIVE_ROOT).as_posix()), data, compress_type=ZIP_DEFLATED)
                    item["pack"] = pack.name
        if z.namelist():
            packs[pack.name] = digest(pack.read_bytes())
        else:
            pack.unlink()  # Empty ZIP just created in this new output directory.
    runs = [capture(p, files) for p in sorted(ROOT.rglob("manifest.json"), key=archive_path)]
    for name, obj in [("files", files), ("runs", runs), ("packs", packs)]:
        (out / (name + ".json")).write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()

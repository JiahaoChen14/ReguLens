"""Verify all distributed bytes. Optionally replay full captures in isolated copies."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ARCHIVE = Path(__file__).resolve().parents[1] / "experiments/archive"


def read(path):
    return json.loads(path.read_bytes())


def verify(replay=False):
    files = read(ARCHIVE / "files.json")
    expected = {name: row for name, row in files.items() if "pack" in row}
    for name, digest in read(ARCHIVE / "packs.json").items():
        path = ARCHIVE / name
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(name)
        with ZipFile(path) as archive, TemporaryDirectory() as tmp:
            for member in archive.namelist():
                item = expected.pop("evaluation/runs/" + member)
                if item["pack"] != name or sha256(archive.read(member)).hexdigest() != item["sha256"]:
                    raise ValueError(member)
            if replay and any("/observations/" in m for m in archive.namelist()):
                from evaluation import baseline
                archive.extractall(tmp)
                folder = Path(tmp) / path.stem
                scores = folder / "codex/scores/results.json"
                semantic = scores.exists()
                original = read(scores if semantic else folder / "codex/python/results.json")
                if baseline.main(["--replay" if semantic else "--prepare", str(folder)]):
                    raise ValueError("Replay failed " + name)
                report = next(folder.glob("reports/*/results.json"), scores if semantic else
                              folder / "codex/python/results.json")
                current = read(report)
                for metric in ("correct_complete", "citation_valid", "correct_refusal", "retrieval", "status"):
                    if original["summary"][metric] != current["summary"][metric]:
                        raise ValueError(f"{name} changed {metric}")
                print("Matched", name)
    if expected:
        raise ValueError("Missing archive members")
    print("Archive verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true")
    verify(parser.parse_args().replay)

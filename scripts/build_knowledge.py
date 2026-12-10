"""Build, validate, and publish the English knowledge snapshot."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from regulens.knowledge import active_snapshot, build
from regulens.legal_chunks import DEFAULT_HARD, DEFAULT_SOFT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--soft", type=int, default=DEFAULT_SOFT, help="Soft character threshold")
    parser.add_argument("--hard", type=int, default=DEFAULT_HARD, help="Hard character threshold")
    args = parser.parse_args()
    build(args.output, soft=args.soft, hard=args.hard)
    snapshot = active_snapshot(args.output)
    report = json.loads((snapshot / "build_report.json").read_text(encoding="utf-8"))
    stats = report["statistics"]
    print(f"Snapshot: {snapshot}")
    for doc in stats["documents"]:
        print(doc["celex"], doc["language"], "nodes:", doc["legal_nodes"], "chunks:", doc["chunks"]["count"])
    for key in ("chunks", "references", "issues"):
        print(f"{key}: {stats[key]}")


if __name__ == "__main__":
    main()

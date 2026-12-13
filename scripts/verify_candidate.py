"""Run the frozen candidate verifier against its own current.json in a temporary tree."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = Path("evaluation/datasets/candidate/v2")


def main():
    manifest = json.loads((ROOT / CANDIDATE / "manifest.json").read_bytes())
    files = {Path(name) for name in manifest["inputs"]}
    files.update(CANDIDATE / name for name in manifest["outputs"])
    files.add(CANDIDATE / "manifest.json")
    # The original verifier selects original annexes by position in the sorted XML list.
    files.update(p.relative_to(ROOT) for p in (ROOT / "data/raw/en/original").glob("*.0*.fmx.xml"))
    with TemporaryDirectory() as temp:
        work = Path(temp)
        for relative in files:
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("Invalid historical path")
            (work / relative).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, work / relative)
        (work / "data/processed/current.json").write_text(json.dumps({"snapshot": manifest["snapshot"]}))
        subprocess.run([sys.executable, "-B", "-X", "utf8", CANDIDATE / "build.py"], cwd=work, check=True)


if __name__ == "__main__":
    main()

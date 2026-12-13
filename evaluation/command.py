"""ReguLens Agent and frozen QA evaluation."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

import httpx

from . import baseline as base, cli
from .settings import object_digest


def compare(folders, reviewer="codex"):
    for folder in folders:
        manifest = folder / "manifest.json"
        m = json.loads(manifest.read_bytes())
        result = folder / reviewer / "scores/results.json"
        latest = folder / reviewer / "latest.json"
        if latest.exists():
            result = folder / "reports" / json.loads(latest.read_bytes())["report"] / "results.json"
        if not result.exists():
            result = folder / reviewer / "python/results.json"
        data = json.loads(result.read_bytes())
        if data["manifest_sha256"] != base.hash_file(manifest):
            raise ValueError("Report belongs to another manifest")
        key = [m[k] for k in ("split", "dataset_sha256", "question_ids", "knowledge_snapshot")]
        key.extend([m.get("run_mode"), data.get("reviewer"), data.get("evaluator_sha256")])
        summary = data["summary"]
        print(json.dumps(dict(run=folder.name, split=m["split"], mode=m.get("run_mode", "historical"),
                              cohort=object_digest(key), model=m["agent_model"]["model"],
                              strategy=m["strategy"], profile=m.get("profile"),
                              retrieval=object_digest(m["retrieval"]), prompts=object_digest(m["prompt_sha256"]),
                              commit=m.get("git_commit"), dirty=m.get("git_dirty"),
                              reviewer=data.get("reviewer"), status=summary["status"],
                              correct_complete=summary["correct_complete"], citation_valid=summary["citation_valid"]),
                         ensure_ascii=False))


def dispatch(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    ask = subs.add_parser("ask")
    ask.add_argument("question")
    base.options(ask)
    subs.add_parser("benchmark", add_help=False, help="Dev/Test capture and task export")
    subs.add_parser("prepare", help="Export Codex tasks without inference").add_argument("folder", type=Path)
    if argv and argv[0] == "legacy-replay":
        return base.main(["--legacy-replay", *argv[1:]])
    for name, help_text in (("evaluate", "Export Codex tasks or invoke a configured LLM"),
                            ("replay", "Score saved reviews offline"), ("compare", "Compare reports")):
        command = subs.add_parser(name, help=help_text)
        command.add_argument("--reviewer", choices=("codex", "llm"), default="codex")
        if name == "compare":
            command.add_argument("folders", type=Path, nargs="+")
        else:
            command.add_argument("folder", type=Path)
    subs.add_parser("validate")
    subs.add_parser("models")
    subs.add_parser("menu")
    check = subs.add_parser("check")
    base.options(check)
    if argv and argv[0] == "benchmark":
        return base.main(argv[1:])
    args = parser.parse_args(argv)
    if args.command == "menu":
        return cli.main()
    if args.command == "models":
        print(*cli.available_models(), sep="\n")
    elif args.command == "validate":
        from .benchmark import validate_releases
        for version, digest in validate_releases():
            print(version, digest)
        cases = base.load_cases({c["chunk_id"]: c for c in base.Corpus.active().chunks()})
        print(base.RELEASE.stem, base.hash_file(base.RELEASE), Counter(q.split for q in cases))
    elif args.command == "ask":
        cli.ask(args.question, args.model, **base.experiment(args))
    elif args.command == "compare":
        compare(args.folders, args.reviewer)
    elif args.command in ("evaluate", "replay"):
        return base.main(["--" + args.command, str(args.folder), "--reviewer", args.reviewer])
    elif args.command == "check":
        config = base.experiment(args)["config"]
        if args.profile != "configured":
            config = base.stage10_c(config)
        base.validate_mode(config, args.mode)
        with base.Retriever(config) as retriever:
            print("Indexes", *retriever.validate_indexes())
        credentials, _ = base.setup_model(args.provider, args.model, args.endpoint)
        with base.closing(base.ChatModel(*credentials)):
            print("Model configuration OK", args.provider, credentials[2])
    else:
        return base.main(["--" + args.command, str(args.folder)])
    return 0


def main(argv=None):
    try:
        return dispatch(sys.argv[1:] if argv is None else argv)
    except httpx.HTTPError as exc:
        print(type(exc).__name__, "Check endpoint and service", file=sys.stderr)
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        print(type(exc).__name__, str(exc), file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

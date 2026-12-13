"""Run a blinded Ollama review of the original Stage 12.2B Dev rows."""

import argparse
import hashlib
import json
import re
import urllib.request
from pathlib import Path
from typing import Literal

from pydantic import Field

from regulens.retrieval_data import hash_file

from .dataset import Record, Text, load_dataset, release_corpus


SOURCE = Path("evaluation/datasets/agent_quality_v1.jsonl")
OUTPUT = Path("evaluation/annotation/dev")
PROMPT = Path("evaluation/annotation/independent_prompt.txt")
VERSION = "1.0.0-draft.2"
SCOPES = {
    "s02": {"113": None},
    "s05": {"2": {"3"}},
    "s06": {"73": {"1", "2", "3", "4", "9", "10"}},
    "s07": {"73": {"1", "2", "3", "4", "9", "10"}},
    "s08": {"73": {"1", "2", "3", "4", "9", "10"}},
    "s10": {"50": {"2", "5"}},
    "s17": {"99": {"3", "4", "5", "6"}},
    "s21": {"6": {"3", "4"}, "49": {"1", "2", "4", "5"}, "113": None},
    "m11": {"50": {"1", "5"}, "99": {"4", "6", "7"}, "113": None},
    "x12": {"25": {"1"}, "43": {"4"}, "46": {"1"}},
    "x16": {"27": {"1", "3", "5"}, "46": {"1"}},
    "x18": {"26": {"6"}, "19": {"1", "2"}, "113": None},
    "x19": {"19": {"1", "2"}, "26": {"6"}, "113": None},
    "u03": {"34": {"1", "2"}, "62": {"2"}, "75": {"1e"}},
    "u10": {"49": None, "71": {"1", "4"}},
}
DEFINITIONS = {"s07": {"49"}, "s08": {"49", "61"}, "x12": {"23"}}


class IndependentReview(Record):
    question: Text
    answerability: Text
    objectives: Text
    dependencies: Text
    claims: Text
    evidence: Text
    answer: Text
    open: Text
    decision: Literal["retain", "revise", "adjudicate"]
    citations: list[Text] = Field(min_length=1)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dump(path, value):
    data = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(data.encode("utf-8"))
    temporary.replace(path)


def inputs():
    corpus = release_corpus(SOURCE)
    chunks = {row["chunk_id"]: row for row in corpus.chunks()}
    release, cases = load_dataset(SOURCE, corpus, chunks)
    if release.dataset_version != VERSION:
        raise ValueError("Unexpected source release")
    return corpus, chunks, release, [case for case in cases if case.split == "dev"]


def official_context(case, chunks):
    scope = SCOPES[case.question_group_id]
    original_ids = {e.chunk_id for e in case.source_evidence}
    selected = []
    for row in chunks.values():
        article, paragraph = row["article"], row["paragraph"]
        definition = re.match(r"\((\d+)\)", row["text"])
        in_scope = article in scope and (scope[article] is None or paragraph in scope[article])
        if article == "99" and paragraph == "7" and row["point"] is not None:
            in_scope = False
        if article == "3" and definition:
            in_scope = definition[1] in DEFINITIONS.get(case.question_group_id, set())
        if row["chunk_id"] in original_ids or (row["celex"] == case.CELEX and in_scope and row["text"].strip()):
            selected.append({key: row[key] for key in ("chunk_id", "article", "paragraph", "point", "text")})
    return {f"E{i}": row for i, row in enumerate(selected, 1)}


def ollama(path, payload=None, timeout=180):
    request = urllib.request.Request(
        "http://127.0.0.1:11434" + path,
        data=None if payload is None else json.dumps(payload, ensure_ascii=False).encode(),
        headers={"Content-Type": "application/json"},
    )
    # Avoid forwarding unpublished Dev annotations to an HTTP proxy.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=timeout) as response:
        return json.load(response)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--model", required=True)
    cli.add_argument("--output", type=Path, default=OUTPUT / "independent")
    cli.add_argument("--id", action="append")
    cli.add_argument("--strict-citations", action="store_true",
                     help="Constrain the citation array to the evidence aliases for each question")
    args = cli.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    corpus, chunks, release, cases = inputs()
    if set(args.id or ()) - {case.question_id for case in cases}:
        cli.error("Only original Dev question IDs may be sent to the model")
    system = PROMPT.read_text(encoding="utf-8")
    model = next(item for item in ollama("/api/tags")["models"] if item["name"] == args.model)
    metadata = {
        "model": model, "server": ollama("/api/version"), "endpoint": "local Ollama /api/chat",
        "system_prompt_sha256": sha(system.encode()), "prompt_file_sha256": hash_file(PROMPT),
        "script_sha256": hash_file(Path(__file__)), "source": release.model_dump(), "corpus": corpus.identity,
        "options": {"num_ctx": 16384, "num_predict": 1500, "temperature": 0, "seed": 122},
        "format": IndependentReview.model_json_schema(),
        "think": False,
        "strict_citations": args.strict_citations,
    }
    manifest = args.output / "manifest.json"
    if manifest.exists() and json.loads(manifest.read_bytes()) != metadata:
        cli.error("Run metadata changed. Use a fresh output directory.")
    dump(manifest, metadata)
    failures = []
    for case in cases:
        if args.id and case.question_id not in args.id:
            continue
        context = official_context(case, chunks)
        user = json.dumps({"draft": case.model_dump(mode="json"), "english_evidence": context},
                          ensure_ascii=False, sort_keys=True)
        digest = sha(user.encode())
        output_format = IndependentReview.model_json_schema()
        if args.strict_citations:
            output_format["properties"]["citations"]["items"]["enum"] = list(context)
        path = args.output / f"{case.question_id}.json"
        if path.exists() and json.loads(path.read_bytes())["user_prompt_sha256"] == digest:
            continue
        try:
            response = ollama("/api/chat", {
                "model": args.model, "stream": False, "think": False, "format": output_format,
                "options": metadata["options"], "messages": [
                    {"role": "system", "content": system}, {"role": "user", "content": user},
                ],
            })
            if response.get("done_reason") != "stop" or response.get("model") != args.model:
                raise ValueError("Incomplete output or unexpected responding model")
            review = IndependentReview.model_validate_json(response["message"]["content"]).model_dump()
            for alias in set(review["citations"]) | set(re.findall(r"\bE\d+\b", " ".join(
                value for value in review.values() if isinstance(value, str)
            ))):
                if alias not in context:
                    raise ValueError(f"Unknown evidence alias {alias}")
            dump(path, {"question_id": case.question_id, "user_prompt_sha256": digest,
                        "format_sha256": sha(json.dumps(output_format, sort_keys=True).encode()),
                        "evidence_aliases": {alias: row["chunk_id"] for alias, row in context.items()},
                        "review": review, "response": response})
            print(case.question_id, "OK", flush=True)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            failures.append(case.question_id)
            print(case.question_id, type(exc).__name__, str(exc), flush=True)
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())

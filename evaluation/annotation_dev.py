"""Build the Stage 12.2B unsigned candidate and human review packets."""

import argparse
import json
import os
import re
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from .annotation_model import IndependentReview, OUTPUT, PROMPT, SOURCE, inputs, official_context, sha
from .dataset import Case, Evidence, load_dataset


ANNOTATION = OUTPUT.parent
FIRST = ANNOTATION / "first_pass.json"
COMPARE = ANNOTATION / "comparison.json"
FIRST_PROMPT = ANNOTATION / "first_prompt.txt"
CANDIDATE = SOURCE.with_name("agent_quality_v1.0.0-draft.3.jsonl")
RELEASE_VERSION = "1.0.0-draft.3"
OFFICIAL = "https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng"


def read(path):
    return json.loads(path.read_bytes())


def pretty(value):
    return json.dumps(value, indent=2, ensure_ascii=False)


def emit(path, data):
    data = data.encode("utf-8") if isinstance(data, str) else data
    if path.exists() and path.read_bytes() != data:
        raise ValueError(f"Existing artifact differs: {path}. Use a fresh output path.")
    if not path.exists():
        path.write_bytes(data)


def resolve(chunks, prefix):
    matches = [cid for cid in chunks if cid.startswith(prefix)]
    if len(matches) != 1:
        raise ValueError(f"Ambiguous or missing Chunk ID prefix: {prefix}")
    return matches[0]


def source_evidence(chunk):
    fields = {key: chunk[key] for key in Evidence.model_fields if key != "official_excerpt"}
    return Evidence(**fields, official_excerpt=chunk["text"].strip()).model_dump()


def propose(case, notes, chunks):
    revised = case.model_dump(mode="json")
    existing = {g.group_id: g.model_dump() for g in case.expected_evidence_groups}
    for group_id in notes.get("remove", []):
        del existing[group_id]
    for role, key in (("required", "groups"), ("auxiliary", "aux")):
        for group_id, reference, prefix in notes.get(key, []):
            existing[group_id] = {"group_id": group_id, "role": role, "reference": reference,
                                  "alternatives": [[resolve(chunks, prefix)]]}
    if "items" in notes:
        objectives, claims = [], []
        for objective_id, purpose, dependencies, items in notes["items"]:
            goals = list(dict.fromkeys(gid for _, _, group_ids in items for gid in group_ids))
            objectives.append({"subquery_id": objective_id, "purpose": purpose, "dependencies": dependencies,
                               "expected_evidence": goals, "required_claims": [item[0] for item in items]})
            claims.extend({"claim_id": cid, "text": statement, "evidence_group_ids": gids}
                          for cid, statement, gids in items)
        revised.update(expected_subqueries=objectives, expected_claims=claims,
                       required_facts=[claim["text"] for claim in claims],
                       hop_type="Multi-hop" if len(objectives) > 1 else "Single-hop",
                       expected_dependencies=[[parent, obj["subquery_id"]] for obj in objectives
                                              for parent in obj["dependencies"]])
        revised["reference_answer"] = " ".join(claim["text"] for claim in claims)
    if "objective" in notes:
        revised["expected_subqueries"][0]["purpose"] = notes["objective"]
    if "refusal" in notes:
        revised["refusal_reason"] = notes["refusal"]
    if "reference" in notes:
        revised["reference_answer"] = notes["reference"]
    if "aux" in notes or "groups" in notes or "remove" in notes:
        groups = list(existing.values())
        official = {value.chunk_id: value.model_dump() for value in case.source_evidence}
        ids = {role: list(dict.fromkeys(cid for group in groups if group["role"] == role
                 for route in group["alternatives"] for cid in route)) for role in ("required", "auxiliary")}
        revised.update(expected_evidence_groups=groups, expected_chunk_ids=ids["required"],
                       expected_article_refs=list(dict.fromkeys(group["reference"] for group in groups)),
                       source_evidence=[official[cid] if cid in official else source_evidence(chunks[cid])
                                        for cid in dict.fromkeys(ids["required"] + ids["auxiliary"])])
    return Case.model_validate(revised)


def bilingual(cases):
    groups = defaultdict(list)
    for case in cases:
        if case.split == "dev":
            groups[case.question_group_id].append(case)
    pairs = []
    for group, rows in groups.items():
        if len(rows) == 2:
            a, b = rows
            excluded = {"question_id", "question", "query_language"}
            if {a.query_language, b.query_language} != {"zh", "en"} or (
                a.model_dump(exclude=excluded) != b.model_dump(exclude=excluded)
            ):
                raise ValueError(f"Mismatched bilingual Dev annotations: {group}")
            pairs.append(group)
    return sorted(pairs)


def build_candidate(path, corpus, chunks, release, original_dev, revised):
    manifest = path.with_suffix(".manifest.json")
    if path.resolve() == SOURCE.resolve() or manifest.resolve() == SOURCE.with_suffix(".manifest.json").resolve():
        raise ValueError("Candidate path must differ from original release")
    original_bytes = SOURCE.read_bytes()
    original_lines = original_bytes.splitlines(keepends=True)
    locked, new_lines = [], []
    for line in original_lines:
        case = json.loads(line)
        if case["split"] != "dev":
            locked.append(line)
        updated = revised.get(case["question_id"])
        if updated is None or updated.model_dump(mode="json") == case:
            new_lines.append(line)
        else:
            ending = line[len(line.rstrip(b"\r\n")):]
            new_lines.append(updated.model_dump_json().encode("utf-8") + ending)
    data = b"".join(new_lines)
    manifest_data = pretty(release.model_copy(update={"dataset_version": RELEASE_VERSION, "sha256": sha(data)})
                           .model_dump()) + "\n"
    with TemporaryDirectory() as scratch:
        check = Path(scratch) / path.name
        check.write_bytes(data)
        check.with_suffix(".manifest.json").write_bytes(manifest_data.encode())
        _, validated = load_dataset(check, corpus, chunks)
        candidate_locked = [line for line in data.splitlines(keepends=True)
                            if json.loads(line)["split"] == "test"]
        if locked != candidate_locked or sha(original_bytes) != release.sha256:
            raise ValueError("Source release or Locked Test changed")
        if any(case.verification_status != "Draft" or case.review is not None for case in validated):
            raise ValueError("Stage 12.2B must not apply human sign-offs")
        pair_ids = bilingual(validated)
        if pair_ids != bilingual(original_dev):
            raise ValueError("Dev bilingual group membership changed")
    emit(path, data)
    emit(manifest, manifest_data)
    return {"validator": "evaluation.dataset.load_dataset", "result": "pass",
            "source_sha256": release.sha256, "candidate_sha256": sha(data), "corpus": corpus.identity,
            "locked_test_bytes_sha256": sha(b"".join(locked)), "locked_test_byte_identical": len(locked),
            "draft_rows": len(validated), "dev_rows": len(revised), "dev_bilingual_pairs": pair_ids,
            "candidate_claims": sum(len(c.expected_claims) for c in revised.values()),
            "candidate_evidence_groups": {role: sum(g.role == role for c in revised.values()
                                                    for g in c.expected_evidence_groups)
                                          for role in ("required", "auxiliary")},
            "candidate_source_evidence_rows": sum(len(c.source_evidence) for c in revised.values())}


def independent(case, context, directory, release):
    path = directory / f"{case.question_id}.json"
    if not path.exists():
        return None
    entry = read(path)
    user = json.dumps({"draft": case.model_dump(mode="json"), "english_evidence": context},
                      ensure_ascii=False, sort_keys=True)
    if (entry["question_id"] != case.question_id or entry["user_prompt_sha256"] != sha(user.encode())
            or entry["evidence_aliases"] != {alias: row["chunk_id"] for alias, row in context.items()}
            or release["model"]["name"] != entry["response"]["model"]
            or entry["response"]["done_reason"] != "stop"
            or entry["review"] != IndependentReview.model_validate_json(
                entry["response"]["message"]["content"]
            ).model_dump()):
        raise ValueError(f"Unbound independent response: {case.question_id}")
    return entry


def excerpt_block(row):
    coord = row["structure_path"]
    text = row["text"].strip()
    return (f"#### {coord}\n\n"
            f"Chunk ID `{row['chunk_id']}` · CELEX `{row['celex']}` · 版本 `{row['document_version']}`\n\n"
            f"XML `{row['source_xml_locator']}`\n\n"
            + "\n".join("> " + line for line in text.splitlines()) + "\n\n")


def markdown(case, revised, notes, cross, context, second, chunks, report_url):
    original = case.model_dump(mode="json")
    updated = revised.model_dump(mode="json")
    changes = {key: value for key, value in updated.items() if original[key] != value}
    position = "Requires Adjudication" if notes.get("adjudicate") or cross.get("adjudicate") else "Pending"
    lines = [
        f"# {case.question_id}", "", case.question, "", case.temporal_scope, "",
        f"人工审核状态 **{position}**", "",
        "可选状态 `Pending` · `Approved` · `Needs Revision` · `Requires Adjudication`", "",
        "审核者与日期由授权人员在完成时填写。", "",
        "## 原始 Draft 标注", "", "<details><summary>完整原始记录</summary>", "",
        "```json", pretty(original), "```", "", "</details>", "", "## AI 1 · Codex", "",
    ]
    for key, label in (("question", "问题与可答性"), ("planning", "研究目标与依赖"), ("claims", "必要主张"),
                       ("evidence", "证据组"), ("answer", "参考答案")):
        lines.extend([f"- **{label}**　{notes[key]}"])
    lines.extend(["", "## AI 2 · 独立盲审", ""])
    if second:
        for key, value in second["review"].items():
            if key != "citations":
                lines.append(f"- **{key}**　{value}")
        lines.extend(["", f"[原始响应与逐题 Prompt SHA-256]({report_url})"])
    else:
        lines.append("本题暂无通过校验的独立模型响应。")
    lines.extend(["", "## 模型分歧", "", cross.get("notes", "待比较独立输出。"), "",
                  "## 建议修改内容", ""])
    if changes:
        lines.extend(["<details><summary>候选字段及完整新值</summary>", "", "```json",
                      pretty(changes), "```", "", "</details>"])
    else:
        lines.append("保留原标注。")
    lines.extend(["", "## 未解决问题", "", notes.get("open", "交由人工确认下列各项。"), "",
                  "## 人工逐项确认", "", "- [ ] Answerability / Refusal Reason", "- [ ] Dependencies",
                  "- [ ] Reference Answer"])
    for key, label, id_key in (("expected_subqueries", "Objective", "subquery_id"),
                               ("expected_claims", "Required Claim", "claim_id"),
                               ("expected_evidence_groups", "Evidence Group", "group_id")):
        for item in updated[key]:
            lines.append(f"- [ ] {label} `{item[id_key]}`")
        if not updated[key]:
            lines.append(f"- [ ] 确认 {label} 无适用条目")
    lines.extend(["", "## 官方英文原文", "", f"[EUR-Lex 冻结版本]({OFFICIAL})", "",
                  "E 编号对应独立模型输入。各节保留冻结 Chunk 坐标，证据充分性由人工逐组确认。", ""])
    citations = {e.chunk_id for e in case.source_evidence + revised.source_evidence}
    citations.update(resolve(chunks, value) for value in cross.get("evidence", []))
    if second:
        cited = set(second["review"]["citations"])
        cited.update(re.findall(r"\bE\d+\b", pretty(second["review"])))
        for alias in cited:
            citations.add(context[alias]["chunk_id"])
    for alias, row in context.items():
        if row["chunk_id"] in citations:
            lines.extend([f"**{alias}**", "", excerpt_block(chunks[row["chunk_id"]])])
    extra = citations - {row["chunk_id"] for row in context.values()}
    for cid in sorted(extra):
        lines.append(excerpt_block(chunks[cid]))
    return "\n".join(lines)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--candidate", type=Path, default=CANDIDATE)
    cli.add_argument("--output", type=Path, default=OUTPUT)
    cli.add_argument("--independent", type=Path, default=OUTPUT / "independent")
    cli.add_argument("--retry", type=Path, default=OUTPUT / "independent_retry")
    args = cli.parse_args()
    corpus, chunks, release, cases = inputs()
    first = read(FIRST)
    comparisons = read(COMPARE)
    if set(first) != {case.question_group_id for case in cases}:
        raise ValueError("First-pass coverage differs from the original Dev set")
    if set(comparisons) != {case.question_id for case in cases}:
        raise ValueError("Comparison coverage differs from the original Dev set")
    manifests = {directory: read(directory / "manifest.json")
                 for directory in (args.independent, args.retry) if directory.exists()}
    if not manifests:
        raise ValueError("No independent model run found")
    if len({m["model"]["digest"] for m in manifests.values()}) != 1 or any(
        m["source"] != release.model_dump() or m["prompt_file_sha256"] != sha(PROMPT.read_bytes())
        for m in manifests.values()
    ):
        raise ValueError("Unbound independent model run")
    revised = {c.question_id: propose(c, first[c.question_group_id], chunks) for c in cases}
    args.output.mkdir(parents=True, exist_ok=True)
    counts = defaultdict(list)
    reports = {}
    for case in cases:
        key = case.question_id
        context = official_context(case, chunks)
        selected = next((directory for directory in manifests if (directory / f"{key}.json").exists()), None)
        second = independent(case, context, selected, manifests[selected]) if selected else None
        notes, cross = first[case.question_group_id], comparisons[key]
        candidate = revised[key]
        counts["needs_revision" if case != candidate else "no_issue"].append(key)
        if cross.get("disagree"):
            if second is None:
                raise ValueError(f"Cannot compare missing independent review: {key}")
            counts["disagreement"].append(key)
        if notes.get("adjudicate") or cross.get("adjudicate"):
            counts["requires_adjudication"].append(key)
        if second is None:
            counts["missing_independent_review"].append(key)
        counts["pending_human_review"].append(key)
        report_url = ""
        if selected:
            response_path = selected / f"{key}.json"
            try:
                report_url = Path(os.path.relpath(response_path, args.output)).as_posix()
            except ValueError:
                report_url = response_path.resolve().as_uri()
        reports[key] = markdown(case, candidate, notes, cross, context, second, chunks, report_url)
    validation = build_candidate(args.candidate, corpus, chunks, release, cases, revised)
    for key, report in reports.items():
        emit(args.output / f"{key}.md", report)
    validation.update({
        "first_model": {"runtime": "OpenAI Codex (GPT-6 based)", "model_artifact": None,
                        "review_brief_sha256": sha(FIRST_PROMPT.read_bytes()), "findings_sha256": sha(FIRST.read_bytes())},
        "independent_run_manifest_sha256": {directory.name: sha((directory / "manifest.json").read_bytes())
                                            for directory in manifests},
        "comparison_sha256": sha(COMPARE.read_bytes()),
        "audit_status": {key: {"count": len(counts[key]), "question_ids": counts[key]} for key in (
            "no_issue", "needs_revision", "disagreement", "requires_adjudication",
            "missing_independent_review", "pending_human_review")},
    })
    emit(args.output / "validation.json", pretty(validation) + "\n")
    print(pretty(validation))
    return bool(counts["missing_independent_review"])


if __name__ == "__main__":
    raise SystemExit(main())

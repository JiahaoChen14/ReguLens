"""Plan one bounded correction from a failed verification, without a model call."""
from .dual_retrieval import atomic_ids
from .verifier_locations import claim_references, references


GUIDANCE = {
    "scope": "只删除未被提问的独立结论或混入的额外情形。保留直接答案、改变结论的条件和例外及相应附引。",
    "binding": "重新核对目标 ID、法律位置和当前摘录。只使用当前 evidence 中同一块内的 chunk_id 与 excerpt_id 配对。",
    "cross_reference": "对照原句区分出处和转引。仅转述明确的关系，独立说明目标条款内容须另附该条款依据。",
    "missing_condition": "根据核验理由逐项补回原文中的适用前提、例外或期限，保留其他正确限定。",
    "missing_evidence": "用新增依据补齐缺失事实，重新核对该目标的完整证据。",
    "other": "按核验理由修正被否决的表述或依据，保留已获支持的内容。",
}


def _find_support(state, project, qids, targets, sent):
    # Only recover an already graded passage for this objective. Its atomic
    # evidence must still go through normal excerpt binding and verification.
    relevant = {g["chunk_id"] for g in state["graded_chunks"] if g["subquery_id"] in qids
                and g["relevance"] in {"Relevant", "Partially Relevant"}}
    for row in state["merged_chunks"]:
        if row["chunk_id"] not in relevant or sent.issuperset(atomic_ids(row)):
            continue
        if any(atom["chunk_id"] not in sent and ref.matches(atom)
               for atom in project([row]) for ref in targets):
            return row
    return None


def plan_recovery(state, report, project, sent):
    """Return state-local instructions. Never infer new search terms from a draft."""
    error = report.get("error")
    if error:
        if error["type"] == "UnknownEvidencePointer":
            return {"action": "repair", "issues": [{"kind": "binding", "instruction": GUIDANCE["binding"],
                                                      "invalid_pointer": error}]}
        return {"action": "stop", "reason": "model_error"}

    issues, gaps, restored = [], {}, []
    goals = {q["subquery_id"] for q in state["sub_queries"]}
    # Only atoms actually included in generation count as already supplied.
    sent = set(sent)
    previous = sorted(sent)
    for detail in report.get("claims", []):
        if detail["evidence_support"]:
            continue
        claim = state["claims"][detail["claim_index"] - 1]
        qids = goals.intersection(claim["subquery_ids"])
        kind = detail.get("failure_kind") or ("binding" if detail.get("unmatched_claim_locations") else "other")
        if kind == "outside_corpus":
            return {"action": "stop", "reason": "outside_corpus"}
        locations = detail.get("unmatched_claim_locations", []) + detail.get("cross_references", [])
        candidate = None
        if locations and kind not in {"missing_condition", "scope"}:
            # Older reports lack point/instrument. Reparse them from the draft
            # and retain those constraints for quote and candidate matching.
            targets = [ref for ref in claim_references(claim["text"], claim["citations"])
                       if any(all(ref.location().get(k) == v for k, v in loc.items() if k != "citation_index")
                              for loc in locations)]
            if kind in {"binding", "other"} and any(
                ref in targets for c in claim["citations"] for ref in references(
                    c["quote"], c["article"], c.get("paragraph"))
            ):
                kind = "cross_reference"
            if targets:
                locations = [ref.location() for ref in targets]
            candidate = _find_support(state, project, qids, targets, sent)
        if candidate:
            restored.append(candidate["chunk_id"])
            sent.update(atomic_ids(candidate))
        elif kind == "missing_evidence":
            for qid in qids:
                gaps[qid] = detail["reasoning"]
        instruction = GUIDANCE[kind]
        if any(loc.get("kind") == "paragraph" and not loc.get("article")
               for loc in detail.get("unmatched_claim_locations", [])):
            instruction += "请依据摘录逐处写全条号和款号，跨条或重复引用时也不要省略条号。"
        issues.append({"kind": kind, "claim": claim["text"], "reason": detail["reasoning"],
                       "instruction": instruction, "locations": locations})

    if report.get("missing_objectives"):
        details = report.get("claims", [])
        if details and all(d["evidence_support"] and d.get("scope_role") == "necessary" for d in details):
            issues.append({"kind": "missing_conclusion", "ids": report["missing_objectives"],
                           "instruction": "上稿仅被判为限定。先直接回答问题，是非题以明确的是或否开头。"
                                          "在同一主张中写清原文限定的主体身份、义务范围和适用条件，附引原文。"})
        else:
            issues.append({"kind": "objectives", "ids": report["missing_objectives"],
                           "instruction": "逐一回答未获支持的研究目标并绑定相应依据。"})
    if gaps:
        return {"action": "search", "issues": issues, "gaps": gaps, "previous_atoms": previous}
    restored.extend(state.get("recovery", {}).get("restore_ids", []))
    if restored:
        return {"action": "restore", "issues": issues, "restore_ids": restored}
    return {"action": "repair", "issues": issues}


def retain_supported(state, report, plan):
    """Plan with indices into this draft only. No verdict carries over to publication."""
    if plan["action"] == "stop" or not state["claims"]:
        return plan
    details = report.get("claims", [])
    if [d["claim_index"] for d in details] != list(range(1, len(state["claims"]) + 1)):
        return plan
    keep = [d["claim_index"] for d in details if d["evidence_support"]
            and d.get("scope_role") in {"direct", "necessary"}]
    failed = [d for d in details if not d["evidence_support"]]
    if not keep or not failed:
        return plan
    if (not report.get("missing_objectives") and len(keep) + len(failed) == len(details)
            and all(d.get("failure_kind") == "scope" and d.get("scope_role") == "independent"
                    for d in failed)):
        return dict(plan, action="prune", keep=keep)
    return dict(plan, keep=keep)


def retained_claims(state, aliases, excerpts):
    current = {(row["chunk_id"], text) for a, row in aliases.items() for text in excerpts[a].values()}
    claims = [state["claims"][i - 1] for i in state.get("recovery", {}).get("keep", [])]
    # Changed evidence invalidates the patch context. Fall back to a full draft.
    if any((c["chunk_id"], c["quote"]) not in current for claim in claims for c in claim["citations"]):
        return []
    return claims

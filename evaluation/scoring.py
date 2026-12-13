"""Score eligible cases and label evidence-backed failure modes."""

from .diagnostics import corrective_scores, cross_scores, expansion_scores
from .efficiency import per_case
from .metrics import ABSTAIN, citation_facts, cite_scores, evidence_scores, planning, ratio, refusal, retrieval
from .reviews import answer_scores, coverage_pairs
from .settings import case_digest


def evaluate(case, raw, manifest, chunks, review=None, judge=None):
    stages = set(manifest["stages"])
    state = raw.get("agent")
    retrieval_data = raw.get("retrieval")
    scores, coverage, errors, availability, details = {}, [], [], {}, {}
    capture = manifest["kind"] == "draft_capture"
    context_source = raw.get("generation_context_source")
    if context_source is None and "generation_context" in raw:
        context_source = "legacy_projection"
    details["generation_context_source"] = context_source
    if not capture and case.verification_status == "Draft":
        raise ValueError("Draft cases are ineligible for formal scoring")
    status = state["status"] if state else ("retrieved" if retrieval_data else "unobserved")
    if raw.get("errors") or status == "error":
        errors.append("execution_error")

    def add(stage, values, missing="no eligible observations"):
        scores.update({f"{stage}.{key}": value for key, value in values.items()})
        availability[stage] = "scored" if any(v["value"] is not None for v in values.values()) else missing

    if capture:
        availability.update({stage: "awaiting human verification" for stage in stages})
        if status in {"verification_failed", "insufficient_evidence"}:
            errors.append(f"observed_{status}")
        if status == "answered" and not case.answerable:
            errors.append("observed_answer_on_draft_refusal_case")
        if (diagnostic := raw.get("corrective")) and diagnostic["rewrites"]:
            if diagnostic["before_ids"] == diagnostic["after_ids"]:
                errors.append("observed_rewrite_with_unchanged_candidates")
    else:
        cutoffs = manifest["retrieval"]["cutoffs"]
        if "retrieval" in stages and retrieval_data:
            hits = retrieval_data["hits"]
            result = retrieval(case, hits, chunks, cutoffs)
            add("retrieval", result)
            if result:
                k = max(cutoffs)
                if result[f"chunk_recall@{k}"]["value"] < 1:
                    errors.append("required_chunk_missing")
                    if manifest["retrieval"]["evaluation_mode"] == "bm25":
                        errors.append("bm25_gold_miss")
                article_recall = result[f"article_recall@{k}"]["value"]
                if article_recall is not None and article_recall < 1:
                    errors.append("required_article_missing")
                if any(hit["chunk_id"] in case.expected_chunk_ids and hit.get("rrf_rank")
                       and hit["rrf_rank"] < hit["rank"] for hit in hits):
                    errors.append("reranker_rank_loss")
        if state and status != "error":
            if review and ({"coverage", "corrective"} & stages):
                coverage = list(coverage_pairs(review, state["execution_trace"]))
            if "coverage" in stages:
                availability["coverage"] = "scored" if coverage else "awaiting independent coverage review"
                if any(row["actual_coverage"] != row["expected_coverage"] for row in coverage):
                    errors.append("coverage_misclassification")
            if "planning" in stages:
                if review and review.objective_matches is not None:
                    if not review.planning_reasoning:
                        raise ValueError("Semantic planning matches require reasoning")
                    plan = planning(case, state, review.objective_matches)
                    add("planning", plan)
                    if plan["decomposition_f1"]["value"] != 1:
                        errors.append("query_decomposition_error")
                    if plan["dependency_f1"]["value"] not in (None, 1):
                        errors.append("dependency_planning_error")
                else:
                    availability["planning"] = "awaiting semantic objective matching"
                expansion, details["expansion"] = expansion_scores(case, state, raw.get("expansion"),
                                                                     review, manifest["agent"])
                add("expansion", expansion)
            if "corrective" in stages:
                add("corrective", corrective_scores(case, raw.get("corrective"), coverage))
            if "cross_reference" in stages:
                add("cross_reference", cross_scores(case, raw.get("cross_reference", [])))
            if "refusal" in stages:
                add("refusal", refusal(case, state))
                if case.answerable and status in ABSTAIN:
                    errors.append("false_refusal")
                if not case.answerable and status == "answered":
                    errors.append("unsafe_answer")
                if review and review.refusal and status in ABSTAIN:
                    labels = review.refusal.model_dump(exclude={"reasoning"})
                    add("refusal_review", {key: ratio(int(val), 1) for key, val in labels.items()})
            if "citation" in stages:
                details["citation"] = citation_facts(state, chunks)
                add("citation", cite_scores(details["citation"]))
                if any(not row["correct"] for row in details["citation"]):
                    errors.append("citation_coordinate_or_quote_error")
            if review and review.answer and {"citation", "generation"} & stages:
                human = answer_scores(case, state, chunks, review.answer)
                if "citation" in stages:
                    add("citation_review", {k: v for k, v in human.items() if k.startswith("citation_")})
                    if any(row.support != "Supported" for row in review.answer.citation_pairs):
                        errors.append("citation_evidence_unsupported")
                if "generation" in stages:
                    add("answer_review", {k: v for k, v in human.items() if not k.startswith("citation_")})
                    if any(not c.legally_correct for c in review.answer.claims):
                        errors.append("legal_reasoning_error")
                    if status == "answered" and human["answer_completeness"]["value"] not in (None, 1):
                        errors.append("missing_required_conditions_or_facts")
            if "generation" in stages:
                if case.answerable and context_source == "generator_request":
                    add("generation_evidence", evidence_scores(
                        case.expected_evidence_groups, [entry["chunk_id"] for entry in raw["generation_context"]]))
                if judge and case.answerable:
                    details["ragas"] = judge.score(case, state, raw["generation_context"],
                                                   actual_context=context_source != "legacy_projection")
                    add("generation", {key: ratio(row["value"], 1) for key, row in details["ragas"]["metrics"].items()
                                       if row.get("value") is not None}, details["ragas"]["availability"])
                    llm_value = details["ragas"]["metrics"]["faithfulness"].get("value")
                    human_value = scores.get("answer_review.answer_faithfulness", {}).get("value")
                    if llm_value is not None and human_value is not None:
                        add("judge_calibration", {"faithfulness_absolute_error": ratio(abs(llm_value - human_value), 1),
                                                  "faithfulness_signed_error": ratio(llm_value - human_value, 1)})
                else:
                    availability["generation"] = ("diagnostic refusal case" if not case.answerable else
                                                  "judge disabled" if manifest.get("judge_mode") == "disabled" else
                                                  "judge unavailable")
    if review and not capture:
        errors.extend(review.bad_case_labels)
    return {"question_id": case.question_id, "question_group_id": case.question_group_id,
            "source_case_sha256": raw.get("case_sha256"), "scoring_case_sha256": case_digest(case),
            "query_language": case.query_language, "hop_type": case.hop_type,
            "question_type": case.question_type, "status": status, "metrics": scores,
            "coverage": coverage if "coverage" in stages else [], "errors": sorted(set(errors)),
            "availability": availability, "details": details,
            "final_answer": state["answer"] if state and {"generation", "citation", "refusal"} & stages else None,
            "efficiency": per_case(raw, legacy=manifest.get("observations_schema_version", 1) == 1
                                   and not manifest.get("retrieval", {}).get("structural", {}).get("enabled"))}


def flag_bilingual_gaps(rows, cutoff):
    pairs = {}
    for row in rows:
        pairs.setdefault(row["question_group_id"], {})[row["query_language"]] = row
    key = f"retrieval.full_recall@{cutoff}"
    for pair in pairs.values():
        if not {"zh", "en"} <= pair.keys():
            continue
        zh = pair["zh"]["metrics"].get(key, {}).get("value")
        en = pair["en"]["metrics"].get(key, {}).get("value")
        if zh == 0 and en == 1:
            pair["zh"]["errors"] = sorted(set(pair["zh"]["errors"]) | {"cross_language_gold_gap"})

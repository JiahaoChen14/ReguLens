"""Deterministic citation checks followed by independent claim verification."""
import re
from typing import Literal

from pydantic import Field

from .agent_schema import EvidenceSupport, Schema
from .answer_dates import deadline_gap
from .answer_scope import separate_classification, separate_production_request
from .answer_focus import FEE_GAP, asks_fee_amount, material_checks, missing_points, payer_only, retention_checks
from .legal_conditions import condition_gap, missing_linked_condition, review_gap, source_conditions
from .verifier_locations import claim_references, references
from .rule_scope import comparison_links, rule_links


COORDINATES = ("article", "paragraph", "annex", "recital", "celex", "document_version")


class CrossReferenceSupport(EvidenceSupport):
    reference_use: Literal["relation_only", "independent_assertion", "unclear"]


class ConditionCheck(Schema):
    verdict: Literal["preserved", "not_applicable", "omitted", "misassigned", "unclear"]
    claim_span: str


class ConditionSupport(EvidenceSupport):
    condition_checks: list[ConditionCheck] = Field(default_factory=list)


class ConditionalCrossReferenceSupport(ConditionSupport, CrossReferenceSupport):
    pass


def _check_locations(claim, records):
    missing, indirect = [], []
    mentions = {}
    for index, cite in enumerate(claim.citations, 1):
        for ref in references(cite.quote, cite.article, cite.paragraph,
                              records[cite.chunk_id].get("definition")):
            mentions.setdefault(ref, index)
    targets = claim_references(claim.text, [c.model_dump() for c in claim.citations])
    for ref in dict.fromkeys(targets):
        if any(ref.matches(records[cite.chunk_id], cite.quote) for cite in claim.citations):
            continue
        if not ref.unresolved and ref in mentions and (ref.article or ref.annex or ref.recital):
            indirect.append({**ref.location(), "citation_index": mentions[ref]})
        else:
            missing.append(ref.location())
    return missing, indirect


def verify_claims(claims, eligible, objectives, store, assess, by_goal=None, *, original_question=None, excluded=()):
    """Verify membership, location, exact quote and semantic support separately."""
    details, supported_goals, citations = [], set(), []
    for index, claim in enumerate(claims, 1):
        cites, records = [], {}
        for citation in claim.citations:
            data = citation.model_dump()
            record = store.get_chunk(citation.chunk_id)
            records[citation.chunk_id] = record
            exists = bool(record and record["retrievable"] and record["language"] == "en")
            member = citation.chunk_id in eligible
            correct = exists and all(data[key] == record.get(key) for key in COORDINATES)
            quote_matches = exists and citation.quote in record["text"]
            cites.append({**data, "citation_existence": exists, "retrieval_membership": member,
                          "citation_correctness": correct, "quote_matches": quote_matches,
                          "source_url": record["source_url"] if exists else None})
        valid = all(c["citation_existence"] and c["retrieval_membership"] and
                    c["citation_correctness"] and c["quote_matches"] for c in cites)
        unmatched, indirect = _check_locations(claim, records) if valid else ([], [])
        named_goals = set(claim.subquery_ids)
        reason, supported = "引文校验失败或研究目标 ID 无效。", False
        reference_use = None
        failure_kind = "binding"
        gap, frames, verdicts = "", [], []
        role = None
        outside = any((c.chunk_id, c.quote) in excluded for c in claim.citations)
        if valid and named_goals <= objectives.keys():
            quotes = [cite.quote for cite in claim.citations]
            question = " ".join(objectives[qid] for qid in claim.subquery_ids)
            if asks_fee_amount(question) and payer_only(quotes):
                gap, failure_kind = FEE_GAP, "missing_evidence"
            elif gap := deadline_gap(claim.text, quotes):
                failure_kind = "missing_condition"
            elif gap := missing_points(claim.text, claim.citations):
                failure_kind = "binding"
            else:
                source = " ".join(quotes)
                checks = material_checks(question, source)
                retention = retention_checks(question, source)
                answer = " ".join(c.text for c in claims if named_goals <= set(c.subquery_ids))
                missing_conditions = [label for label, pattern in checks if not re.search(pattern, answer, re.I)]
                # Reconstruct relations independently, never consume Coverage's suggested spans.
                frames = [dict(citation_index=i, **frame) for i, quote in enumerate(quotes, 1)
                          for frame in source_conditions(quote)
                          if not (retention and frame.get("span", "").lower().startswith("unless provided otherwise"))]
                if missing_conditions:
                    gap = "回答遗漏引文中的必要限定：" + "、".join(missing_conditions)
                    failure_kind = "missing_condition"
                elif not unmatched:
                    gap = condition_gap(frames, question, claim.text)
                    for qid in claim.subquery_ids:
                        related = [cite for c in claims if qid in c.subquery_ids for cite in c.citations]
                        gap = gap or missing_linked_condition(
                            claim.citations, (by_goal or {}).get(qid, ()), related, objectives[qid])
                    if gap:
                        failure_kind = "missing_condition"
        if outside:
            failure_kind, reason = "scope", "所引内容不在本轮回答范围内，请重新绑定所问规则及其必要限定。"
        elif gap:
            reason = gap
        elif unmatched:
            failure_kind = "cross_reference" if indirect else "binding"
            reason = "附引坐标和逐字引文均无法确认主张中的法律位置。"
        elif valid and named_goals <= objectives.keys():
            payload = {"claim": claim.text, "kind": claim.kind,
                       "objectives": [objectives[qid] for qid in claim.subquery_ids],
                       "citations": [{k: c[k] for k in (*COORDINATES, "quote") if indirect or c[k] is not None} for c in cites]}
            review_scope = original_question is not None
            if review_scope:
                payload["scope_question"] = original_question
                if not indirect and payload["objectives"] == [original_question]:
                    del payload["objectives"]
            if review_scope and len(cites) > 1:
                # Reconstruct the paragraph comparison from bound quotes only.
                # Never take the previous coverage decision as a verification input.
                quoted = [dict(c, text=c["quote"], chunk_id=i, document_id=(c["celex"], c["document_version"]))
                          for i, c in enumerate(cites, 1)]
                locations = [ref.location() for ref in references(original_question)]
                comparisons = comparison_links(original_question, rule_links(original_question, locations, quoted, quoted))
                outside_links = [link for link in comparisons if link["relation"] == "outside_scope"]
                if outside_links:
                    payload["scope_comparison"] = {
                        "citation_indices": outside_links,
                        "terminology": {"SMC": "small mid-cap enterprise", "SME": "small and medium-sized enterprise"},
                        "check": "Check both the actor and the provision. A matching actor alone cannot extend a "
                                 "closed list to an unlisted paragraph. Require the exclusion rationale. "
                                 "Listing the scope is distinct from asserting the content of the listed provisions.",
                    }
            if indirect:
                payload["cross_references"] = indirect
            schema = CrossReferenceSupport if indirect else EvidenceSupport
            if frames:
                payload["condition_sources"] = frames
                schema = ConditionalCrossReferenceSupport if indirect else ConditionSupport
            result = assess("verify", payload, schema)
            reason, supported = result.reasoning, result.supported
            # Older support responses have no failure category.
            failure_kind = getattr(result, "failure_kind", None)
            if "failure_kind" not in getattr(result, "model_fields_set", {"failure_kind"}):
                failure_kind = None
            if indirect:
                reference_use = getattr(result, "reference_use", "unclear")
                if reference_use != "relation_only":
                    if failure_kind not in {"outside_corpus", "missing_evidence"}:
                        failure_kind = "cross_reference"
                    reason = f"{reference_use}: {reason}"
                    supported = False
            if frames:
                verdicts = [v.model_dump() for v in getattr(result, "condition_checks", [])]
                if supported and (issue := review_gap(frames, verdicts, claim.text)):
                    supported, failure_kind, reason = False, "missing_condition", issue
            if review_scope:
                role = getattr(result, "scope_role", None)
                excess = (separate_classification(original_question, claim.text)
                          or separate_production_request(original_question, claim.text, quotes))
                if excess and (supported or failure_kind == "scope"):
                    role = "independent"
                if (supported and role not in {"direct", "necessary"}) or (
                        role in {"independent", "mixed"} and failure_kind != "missing_condition"):
                    supported, failure_kind = False, "scope"
                    reason = "主张范围未通过，请区分所问结论、必要限定与独立扩展。" + result.reasoning
        if supported and role != "necessary":
            supported_goals.update(named_goals)
        details.append({"claim_index": index, "evidence_support": supported, "reasoning": reason,
                        "unmatched_claim_locations": unmatched, "citations": cites,
                        "cross_references": indirect, "reference_use": reference_use,
                        "failure_kind": None if supported else failure_kind})
        if role:
            details[-1]["scope_role"] = role
        if frames:
            details[-1].update(condition_sources=frames, condition_checks=verdicts)
        citations.extend(cites)
    missing = sorted(objectives.keys() - supported_goals)
    return {"passed": bool(details) and not missing and all(row["evidence_support"] for row in details),
            "missing_objectives": missing, "claims": details}, citations

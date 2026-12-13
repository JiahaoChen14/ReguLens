"""Deterministic citation checks followed by independent claim verification."""
import re
from typing import Literal

from pydantic import Field

from .agent_schema import EvidenceSupport, Schema
from .answer_dates import deadline_gap
from .answer_scope import separate_classification, separate_comparison, separate_production_request
from .answer_focus import FEE_GAP, asks_fee_amount, material_checks, missing_points, payer_only, retention_checks
from .legal_conditions import condition_gap, missing_linked_condition, review_gap, source_conditions
from .legal_conditions import reporting_gap, unused_definition
from .verifier_locations import asserts_target_rule, claim_references, references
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


def _check_locations(claim, records, store=None):
    missing, indirect = [], []
    mentions = {}
    edges = {}
    lookup = getattr(type(store), "quoted_references", None)
    for index, cite in enumerate(claim.citations, 1):
        for ref in references(cite.quote, cite.article, cite.paragraph,
                              records[cite.chunk_id].get("definition")):
            mentions.setdefault(ref, index)
        if lookup:
            for ref, edge_id in lookup(store, records[cite.chunk_id], cite.quote):
                mentions.setdefault(ref, index)
                edges[ref, index] = edge_id
    targets = claim_references(claim.text, [c.model_dump() for c in claim.citations])
    for ref in dict.fromkeys(targets):
        if any(ref.matches(records[cite.chunk_id], cite.quote) for cite in claim.citations):
            continue
        if not ref.unresolved and ref in mentions and (ref.article or ref.annex or ref.recital):
            indirect.append({**ref.location(), "citation_index": mentions[ref]})
            if edge_id := edges.get((ref, mentions[ref])):
                indirect[-1]["reference_id"] = edge_id
        else:
            missing.append(ref.location())
    return missing, indirect, bool(mentions)


def _override_context(claim, frames, details):
    """Only earlier, verified citations on this objective can establish the base rule."""
    for frame in frames:
        if frame["relation"] != "override":
            continue
        source = claim.citations[frame["citation_index"] - 1]
        for sibling, detail in details:
            if not detail["evidence_support"] or not set(claim.subquery_ids).intersection(sibling.subquery_ids):
                continue
            for cite in sibling.citations:
                if (cite.celex, cite.document_version, cite.article, cite.paragraph) == (
                        source.celex, source.document_version, source.article, frame["paragraph"]):
                    return {"base_paragraph": cite.paragraph, "base_quote": cite.quote,
                            "check": "The base rule was checked separately. Verify only the exception here. "
                                     "Notwithstanding displaces the identified base rule if the exception's "
                                     "conditions hold. An exception changing the answer is necessary."}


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
        unmatched, indirect, has_mentions = _check_locations(claim, records, store) if valid else ([], [], False)
        named_goals = set(claim.subquery_ids)
        reason, supported = "引文校验失败或研究目标 ID 无效。", False
        reference_use = None
        failure_kind = "binding"
        gap, frames, verdicts = "", [], []
        unused = []
        role = None
        outside = any((c.chunk_id, c.quote) in excluded for c in claim.citations)
        if valid and named_goals <= objectives.keys():
            quotes = [cite.quote for cite in claim.citations]
            question = " ".join(objectives[qid] for qid in claim.subquery_ids)
            if asks_fee_amount(question) and payer_only(quotes):
                gap, failure_kind = FEE_GAP, "missing_evidence"
            elif gap := deadline_gap(claim.text, quotes):
                failure_kind = "missing_condition"
            elif gap := reporting_gap(original_question or question, claim.text, quotes):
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
                    gap = condition_gap(frames, original_question or question, claim.text)
                    unused = [f for f in frames if unused_definition(f, original_question or question, claim.text)]
                    frames = [f for f in frames if f not in unused]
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
                        "check": "Excluding an unlisted base paragraph follows from a closed list even without "
                                 "an explicit negative sentence. This comparison answers the scope question. "
                                 "Check both the actor and the provision. A matching actor alone cannot extend a "
                                 "closed list to an unlisted paragraph. Require the exclusion rationale. "
                                 "Listing the scope is distinct from asserting the content of the listed provisions.",
                    }
            if indirect:
                payload["cross_references"] = [{k: v for k, v in ref.items() if k != "reference_id"}
                                               for ref in indirect]
            schema = CrossReferenceSupport if indirect else EvidenceSupport
            if frames:
                payload["condition_sources"] = frames
                if review_scope and (context := _override_context(claim, frames, list(zip(claims, details)))):
                    payload["scope_check"] = context
                schema = ConditionalCrossReferenceSupport if indirect else ConditionSupport
            result = assess("verify", payload, schema)
            reason, supported = result.reasoning, result.supported
            # Older support responses have no failure category.
            failure_kind = getattr(result, "failure_kind", None)
            if "failure_kind" not in getattr(result, "model_fields_set", {"failure_kind"}):
                failure_kind = None
            if indirect:
                reference_use = getattr(result, "reference_use", "unclear")
                if reference_use == "relation_only" and asserts_target_rule(
                        claim.text, [{k: v for k, v in ref.items() if k != "citation_index"}
                                     for ref in payload["cross_references"]]):
                    reference_use = "independent_assertion"
                    reason = "独立陈述转引目标的规则须直接附引该条款。"
                if reference_use != "relation_only":
                    if failure_kind not in {"outside_corpus", "missing_evidence"}:
                        failure_kind = "cross_reference"
                    reason = f"{reference_use}: {reason}"
                    supported = False
            if frames:
                verdicts = [v.model_dump() for v in getattr(result, "condition_checks", [])]
                if supported and (issue := review_gap(frames, verdicts, claim.text, original_question or question)):
                    supported, failure_kind, reason = False, "missing_condition", issue
            if review_scope:
                role = getattr(result, "scope_role", None)
                prior = [c.quote for previous, detail in zip(claims, details)
                         if detail["evidence_support"] and named_goals == set(previous.subquery_ids)
                         for c in previous.citations]
                excess = (separate_comparison(original_question, claim.text, quotes, prior)
                          or separate_classification(original_question, claim.text)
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
        if unused:
            details[-1]["not_applicable_conditions"] = unused
        if unmatched:
            details[-1]["location_issue"] = "wrong_reference_target" if has_mentions else "location_mismatch"
        if failure_kind == "missing_condition":
            issue = next((v["verdict"] for v in verdicts if v["verdict"] in {"misassigned", "omitted"}), None)
            if gap:
                issue = "misassigned" if gap.startswith("定义仅修饰") else "omitted"
            details[-1]["condition_issue"] = issue or "unverified"
        citations.extend(cites)
    missing = sorted(objectives.keys() - supported_goals)
    return {"passed": bool(details) and not missing and all(row["evidence_support"] for row in details),
            "missing_objectives": missing, "claims": details}, citations

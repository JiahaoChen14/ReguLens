"""Deterministic citation checks followed by independent claim verification."""
from .agent_schema import EvidenceSupport
from .agent_retrieval import explicit_locations


COORDINATES = ("article", "paragraph", "annex", "recital", "celex", "document_version")


def _unmatched_locations(claim):
    missing = []
    for location in explicit_locations(claim.text):
        kind, number = location["kind"], location["number"]
        if not any(getattr(cite, kind) == number and
                   (location["article"] is None or cite.article == location["article"])
                   for cite in claim.citations):
            missing.append(location)
    return missing


def verify_claims(claims, eligible, objectives, store, assess):
    """Verify membership, location, exact quote and semantic support separately."""
    details, supported_goals, citations = [], set(), []
    for index, claim in enumerate(claims, 1):
        cites = []
        for citation in claim.citations:
            data = citation.model_dump()
            record = store.get_chunk(citation.chunk_id)
            exists = bool(record and record["retrievable"] and record["language"] == "en")
            member = citation.chunk_id in eligible
            correct = exists and all(data[key] == record.get(key) for key in COORDINATES)
            quote_matches = exists and citation.quote in record["text"]
            cites.append({**data, "citation_existence": exists, "retrieval_membership": member,
                          "citation_correctness": correct, "quote_matches": quote_matches,
                          "source_url": record["source_url"] if exists else None})
        unmatched = _unmatched_locations(claim)
        valid = not unmatched and all(c["citation_existence"] and c["retrieval_membership"] and
                                      c["citation_correctness"] and c["quote_matches"] for c in cites)
        named_goals = set(claim.subquery_ids)
        reason, supported = "引文校验失败或研究目标 ID 无效。", False
        if valid and named_goals <= objectives.keys():
            result = assess("verify", {"claim": claim.text, "kind": claim.kind,
                                      "objectives": [objectives[qid] for qid in claim.subquery_ids],
                                      "citations": [{k: c[k] for k in (*COORDINATES, "quote")} for c in cites]},
                            EvidenceSupport)
            reason, supported = result.reasoning, result.supported
        if supported:
            supported_goals.update(named_goals)
        details.append({"claim_index": index, "evidence_support": supported, "reasoning": reason,
                        "unmatched_claim_locations": unmatched, "citations": cites})
        citations.extend(cites)
    missing = sorted(objectives.keys() - supported_goals)
    return {"passed": bool(details) and not missing and all(row["evidence_support"] for row in details),
            "missing_objectives": missing, "claims": details}, citations

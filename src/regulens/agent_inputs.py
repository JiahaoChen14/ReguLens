"""Pure transformations between evidence, graph state and model input."""
import re

from .agent_verifier import COORDINATES
from .answer_focus import asks_fee_amount
from .dual_retrieval import atomic_ids


def stage_prompt(prompts, stage, data):
    parts = [prompts["system"], prompts[stage]]
    if stage == "verify":
        # A cross-reference can qualify the rule even without a parsed frame.
        # Keep the complete review instructions for these high-risk cases.
        cross = bool(data.get("cross_references"))
        parts[1] = prompts[stage].format(
            cross=prompts["verify_cross"] if cross else "",
            conditions=prompts["verify_conditions"] if cross or data.get("condition_sources") else "",
        )
    if stage == "coverage":
        if data.get("rule_links"):
            parts.append(prompts["coverage_links"])
        if any(asks_fee_amount(text) for text in [data["original_question"], *data["objective"].values()]):
            parts.append(prompts["coverage_price"])
    return "\n".join(parts)


def compact_coverage(data):
    objective = {}
    for key, value in data["objective"].items():
        if key == "subquery_id" or (value != data["original_question"] and value not in objective.values()):
            objective[key] = value
    return dict(data, objective=objective, evidence=[
        {k: v for k, v in row.items() if v is not None} for row in data["evidence"]])


class ModelOutputError(RuntimeError):
    def __init__(self, stage, exc):
        super().__init__(f"Invalid {stage} model response ({type(exc).__name__})")
        self.stage = stage


def focus_definitions(rows, atoms, supplemental, context):
    """Narrow only unambiguous definition lists with an exact term match."""
    by_id = {a["chunk_id"]: a for a in atoms}
    context = " ".join(context.split())
    omitted = set()
    for row in rows:
        ids = atomic_ids(row)
        if row["chunk_id"] not in supplemental or len(ids) < 2:
            continue
        if not all(by_id[cid].get("definition") for cid in ids):
            continue
        matches = set()
        for cid in ids:
            heading = " ".join(by_id[cid]["text"].split()).partition(" means ")[0]
            terms = re.findall("‘([^’]+)’", heading)
            if any(re.search(r"\b" + re.escape(term) + r"s?\b", context, re.I) for term in terms):
                matches.add(cid)
        if matches:
            omitted.update(set(ids) - matches)
    return [a for a in atoms if a["chunk_id"] not in omitted]


def prior_support(state):
    """Keep goal-specific support, not earlier reasoning or whole retrieval batches."""
    grades = {(g["subquery_id"], g["chunk_id"]): g["relevance"] for g in state["graded_chunks"]}
    current = {row["chunk_id"]: row for row in state["merged_chunks"]}
    support = {}
    for assessment in state["coverage_assessments"]:
        qid = assessment["subquery_id"]
        if assessment["coverage_status"] == "Unanswerable":
            continue
        # A failed reassessment cannot nominate new support or erase valid
        # pointers from the preceding round. The goal still requires correction.
        ids = assessment["supporting_chunk_ids"]
        if assessment["coverage_status"] == "Missing":
            ids = state.get("evidence_selection", {}).get("prior_support", {}).get(qid, [])
        for cid in ids:
            grade = grades.get((qid, cid))
            row = current.get(cid)
            if row and (grade == "Relevant" or
                        (grade == "Partially Relevant" and (row.get("article") or row.get("annex")))):
                support.setdefault(qid, []).append(cid)
    return support


def chunk_aliases(rows):
    return {f"c{i}": row for i, row in enumerate(rows, 1)}


def model_chunk(row, alias):
    return {"chunk_id": alias, **{key: row[key] for key in COORDINATES},
            "title": row["title"], "text": row["text"]}


def source_excerpts(text):
    # Ignore isolated list numbers or headings when a substantive excerpt is available.
    parts = [part.strip() for part in text.split("\n\n")
             if len(part.split()) >= 4 or re.search(r"\b(?:shall|must)\s*:\s*$", part, re.I)]
    if not parts and text.strip():
        parts = [text.strip()]
    return {f"e{i}": part for i, part in enumerate(parts, 1)}

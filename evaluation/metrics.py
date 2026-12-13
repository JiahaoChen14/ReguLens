"""Deterministic measures and human-annotation calculations."""

from math import log2

from regulens.dual_retrieval import atomic_ids


COVERAGE = ("Covered", "Partially Covered", "Missing", "Conflicting", "Unanswerable")
SUPPORT = ("Supported", "Partially Supported", "Unsupported", "Contradicted")
ABSTAIN = {"insufficient_evidence", "verification_failed", "out_of_scope", "unclear"}


def ratio(numerator, denominator):
    return {"value": numerator / denominator if denominator else None,
            "numerator": numerator, "denominator": denominator}


def prf(found, predicted, expected):
    return {"precision": ratio(found, predicted), "recall": ratio(found, expected),
            "f1": ratio(2 * found, predicted + expected)}


def group_hits(groups, ids):
    return {g.group_id for g in groups if any(set(alt) <= ids for alt in g.alternatives)}


def evidence_scores(groups, ids):
    required = [g for g in groups if g.role == "required"]
    ids = set(ids)
    # Select the best path per group, then deduplicate shared chunks across groups.
    chosen = set().union(*(set(max(g.alternatives, key=lambda alt: (len(set(alt) & ids) / len(set(alt)),
                                                                   -len(set(alt)))))
                           for g in required))
    hits = group_hits(required, ids)
    return {"chunk_recall": ratio(len(chosen & ids), len(chosen)),
            "gold_group_recall": ratio(len(hits), len(required)),
            "full_recall": ratio(int(len(hits) == len(required)), int(bool(required)))}


def unit(chunk):
    for key in ("article", "annex", "recital"):
        if chunk.get(key):
            return (chunk["celex"], key, chunk[key])
    return None


def dcg(grades):
    return sum((2 ** score - 1) / log2(rank + 1) for rank, score in enumerate(grades, 1))


def ranking(grades, truth, k):
    return ranking_weights([truth.get(item, 0) for item in grades[:k]], truth, k)


def ranking_weights(weights, truth, k):
    return {"hit_rate": ratio(int(any(weights)), int(bool(truth))),
            "mrr": ratio(next((1 / i for i, grade in enumerate(weights, 1) if grade), 0), int(bool(truth))),
            "ndcg": ratio(dcg(weights), dcg(sorted(truth.values(), reverse=True)[:k]))}


def retrieval(case, hits, chunks, cutoffs, groups=None):
    if not case.answerable:
        return {}
    groups = case.expected_evidence_groups if groups is None else groups
    labels = {}
    for group in groups:
        for alt in group.alternatives:
            for cid in alt:
                labels[cid] = max(labels.get(cid, 0), 2 if group.role == "required" else 1)
    articles = {}
    for cid, weight in labels.items():
        location = unit(chunks[cid])
        if location and location[1] == "article":
            articles[location] = max(weight, articles.get(location, 0))
    ranked = list({hit["chunk_id"]: atomic_ids(hit) for hit in hits}.values())
    seen = set()
    weights = []
    for ids in ranked:
        weights.append(max((labels.get(cid, 0) for cid in ids if cid not in seen), default=0))
        seen.update(ids)
    results = {}
    for k in cutoffs:
        prefix = [cid for ids in ranked[:k] for cid in ids]
        prefix_articles = list(dict.fromkeys(location for cid in prefix
                                             if (location := unit(chunks[cid])) and location[1] == "article"))
        scores = evidence_scores(groups, prefix) | ranking_weights(weights[:k], labels, k)
        article_scores = ranking(prefix_articles, articles, k)
        article_scores["recall"] = ratio(len(set(prefix_articles) & articles.keys()), len(articles))
        results.update({f"{key}@{k}": value for key, value in scores.items()})
        results.update({f"article_{key}@{k}": value for key, value in article_scores.items()})
    return results


def planning(case, state, matches):
    """One-to-one semantic matching supplied by an independent reviewer."""
    actual = {goal["subquery_id"]: goal for goal in state["sub_queries"]}
    expected = {goal.subquery_id for goal in case.expected_subqueries}
    if not matches.keys() <= actual.keys() or not set(matches.values()) <= expected or len(set(matches.values())) != len(matches):
        raise ValueError("Planning matches must map actual IDs to distinct expected IDs")
    edges = [(dep, key) for key, goal in actual.items() for dep in goal["dependencies"]]
    correct_edges = sum((matches.get(dep), matches.get(target)) in case.expected_dependencies for dep, target in edges)
    return {
        **{f"decomposition_{k}": v for k, v in prf(len(matches), len(actual), len(expected)).items()},
        "over_decomposition_rate": ratio(int(len(matches) < len(actual)), 1),
        "under_decomposition_rate": ratio(int(len(matches) < len(expected)), 1),
        **{f"dependency_{k}": v for k, v in prf(correct_edges, len(edges), len(case.expected_dependencies)).items()},
    }


def coverage_summary(pairs):
    # Keep missing model assessments visible as a separate prediction column.
    columns = (*COVERAGE, "Not assessed")
    matrix = {actual: {predicted: 0 for predicted in columns} for actual in COVERAGE}
    for actual, predicted in pairs:
        matrix[actual][predicted] += 1
    count = len(pairs)
    class_scores = {c: prf(matrix[c][c], sum(row[c] for row in matrix.values()), sum(matrix[c].values()))
                    for c in COVERAGE}
    scores = {"accuracy": ratio(sum(matrix[c][c] for c in COVERAGE), count),
              "false_covered_rate": ratio(sum(matrix[c]["Covered"] for c in COVERAGE if c != "Covered"),
                                          sum(sum(matrix[c].values()) for c in COVERAGE if c != "Covered"))}
    for metric in ("precision", "recall", "f1"):
        represented = [class_scores[c][metric]["value"] or 0 for c in COVERAGE
                       if sum(matrix[c].values()) or any(row[c] for row in matrix.values())]
        scores[f"macro_{metric}"] = ratio(sum(represented), len(represented))
    return {"scores": scores, "per_class": class_scores, "confusion_matrix": matrix, "observations": count}


def refusal(case, state):
    status = state["status"]
    if status != "answered" and status not in ABSTAIN:
        return {}
    answered = status == "answered"
    return {
        "answerable_accuracy": ratio(int(answered == case.answerable), 1),
        "answerable_response_rate": ratio(int(answered and case.answerable), int(case.answerable)),
        "false_refusal_rate": ratio(int(not answered and case.answerable), int(case.answerable)),
        "correct_refusal_rate": ratio(int(not answered and not case.answerable), int(not case.answerable)),
        "unsafe_answer_rate": ratio(int(answered and not case.answerable), int(not case.answerable)),
        "abstention_precision": ratio(int(not answered and not case.answerable), int(not answered)),
    }


def citation_facts(state, chunks):
    from regulens.agent_verifier import COORDINATES

    rows = []
    for claim_index, claim in enumerate(state["claims"], 1):
        for citation_index, cite in enumerate(claim["citations"], 1):
            original = chunks.get(cite["chunk_id"])
            checks = {key: bool(original and key in cite and original.get(key) == cite[key])
                      for key in COORDINATES}
            checks["quote"] = bool(original and cite.get("quote", "").strip() and cite["quote"] in original["text"])
            rows.append({"claim": claim_index, "citation": citation_index, "chunk_id": cite["chunk_id"],
                         "exists": original is not None, "correct": all(checks.values()), "checks": checks})
    return rows


def cite_scores(rows):
    return {"citation_existence_rate": ratio(sum(r["exists"] for r in rows), len(rows)),
            "citation_correctness_rate": ratio(sum(r["correct"] for r in rows), len(rows))}

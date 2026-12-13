"""Observe Stage 04 transitions without changing the Agent workflow."""

from regulens.agent_retrieval import explicit_locations, round_robin

from .metrics import evidence_scores, ratio
from regulens.dual_retrieval import atomic_ids


def selected_atoms(event):
    return list(dict.fromkeys(cid for row in event["selected_evidence"] for cid in row["atomic_chunk_ids"]))


def expansion_runs(retriever, state, top_k):
    first = {}
    for batch in state["retrieved_chunks"]:
        first.setdefault(batch["subquery_id"], batch)
    if not first:
        return None
    metrics = {}
    original = retriever.retrieve(state["original_question"], top_k=top_k, metrics=metrics)
    plans = {}
    for event in state["execution_trace"]:
        if event["node"] == "expand":
            for plan in event.get("sub_queries", []):
                if plan["english_semantic_query"]:
                    plans.setdefault(plan["subquery_id"], plan)
    by_question = {state["original_question"]: {"hits": original, "metrics": metrics}}
    controls = {}
    for qid in first:
        question = plans.get(qid, {}).get("question", state["original_question"])
        if question not in by_question:
            control_metrics = {}
            control_hits = retriever.retrieve(question, top_k=top_k, metrics=control_metrics)
            by_question[question] = {"hits": control_hits, "metrics": control_metrics}
        controls[qid] = by_question[question]
    first_retrieval = next(event for event in state["execution_trace"] if event["node"] == "retrieve")
    return {"original": original, "original_metrics": metrics,
            "first_batches": list(first.values()), "initial_plans": plans,
            "first_selected_atomic_ids": selected_atoms(first_retrieval),
            "goal_controls": controls, "control_calls": len(by_question)}


def expansion_scores(case, state, data, review, config):
    if not data:
        return {}, []
    k = config["top_k"]
    cap = config["article_cap"]
    original = {"subquery_id": "original", "round": 1, "hits": data["original"]}
    if "first_selected_atomic_ids" in data:
        ranked = {"original": [cid for row in data["original"] for cid in atomic_ids(row)],
                  "expanded": data["first_selected_atomic_ids"]}
    else:
        ranked = {key: [row["chunk_id"] for row in round_robin(batches, [], top_k=k, article_cap=cap)]
                  for key, batches in (("original", [original]), ("expanded", data["first_batches"]))}
    scores = {}
    by_id = {plan["subquery_id"]: plan for plan in state["sub_queries"]}
    details = []
    for index, batch in enumerate(data["first_batches"]):
        qid = batch["subquery_id"]
        expected = explicit_locations(by_id[qid]["question"])
        plan = data["initial_plans"].get(qid, {})
        actual = explicit_locations(batch["queries"]["sparse_query"] + "\n" + plan.get("english_semantic_query", ""))
        details.append({"batch_index": index, "subquery_id": qid, "explicit_locations": expected,
                        "expanded_locations": actual, "retained_locations": [loc for loc in expected if loc in actual]})
    scores["explicit_location_retention"] = ratio(sum(len(r["retained_locations"]) for r in details),
                                                  sum(len(r["explicit_locations"]) for r in details))
    if case.answerable:
        values = {key: evidence_scores(case.expected_evidence_groups, ids)
                  for key, ids in ranked.items()}
        for key in values["original"]:
            scores[f"expansion_delta_{key}"] = ratio(values["expanded"][key]["value"] -
                                                     values["original"][key]["value"], 1)
            scores[f"original_{key}"] = values["original"][key]
            scores[f"expanded_{key}"] = values["expanded"][key]
        if review and review.objective_matches and data.get("goal_controls"):
            groups_by_goal = {q.subquery_id: set(q.expected_evidence) for q in case.expected_subqueries}
            deltas = []
            for entry, batch in zip(details, data["first_batches"], strict=True):
                qid = batch["subquery_id"]
                goal = review.objective_matches.get(qid)
                groups = [g for g in case.expected_evidence_groups
                          if g.group_id in groups_by_goal.get(goal, set())]
                if not groups:
                    continue
                control = data["goal_controls"][qid]
                before, after = [evidence_scores(groups, [cid for row in hit_set for cid in atomic_ids(row)])
                                 for hit_set in (control["hits"], batch["hits"])]
                delta = after["gold_group_recall"]["value"] - before["gold_group_recall"]["value"]
                entry.update({"original_goal_evidence": before, "expanded_goal_evidence": after})
                deltas.append(delta)
            scores["matched_goal_expansion_delta_gold_group_recall"] = ratio(sum(deltas), len(deltas))
    if review and review.expansion:
        reviewed = [item.batch_index for item in review.expansion]
        if len(set(reviewed)) != len(reviewed) or any(i >= len(details) for i in reviewed):
            raise ValueError("Query expansion review identifies an invalid first-batch index")
        for field in ("legal_terms_accurate", "meaning_preserved", "english_search_quality"):
            scores[field] = ratio(sum(getattr(row, field) for row in review.expansion), len(reviewed))
    return scores, details


def corrective_observation(state, config, *, observed_selection=False):
    trace = state["execution_trace"]
    first = {}
    initial_coverage = {}
    rewrites = []
    for index, event in enumerate(trace):
        if event["node"] == "correct":
            rewrites.append({"trace_index": index, "queries": event.get("pending_queries", []),
                             "attempt": event["rewrite_count"]})
        if event["node"] == "retrieve":
            for batch in event.get("retrieved_chunks", []):
                first.setdefault(batch["subquery_id"], batch)
        if event["node"] == "coverage":
            for assessment in event.get("coverage_assessments", []):
                initial_coverage.setdefault(assessment["subquery_id"], assessment)
    if not first:
        return None
    initial = list(first.values())
    if observed_selection:
        transitions = corrective_transitions(trace)
        later = [batch for transition in transitions for batch in trace[transition["trace_index"]]["retrieved_chunks"]
                 if "reused_from_round" not in batch]
        initial_ids = selected_atoms(next(event for event in trace if event["node"] == "retrieve"))
        before, after = ((transitions[0]["before_ids"], transitions[-1]["after_ids"])
                         if transitions else (initial_ids, initial_ids))
    else:
        def ranked(batches):
            return [r["chunk_id"] for r in round_robin(batches, [], top_k=config["top_k"],
                                                     article_cap=config["article_cap"])]

        corrected = {(entry["subquery_id"], tuple(sorted((k, v) for k, v in entry.items() if k != "subquery_id")))
                     for rewrite in rewrites for entry in rewrite["queries"]}
        later = [batch for batch in state["retrieved_chunks"]
                 if batch["round"] > first[batch["subquery_id"]]["round"]
                 and "reused_from_round" not in batch
                 and (batch["subquery_id"], tuple(sorted(batch["queries"].items()))) in corrected]
        transitions = None
        before, after = ranked(initial), ranked([*initial, *later])
    return {"before_ids": before, "after_ids": after, "selection_transitions": transitions,
            "initial_batches": initial, "rewrite_batches": later, "rewrites": rewrites,
            "initial_coverage": list(initial_coverage.values()), "final_coverage": state["coverage_assessments"],
            "final_coverage_trace_index": next((i for i in reversed(range(len(trace)))
                                                if "coverage_assessments" in trace[i]), None),
            "resolved_targets": sorted({batch["subquery_id"] for batch in later})}


def corrective_transitions(trace):
    """An actual correction executes on the immediately following retrieve edge."""
    transitions = []
    previous = None
    for index, event in enumerate(trace):
        if "selected_evidence" not in event:
            continue
        current = selected_atoms(event)
        if (index and trace[index - 1]["node"] == "correct" and event["node"] == "retrieve"
                and any("reused_from_round" not in batch for batch in event.get("retrieved_chunks", []))):
            transitions.append({"trace_index": index, "before_ids": previous, "after_ids": current})
        previous = current
    return transitions


def corrective_scores(case, data, coverage_labels):
    if not data:
        return {}
    triggered = bool(data["rewrites"])
    scores = {"corrective_trigger_rate": ratio(int(triggered), 1)}
    if not case.answerable:
        return scores
    before, after = [evidence_scores(case.expected_evidence_groups, data[key])
                     for key in ("before_ids", "after_ids")]
    missing = not before["full_recall"]["value"]
    scores["corrective_recovery_rate"] = ratio(int(triggered and missing and after["full_recall"]["value"]),
                                               int(triggered and missing))
    for metric in ("chunk_recall", "gold_group_recall"):
        scores[f"incremental_{metric}"] = ratio(after[metric]["value"] - before[metric]["value"], 1)
        scores[f"initial_{metric}"] = before[metric]
        scores[f"post_rewrite_{metric}"] = after[metric]
    if data.get("selection_transitions") is not None:
        pairs = [(evidence_scores(case.expected_evidence_groups, step["before_ids"]),
                  evidence_scores(case.expected_evidence_groups, step["after_ids"]))
                 for step in data["selection_transitions"]]
        for metric in ("full_recall", "chunk_recall", "gold_group_recall"):
            scores[f"executed_transition_delta_{metric}"] = ratio(
                sum(post[metric]["value"] - pre[metric]["value"] for pre, post in pairs), len(pairs))
    last = {}
    for label in sorted(coverage_labels, key=lambda row: row["trace_index"]):
        last[label["subquery_id"]] = label
    covered = {row["subquery_id"] for row in data["final_coverage"] if row["coverage_status"] == "Covered"}
    reviewed = [last[qid] for qid in set(data["resolved_targets"]) & covered & last.keys()
                if last[qid]["actual_coverage"] == "Covered"
                and last[qid]["trace_index"] == data.get("final_coverage_trace_index")]
    scores["false_recovery_rate"] = ratio(sum(row["expected_coverage"] != "Covered" for row in reviewed),
                                          len(reviewed))
    return scores


def cross_observations(state, store, chunks):
    sources = dict(chunks)
    for batch in state.get("retrieved_chunks", []):
        sources.update((hit["chunk_id"], hit) for hit in batch["hits"])
    previous = []
    observations = []
    for index, event in enumerate(state["execution_trace"]):
        if event["node"] == "cross" and "merged_chunk_ids" in event:
            edges = []
            for edge in event.get("cross_reference_chunks", []):
                source = sources.get(edge["source_chunk_id"])
                if source is None:
                    raise ValueError("Cross-reference source chunk is absent from the observed candidate batches")
                target_id = edge["chunk"]["chunk_id"]
                resolved = any(ref["reference_id"] == edge["reference_id"]
                               and ref["source_node_id"] == edge["source_node_id"]
                               and ref["target_node_id"] == edge["target_node_id"]
                               and ref["target_structure_path"] == edge["target_path"]
                               and any(c["chunk_id"] == target_id and c["document_id"] == ref["target_document_id"]
                                       for c in store.targets[ref["target_node_id"]])
                               for segment in source["source_segment_ids"] for ref in store.references[segment])
                if not resolved:
                    raise ValueError("Cross-reference expansion is not backed by a resolved Stage 02 edge")
                edges.append(edge)
            after = selected_atoms(event) if "selected_evidence" in event else event["merged_chunk_ids"]
            observations.append({"trace_index": index, "before_ids": previous, "after_ids": after,
                                 "edges": edges, "duration_ms": event["duration_ms"]})
        previous = (selected_atoms(event) if "selected_evidence" in event
                    else event.get("merged_chunk_ids", previous))
    return observations


def cross_scores(case, observations):
    scores = {"cross_reference_trigger_rate": ratio(int(bool(observations)), 1)}
    if not case.answerable or not observations:
        return scores
    relevant = {c.chunk_id for c in case.source_evidence}
    added, hit, deltas = set(), set(), []
    for step in observations:
        before, after = set(step["before_ids"]), set(step["after_ids"])
        new_targets = {edge["chunk"]["chunk_id"] for edge in step["edges"]} - before
        added.update(new_targets)
        hit.update(new_targets & after & relevant)
        old = evidence_scores(case.expected_evidence_groups, before)["full_recall"]["value"]
        new = evidence_scores(case.expected_evidence_groups, after)["full_recall"]["value"]
        deltas.append(new - old)
    scores["cross_reference_evidence_gain"] = ratio(len(hit), 1)
    scores["incremental_full_recall"] = ratio(sum(deltas), len(observations))
    scores["expansion_precision"] = ratio(len(added & relevant), len(added))
    scores["expansion_targets_outside_labeled_evidence"] = ratio(len(added - relevant), 1)
    return scores

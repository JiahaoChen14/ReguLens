"""Extract the recorded generator inputs and their changes from the Agent trace."""

from regulens.dual_retrieval import atomic_ids


def generation_observation(state):
    attempts = []
    previous = {}
    for index, event in enumerate(state["execution_trace"]):
        if event["node"] == "verify" and attempts:
            attempts[-1]["verifier_feedback"] = event.get("verification_result")
        if event["node"] != "generate":
            continue
        captured = event.get("generation_input")
        if captured is None:
            raise ValueError(f"Missing actual generation input at trace index {index}")
        sources = captured["source_evidence"]
        request = captured["request"]
        evidence = [{"chunk_id": sources[item["chunk_id"]]["chunk_id"],
                     "alias": item["chunk_id"], "excerpts": list(item["excerpts"].values())}
                    for item in request["evidence"]]
        current = {item["chunk_id"]: item for item in evidence}
        delta = {
            "added_chunk_ids": [cid for cid in current if cid not in previous],
            "removed_chunk_ids": [cid for cid in previous if cid not in current],
            "changed_chunk_ids": [cid for cid in current if cid in previous and current[cid] != previous[cid]],
            "order_changed": ([cid for cid in previous if cid in current]
                              != [cid for cid in current if cid in previous]),
        }
        mapping = {row["chunk_id"]: atomic_ids(row) for row in captured["projection_inputs"]}
        attempts.append({**captured, "trace_index": index, "attempt": len(attempts) + 1, "context": evidence,
                         "atomic_mapping": mapping, "context_delta": delta if attempts else None,
                         "generation_feedback": event.get("verification_result"), "verifier_feedback": None})
        previous = current
    return {"generation_attempts": attempts, "generation_context": attempts[-1]["context"] if attempts else [],
            "generation_context_source": "generator_request" if attempts else "generation_not_attempted"}

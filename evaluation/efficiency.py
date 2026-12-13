"""Summarize original-run counters and clocks, preserving missing measurements."""

from collections import defaultdict
from math import ceil, isfinite

from .metrics import ratio


def number(value):
    return type(value) in (int, float) and isfinite(value) and value >= 0


def measurements(values, eligible=None):
    observed = [value for value in values if number(value)]
    count = len(observed)
    total = sum(observed) if count else None
    eligible = len(values) if eligible is None else eligible
    return {"sum": total, "mean": total / count if count else None,
            "measured": count, "eligible": eligible, "coverage": ratio(count, eligible)["value"]}


def call_tokens(calls, eligible):
    inputs = [call.get("input_tokens") for call in calls]
    outputs = [call.get("output_tokens") for call in calls]
    return {"input": measurements(inputs, eligible), "output": measurements(outputs, eligible),
            "total": measurements([a + b for a, b in zip(inputs, outputs, strict=True)
                                   if number(a) and number(b)], eligible)}


def prompt_cache(calls, eligible):
    return measurements([int(value > 0) for call in calls
                         if number(value := call.get("cached_input_tokens"))], eligible)


def trace_visits(state, *, legacy):
    visits = []
    for index, event in enumerate(state.get("execution_trace", [])):
        node = event["node"]
        calls = event.get("llm_calls")
        batches = event.get("retrieved_chunks")
        if node != "retrieve":
            invocations = cache_hits = 0
        else:
            invocations = event.get("retriever_invocations")
            cache_hits = event.get("retrieval_cache_hits")
            if isinstance(batches, list):
                reused = sum("reused_from_round" in batch for batch in batches)
                if legacy and invocations is None:
                    invocations = len(batches) - reused
                if cache_hits is None:
                    cache_hits = reused
        visits.append({"trace_index": index, "node": node, "duration_ms": event.get("duration_ms"),
                       "llm_calls": len(calls) if calls is not None else None,
                       "retriever_calls": invocations, "retrieval_cache_hits": cache_hits,
                       "calls": calls or []})
    return visits


def retry_counts(state):
    trace = state.get("execution_trace")
    if not trace or state.get("status") in {"running", "error"}:
        return {}
    counts = {}
    if all(isinstance(event.get("llm_calls"), list) for event in trace):
        requests = retries = 0
        for event in trace:
            calls = event["llm_calls"]
            for index, call in enumerate(calls):
                prior = calls[index - 1] if index else {}
                retry = call.get("schema_retry", bool(prior.get("schema_issues")
                                                     and prior.get("stage") == call.get("stage")
                                                     and call.get("stage") not in {"generate", "verify"}))
                if retry:
                    retries += 1
                else:
                    requests += 1
        counts["schema_retry_rate"] = ratio(retries, requests)
    if not state.get("retrieval_only"):
        attempts = sum(event["node"] == "generate" for event in trace)
        counts["generation_retry_rate"] = ratio(int(attempts > 1), int(attempts > 0))
    if any(event["node"] == "retrieve" for event in trace):
        corrections = [index for index, event in enumerate(trace) if event["node"] == "correct"]
        counts["corrective_retrieval_trigger_rate"] = ratio(int(bool(corrections)), 1)
        if all(isinstance(trace[i].get("pending_queries"), list) for i in corrections):
            counts["retrieval_rewrite_rate"] = ratio(int(any(trace[i]["pending_queries"] for i in corrections)), 1)
        following = [trace[i + 1] for i in corrections if i + 1 < len(trace) and trace[i + 1]["node"] == "retrieve"]
        if all(isinstance(event.get("retrieved_chunks"), list) for event in following):
            executed = any("reused_from_round" not in batch
                           for event in following for batch in event["retrieved_chunks"])
            counts["actual_corrective_retrieval_execution_rate"] = ratio(int(executed), 1)
            counts["corrective_execution_given_trigger"] = ratio(int(executed), int(bool(corrections)))
    return counts


def per_case(row, *, legacy):
    state = row.get("agent")
    visits = trace_visits(state, legacy=legacy) if state else []
    calls = [call for visit in visits for call in visit["calls"]]
    usage = state.get("token_usage", {}) if state else {}
    llm_calls = state.get("llm_calls") if state else None
    tokens = call_tokens(calls, llm_calls)
    observed_llm_calls = sum(visit["llm_calls"] or 0 for visit in visits)
    for field in ("input", "output"):
        if tokens[field]["sum"] is None and number(usage.get(field)):
            tokens[field]["sum"] = usage[field]
    counts_complete = bool(visits) and all(visit["retriever_calls"] is not None for visit in visits)
    cache_complete = bool(visits) and all(visit["retrieval_cache_hits"] is not None for visit in visits)
    return {"agent_observed": bool(state), "agent_wall_ms": row.get("agent_wall_ms"),
            "llm_calls": llm_calls, "traced_llm_calls": observed_llm_calls if visits else None,
            "retriever_calls": sum(visit["retriever_calls"] for visit in visits) if counts_complete else None,
            "retrieval_target_calls": state.get("retriever_calls") if state else None,
            "retrieval_cache_hits": sum(visit["retrieval_cache_hits"] for visit in visits) if cache_complete else None,
            "llm_prompt_cache_hits": prompt_cache(calls, llm_calls),
            "tokens": tokens, "visits": visits, "retries": retry_counts(state) if state else {}}


RETRY_METRICS = ("schema_retry_rate", "generation_retry_rate", "retrieval_rewrite_rate",
                 "corrective_retrieval_trigger_rate", "actual_corrective_retrieval_execution_rate",
                 "corrective_execution_given_trigger")


def summarize(cases):
    efficiency = [case["efficiency"] for case in cases]
    usage = {key: measurements([case[key] for case in efficiency])
             for key in ("llm_calls", "retriever_calls", "retrieval_target_calls", "retrieval_cache_hits")}
    judge_calls = [1 if "judge_usage" in case else
                   case.get("details", {}).get("ragas", {}).get("usage", {}).get("llm_calls") for case in cases]
    usage["judge_llm_calls"] = measurements(judge_calls)
    usage["judge_embedding_calls"] = measurements(
        [case.get("details", {}).get("ragas", {}).get("usage", {}).get("embedding_calls") for case in cases])
    cache = [case["llm_prompt_cache_hits"] for case in efficiency]
    usage["llm_prompt_cache_hits"] = measurements(
        [item["sum"] for item in cache if item["measured"] == item["eligible"]], len(cases))
    latency = measurements([case["agent_wall_ms"] for case in efficiency])
    ordered = sorted(case["agent_wall_ms"] for case in efficiency if number(case["agent_wall_ms"]))
    latency.update({name: ordered[ceil(p * len(ordered)) - 1] if ordered else None
                    for name, p in (("p50", .5), ("p95", .95))})
    tokens = {}
    for key in ("input", "output", "total"):
        records = [case["tokens"][key] for case in efficiency]
        tokens[key] = {
            "reported_per_question": measurements([item["sum"] for item in records]),
            "complete_per_question": measurements([item["sum"] for item in records
                                                    if item["measured"] == item["eligible"]], len(cases)),
            "call_coverage": ratio(sum(item["measured"] for item in records),
                                   sum(case["llm_calls"] or 0 for case in efficiency)),
        }
    by_node = defaultdict(list)
    for case in efficiency:
        for visit in case["visits"]:
            by_node[visit["node"]].append(visit)
    nodes = {}
    for name, visits in sorted(by_node.items()):
        calls = [call for visit in visits for call in visit["calls"]]
        nodes[name] = {"visits": len(visits),
                       "latency_ms": measurements([visit["duration_ms"] for visit in visits]),
                       **{key: measurements([visit[key] for visit in visits])
                          for key in ("llm_calls", "retriever_calls", "retrieval_cache_hits")},
                       "tokens": call_tokens(calls, len(calls)), "llm_prompt_cache_hits": prompt_cache(calls, len(calls))}
    retries = {}
    for key in RETRY_METRICS:
        records = [case["retries"][key] for case in efficiency if key in case["retries"]]
        retries[key] = {**ratio(sum(row["numerator"] for row in records),
                                sum(row["denominator"] for row in records)),
                        "measured_cases": len(records), "selected_cases": len(cases),
                        "eligible_cases": sum(row["denominator"] > 0 for row in records)}
    return {"usage_per_question": usage, "tokens": tokens, "agent_wall_latency_ms": latency,
            "llm_prompt_cache_measurement_coverage": ratio(sum(item["measured"] for item in cache),
                                                            sum(case["llm_calls"] or 0 for case in efficiency)),
            "nodes": nodes, "retries": retries, "agent_cases": sum(case["agent_observed"] for case in efficiency)}

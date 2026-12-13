"""LangGraph workflow and stable Stage 05 API."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import dataclass
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import re
from time import perf_counter

import httpx
from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from .agent_model import ChatModel
from .answer_scope import (
    assumed_classification, disclosure_branch, missing_statute, other_enterprise_rule, premarket_only, project_scope,
)
from .answer_dates import application_date, deadlines, order_deadline
from .answer_focus import FEE_GAP, asks_fee_amount, focus_excerpts, material_checks, payer_only
from .agent_recovery import plan_recovery, retain_supported, retained_claims
from .rule_scope import comparison_links, fine_actor, fine_subject, rule_links, scope_instruction
from .agent_retrieval import SnapshotEvidence, explicit_locations, matches_location, query_signature, round_robin, rule_plan
from .agent_schema import (
    AgentState, AnswerClaim, AnswerDraft, EvidenceCoverage, GradeReport, Plan, Queries, SubQuery, Understanding,
)
from .agent_verifier import COORDINATES, verify_claims
from .legal_conditions import coverage_spans, generation_conditions
from .dual_retrieval import atomic_ids, select_covered_evidence, select_evidence
from .retrieval import Retriever
from .retrieval_targets import (
    CJK, TARGET_RETRY, TargetPlan, complete_grounded_targets, refine_target_query, rewrite_rejection, target_request, validate_plan,
)
from .reranker import QUERY_MODES, ce_query
from .structural_chunks import tokenizer_at


STRATEGIES = ("A", "B", "C", "D", "E")
PROMPTS = Path(__file__).with_name("agent_prompts")


@dataclass(frozen=True)
class AgentConfig:
    top_k: int = 10
    article_cap: int = 3
    max_rewrites: int = 2
    max_rounds: int = 6
    max_queries_per_round: int = 4
    max_retriever_calls: int = 10
    max_cross_depth: int = 2
    max_cross_chunks: int = 6
    max_chunks_per_reference: int = 2
    max_generation_attempts: int = 2

    ce_query_mode: str = "target_query"

    def __post_init__(self):
        if self.ce_query_mode not in QUERY_MODES:
            raise ValueError("Invalid CE query mode")
        for key, value in vars(self).items():
            if key == "ce_query_mode":
                continue
            minimum = 0 if key in {"max_rewrites", "max_cross_depth", "max_cross_chunks"} else 1
            if type(value) is not int or not minimum <= value <= 32:
                raise ValueError(f"Invalid budget {key}")
        if self.max_rewrites > 2:
            raise ValueError("At most two rewrite rounds are allowed")


class ReguLensAgent:
    """Reuse this instance across requests. Each invocation owns its state and trace."""

    def __init__(self, retriever, model, *, config=None, evidence=None):
        self.retriever = retriever
        self.model = model
        self.config = config or AgentConfig()
        self.evidence = evidence if evidence is not None else SnapshotEvidence(retriever.corpus.path)
        self.prompts = {path.stem: path.read_text(encoding="utf-8").strip() for path in PROMPTS.glob("*.txt")}
        self.graph = self._build_graph()

    def invoke(self, question: str, *, strategy="E", retrieval_only=False, stop_after_first_retrieval=False) -> AgentState:
        """Return invocation state, optionally stopping at the first retrieval checkpoint."""
        if not isinstance(question, str) or not question.strip():
            raise ValueError("question must be a non-blank string")
        if strategy not in STRATEGIES or (strategy in "AB" and not retrieval_only):
            raise ValueError("A and B are retrieval-only benchmark strategies")
        state = AgentState(
            original_question=question, input_language="zh" if CJK.search(question) else "en",
            intent="", task_type="Unclear", sub_queries=[], explicit_locations=[], needs_regulation=True,
            cross_reference=False, dense_query="", sparse_query="", rerank_query="", rewrite_count=0,
            retrieval_round=0, retriever_calls=0, retrieved_chunks=[], merged_chunks=[], graded_chunks=[],
            coverage_assessments=[], cross_reference_chunks=[], claims=[], answer="", citations=[],
            verification_result={}, execution_trace=[], status="running", llm_calls=0,
            token_usage={"input": None, "output": None, "reported_calls": 0},
            generation_attempts=0, work=[], strategy=strategy, retrieval_only=retrieval_only,
            corrections={}, pending_queries=[],
        )
        if stop_after_first_retrieval and not retrieval_only:
            raise ValueError("Stopping at first retrieval requires retrieval_only")
        return self.graph.invoke(state, {"recursion_limit": 24 + 5 * self.config.max_rounds
                                         + 3 * self.config.max_cross_chunks
                                         + 3 * self.config.max_generation_attempts},
                                 interrupt_after=["retrieve"] if stop_after_first_retrieval else None)

    def _timed(self, name, method, state):
        started = perf_counter()
        usage = state["token_usage"].copy()
        calls = []
        generation = {}

        def complete(stage, data, schema, correction):
            call = {"stage": stage, "schema": schema.__name__}
            if correction:
                call["schema_retry"] = True
            calls.append(call)
            call_started = perf_counter()
            try:
                if self.model is None:
                    raise ValueError("This strategy requires a structured model")
                system = stage_prompt(self.prompts, stage, data)
                if correction and stage == "bilingual_targets":
                    system += TARGET_RETRY
                elif correction:
                    system += ("\nThe previous response failed JSON/schema validation. Start a new concise JSON object, "
                               "use only schema keys, close all lists and objects. Schema issues: " + repr(correction))
                reply = self.model.complete(stage, system, data, schema)
                call.update(input_tokens=reply.input_tokens, output_tokens=reply.output_tokens)
                if (cached := getattr(reply, "cached_input_tokens", None)) is not None:
                    call["cached_input_tokens"] = cached
                if reply.input_tokens is not None or reply.output_tokens is not None:
                    usage["reported_calls"] += 1
                for key, value in (("input", reply.input_tokens), ("output", reply.output_tokens)):
                    if value is not None:
                        usage[key] = (usage[key] or 0) + value
                result = schema.model_validate_json(reply.content)
                if stage == "bilingual_targets":
                    try:
                        validate_plan(data["original_question"], data["original_language"], result)
                    except ValueError:
                        call["schema_issues"] = [{"path": ["targets"], "type": "invalid_target"}]
                        raise
                return result
            except (ValidationError, httpx.HTTPError, ValueError, KeyError, TypeError, IndexError) as exc:
                call["error_type"] = type(exc).__name__
                if isinstance(exc, ValidationError):
                    call["schema_issues"] = [{"path": list(issue["loc"]), "type": issue["type"]}
                                             for issue in exc.errors(include_input=False)]
                raise ModelOutputError(stage, exc) from exc
            finally:
                call["duration_ms"] = (perf_counter() - call_started) * 1000

        def ask(stage, data, schema):
            try:
                return complete(stage, data, schema, None)
            except ModelOutputError:
                issues = calls[-1].get("schema_issues")
                if not issues or stage in {"generate", "verify"}:
                    raise
            return complete(stage, data, schema, issues)

        try:
            updates = method(state, ask, observation=generation) if name == "generate" else method(state, ask)
        except ModelOutputError as exc:
            error = {"stage": exc.stage, "type": type(exc.__cause__).__name__}
            if name in {"generate", "verify"}:
                updates = {"generation_attempts": state["generation_attempts"] + (name == "generate"),
                           "claims": [], "citations": [], "verification_result": {"passed": False, "error": error},
                           "recovery": {"action": "stop", "reason": "model_error"}}
            else:
                updates = {"status": "error", "answer": "模型调用或结构化输出失败，当前没有可核验的完整结论。",
                           "error": error}
        trace = {"node": name, "duration_ms": (perf_counter() - started) * 1000, "llm_calls": calls,
                 "retrieval_round": updates.get("retrieval_round", state["retrieval_round"]),
                 "rewrite_count": updates.get("rewrite_count", state["rewrite_count"])}
        keys = ("status", "input_language", "intent", "needs_regulation", "cross_reference", "task_type",
                "explicit_locations", "sub_queries", "target_planning", "pending_queries", "graded_chunks",
                "evidence_selection", "recovery", "rewrite_decisions", "coverage_keys", "coverage_reused",
                "coverage_assessments", "claims", "citations", "verification_result", "error")
        trace.update({key: updates[key] for key in keys if key in updates})
        if generation:
            trace["generation_input"] = generation
        if name == "retrieve":
            batches = updates.get("retrieved_chunks", [])[len(state["retrieved_chunks"]):]
            fresh = sum("reused_from_round" not in batch for batch in batches)
            shared = self._uses_bilingual(state) or (self._structural and self._structural.enabled)
            trace["retriever_invocations"] = int(bool(fresh)) if shared else fresh
            trace["retrieval_cache_hits"] = len(batches) - fresh
            previous = {cid for row in state["merged_chunks"] for cid in atomic_ids(row)}
            trace["new_selected_atoms"] = sorted({cid for row in updates.get("merged_chunks", [])
                                                  for cid in atomic_ids(row)} - previous)
        for key in ("retrieved_chunks", "cross_reference_chunks"):
            if key in updates:
                trace[key] = updates[key][len(state[key]):]
        if "merged_chunks" in updates:
            trace["merged_chunk_ids"] = [row["chunk_id"] for row in updates["merged_chunks"]]
            trace["selected_evidence"] = [
                {"chunk_id": row["chunk_id"], "atomic_chunk_ids": atomic_ids(row)}
                for row in updates["merged_chunks"]
            ]
        return {**updates, "execution_trace": [*state["execution_trace"], trace],
                "llm_calls": state["llm_calls"] + len(calls), "token_usage": usage}

    def _understand(self, s, ask):
        explicit = explicit_locations(s["original_question"])
        if s["strategy"] in "AB":
            return {"explicit_locations": explicit, "intent": "retrieval benchmark"}
        result = ask("understand", {"original_question": s["original_question"], "language": s["input_language"],
                                    "explicit_locations": explicit}, Understanding)
        return {**result.model_dump(exclude={"multiple_goals"}), "explicit_locations": explicit,
                "task_type": "Multi-hop" if result.multiple_goals else "Single-hop"}

    def _decompose(self, s, ask):
        question = s["original_question"]
        if self._uses_bilingual(s):
            language = s["input_language"]
            try:
                plan = ask("bilingual_targets", {"original_question": question, "original_language": language},
                           TargetPlan)
                targets = complete_grounded_targets(question, language, validate_plan(question, language, plan))
            except (ModelOutputError, ValueError) as exc:
                fallback = SubQuery(subquery_id="q1", question=question, purpose=question,
                                    expected_evidence=question, dependencies=[], dense_query=question,
                                    sparse_query=question, rerank_query=question)
                return {"sub_queries": [fallback.model_dump()], "task_type": s["task_type"],
                        "target_planning": {"status": "global_fallback", "reason": str(exc)}}
            queries = []
            for target in targets:
                objective = SubQuery(subquery_id=target.target_id, question=target.original_query,
                                     purpose=target.target_description, expected_evidence=target.target_description,
                                     dependencies=[])
                queries.append({**objective.model_dump(), **target_request(target)})
            return {"sub_queries": queries, "task_type": "Multi-hop" if len(queries) > 1 else "Single-hop",
                    "target_planning": {"status": "planned", "targets": [t.model_dump() for t in targets]}}
        if s["strategy"] in "AB":
            queries = rule_plan(question, 1 if s["strategy"] == "A" else self.config.max_queries_per_round)
            task_type = "Multi-hop" if len(queries) > 1 else "Single-hop"
        else:
            plan = ask("decompose", {"original_question": question, "intent": s["intent"],
                                     "initial_task_type": s["task_type"], "cross_reference": s["cross_reference"],
                                     "explicit_locations": s["explicit_locations"]}, Plan)
            queries = [SubQuery.model_validate(q.model_dump()) for q in plan.sub_queries]
            task_type = plan.task_type
            if task_type == "Single-hop":
                queries[0].question = question
        return {"sub_queries": [q.model_dump() for q in queries], "task_type": task_type}

    def _remaining(self, s):
        return min(self.config.max_queries_per_round, self.config.max_retriever_calls - s["retriever_calls"])

    @property
    def _structural(self):
        return getattr(getattr(self.retriever, "config", None), "structural", None)

    def _uses_bilingual(self, s):
        config = getattr(self.retriever, "config", None)
        return getattr(config, "target_planner", "legacy") == "bilingual" and s["strategy"] not in "AB"

    def _uses_recovery(self, s):
        return (self._uses_bilingual(s)
                and getattr(self.retriever.config, "evidence_recovery", False)
                and s.get("target_planning", {}).get("status") == "planned")

    def _ready(self, s):
        covered = {q["subquery_id"] for q in s["sub_queries"] if q["status"] == "covered"}
        return [q for q in s["sub_queries"] if q["status"] == "pending" and set(q["dependencies"]) <= covered]

    @staticmethod
    def _context(s, query):
        return {"original_question": s["original_question"], "explicit_locations": s["explicit_locations"],
                "objective": {k: query[k] for k in ("subquery_id", "question", "purpose", "expected_evidence")}}

    def _expand(self, s, ask):
        plans, queries = [], []
        bilingual = self._uses_bilingual(s)
        ready = {q["subquery_id"] for q in self._ready(s)[:self._remaining(s)]}
        evidence = {row["chunk_id"]: row for row in s["merged_chunks"]}
        for query in s["sub_queries"]:
            if query["subquery_id"] in ready:
                if bilingual:
                    if self._uses_recovery(s):
                        text = refine_target_query(s["original_question"], query["target"])
                        query = dict(query, dense_query=text, sparse_query=text, rerank_query=text)
                    queries.append(self._query_entry(s, query))
                    plans.append(query)
                    continue
                if s["strategy"] not in "AB":
                    dependencies = [row for row in s["coverage_assessments"]
                                    if row["subquery_id"] in query["dependencies"]]
                    prerequisites = [{"coverage": row,
                                      "evidence": [model_chunk(evidence[cid], cid) for cid in row["supporting_chunk_ids"]
                                                   if cid in evidence]} for row in dependencies]
                    result = ask("expand", {**self._context(s, query), "prerequisites": prerequisites}, Queries)
                    dense = query["question"]
                    if dense != s["original_question"]:
                        dense = f"{dense}\n{s['original_question']}"
                    if prerequisites and s["input_language"] == "en":
                        dense = result.english_semantic_query
                    elif prerequisites:
                        dense = f"{dense}\n{result.english_semantic_query}"
                    query = {**query, **result.model_dump(), "dense_query": dense}
                structural = self._structural
                mode = structural.ce_query_mode if structural and structural.enabled else self.config.ce_query_mode
                query = {**query, "rerank_query": ce_query(query["question"], s["original_question"], mode)}
                queries.append(self._query_entry(s, query))
            plans.append(query)
        return {"sub_queries": plans, "pending_queries": queries}

    @staticmethod
    def _query_entry(s, query):
        return {"subquery_id": query["subquery_id"], "query": s["original_question"],
                **{key: query[key] for key in ("dense_query", "sparse_query", "rerank_query", "target")
                   if key in query}}

    def _retrieve(self, s, _ask):
        round_number = s["retrieval_round"] + 1
        signatures = {query_signature(batch["queries"]) for batch in s["retrieved_chunks"]}
        work = []
        for entry in s["pending_queries"]:
            args = {key: value for key, value in entry.items() if key != "subquery_id"}
            signature = query_signature(args)
            if signature in signatures:
                work.append((entry["subquery_id"], args, False))
            else:
                signatures.add(signature)
                work.append((entry["subquery_id"], args, True))

        def search(item):
            qid, args, invoke = item
            if not invoke:
                return None
            metrics = {}
            hits = self.retriever.retrieve(**args, retrieval_mode="hybrid_rerank",
                                           top_k=self.config.top_k, metrics=metrics)
            return {"subquery_id": qid, "round": round_number, "queries": args, "hits": hits, "metrics": metrics}

        bilingual = self._uses_bilingual(s)
        if (bilingual or (self._structural and self._structural.enabled)) and any(item[2] for item in work):
            trace = {}
            active = {qid: args for qid, args, invoke in work if invoke}
            targets = active if not bilingual or s["target_planning"]["status"] == "planned" else {}
            self.retriever.retrieve_objectives(s["original_question"], targets, top_k=self.config.top_k,
                                               metrics=trace)
            rows = {row["chunk_id"]: row for row in trace["ranking"]}
            fresh = []
            for qid, args, invoke in work:
                if not invoke:
                    fresh.append(None)
                    continue
                rankings = trace["target_rankings"]
                hits = [dict(rows[hit["chunk_id"]], rank=hit["rank"], reranker_score=hit["score"],
                             retrieval_score=hit["score"])
                        for hit in rankings.get(qid, rankings.get("global"))["ranking"]]
                fresh.append({"subquery_id": qid, "round": round_number, "queries": args, "hits": hits,
                              "metrics": trace if qid == next(iter(active)) else {}})
        elif len(work) == 1:
            fresh = [search(work[0])]
        else:
            with ThreadPoolExecutor(max_workers=self.config.max_queries_per_round) as pool:
                fresh = list(pool.map(search, work))
        batches = list(s["retrieved_chunks"])
        for (qid, args, _), batch in zip(work, fresh, strict=True):
            if batch is None:
                source = next(row for row in [*batches, *(r for r in fresh if r)]
                              if query_signature(row["queries"]) == query_signature(args))
                batch = {**source, "subquery_id": qid, "round": round_number, "queries": args,
                         "metrics": {}, "reused_from_round": source["round"]}
            batches.append(batch)
        qids = list(dict.fromkeys(qid for qid, _, _ in work))
        plans = [{**q, "status": "searched"} if q["subquery_id"] in qids else q for q in s["sub_queries"]]
        selection = {}
        merged = self._merge(s, batches, s["cross_reference_chunks"], selection=selection)
        args = work[0][1]
        return {"retrieved_chunks": batches, "merged_chunks": merged, "work": qids, "sub_queries": plans,
                "evidence_selection": selection,
                "retrieval_round": round_number, "retriever_calls": s["retriever_calls"] + sum(r is not None for r in fresh),
                **{key: args[key] for key in ("dense_query", "sparse_query", "rerank_query")}}

    def _merge(self, s, batches, expansions, *, selection=None):
        if self._uses_bilingual(s) or (self._structural and self._structural.enabled):
            size = sum(len(batch["hits"]) for batch in batches) + len(expansions)
            ranked = round_robin(batches, expansions, article_cap=None, top_k=size)
            tokenizer = tokenizer_at(self.retriever.config.embedding.path)
            recovery = self._uses_bilingual(s) and getattr(self.retriever.config, "evidence_recovery", False)
            support = prior_support(s) if recovery else {}
            reserved = {cid for ids in support.values() for cid in ids}
            if self._uses_recovery(s):
                kept, _ = select_covered_evidence(ranked, tokenizer, self.config.top_k,
                                                  metrics=selection, reserved=reserved)
            else:
                kept, _ = select_evidence(ranked, tokenizer, self.config.top_k, metrics=selection)
            if recovery:
                # Scope links still matter when planning falls back to a global query.
                question = s["original_question"]
                links = rule_links(question, s.get("explicit_locations", []), kept, ranked)
                subject = fine_subject(question)
                actor_ids = {r["chunk_id"] for r in ranked if subject and fine_actor(r) == subject}
                initial = {r["chunk_id"] for r in kept}
                dates = {r["chunk_id"] for r in ranked if application_date(question, r)}
                missing = (actor_ids | dates | {link["special"] for link in links}) - initial
                if missing:
                    preferred = missing | {link["base"] for link in links if link["special"] in missing}
                    kept, _ = select_covered_evidence(ranked, tokenizer, self.config.top_k, metrics=selection,
                                                      reserved=reserved, preferred=preferred)
                if selection is not None:
                    selected = {r["chunk_id"] for r in kept}
                    if links or actor_ids or dates:
                        selection.update(rule_links=links, recovered_candidates=sorted(missing & selected),
                                         unavailable_candidates=sorted(missing - selected))
                    if reserved:
                        selection.update(prior_support=support, unavailable_support=sorted(reserved - selected))
            return [dict(row, merged_rank=rank) for rank, row in enumerate(kept, 1)]
        return round_robin(batches, expansions, article_cap=None if s["strategy"] == "A" else self.config.article_cap,
                           top_k=self.config.top_k)

    def _grade(self, s, ask):
        # Reassess completed goals too if the merged evidence set changes.
        selected = [q for q in s["sub_queries"] if q["status"] not in {"pending", "blocked"}]
        previous = {(g["subquery_id"], g["chunk_id"]): g for g in s["graded_chunks"]}
        results = []
        for query in selected:
            qid = query["subquery_id"]
            missing = [row for row in s["merged_chunks"] if (qid, row["chunk_id"]) not in previous]
            aliases = chunk_aliases(missing)
            if aliases:
                kinds = ask("grade", {**self._context(s, query),
                                      "chunks": [model_chunk(row, alias) for alias, row in aliases.items()]}, GradeReport)
                valid = {}
                repeated = set()
                for grade in kinds.grades:
                    if grade.chunk_id in valid:
                        repeated.add(grade.chunk_id)
                    valid[grade.chunk_id] = grade.relevance
                for alias, row in aliases.items():
                    cid = row["chunk_id"]
                    relevance = valid.get(alias, "Insufficient Evidence") if alias not in repeated else "Insufficient Evidence"
                    previous[qid, cid] = {"subquery_id": qid, "chunk_id": cid, "relevance": relevance}
            results.extend(previous[qid, row["chunk_id"]] for row in s["merged_chunks"])
        return {"graded_chunks": results, "work": [q["subquery_id"] for q in selected]}

    def _coverage(self, s, ask):
        chunks = {row["chunk_id"]: row for row in s["merged_chunks"]}
        assessments, plans, keys, reused = [], [], {}, []
        previous = {a["subquery_id"]: a for a in s.get("coverage_assessments", [])}
        for query in s["sub_queries"]:
            qid = query["subquery_id"]
            if qid not in s["work"]:
                plans.append(query)
                continue
            labels = {row["chunk_id"]: row["relevance"] for row in s["graded_chunks"] if row["subquery_id"] == qid}
            question = s["original_question"] if len(s["sub_queries"]) == 1 else query["question"]
            subject = fine_subject(question)
            available = [cid for cid in labels if labels[cid] in {"Relevant", "Partially Relevant"}
                         and (not subject or fine_actor(chunks[cid]) in (None, subject))
                         and not other_enterprise_rule(question, chunks[cid])]
            relations = s.get("evidence_selection", {}).get("rule_links", [])
            comparison = comparison_links(question, relations) if len(s["sub_queries"]) == 1 else []
            paired = {link[key] for link in comparison for key in ("base", "special")}
            if paired and paired.issubset(available):
                available = [cid for cid in available if cid in paired]
            # A standalone application-date sentence is distinct from the
            # neighbouring entry-into-force sentence in the same article.
            dates = [cid for cid in available if application_date(question, chunks[cid])]
            if len(dates) == 1:
                available = dates
            aliases = chunk_aliases(chunks[cid] for cid in available)
            evidence = [{**model_chunk(row, alias), "relevance": labels[row["chunk_id"]]} for alias, row in aliases.items()]
            prior = s.get("evidence_selection", {}).get("prior_support", {}).get(qid, [])
            retained = []
            for item in evidence:
                cid = aliases[item["chunk_id"]]["chunk_id"]
                if cid in prior:
                    item["previously_supported"] = True
                    retained.append(cid)
            request = {**self._context(s, query), "evidence": evidence}
            if subject:
                request["requested_fine_actor"] = subject
            local = {r["chunk_id"]: a for a, r in aliases.items()}
            links = [dict(link, base=local[link["base"]], special=local[link["special"]])
                     for link in relations
                     if link["base"] in local and link["special"] in local]
            if links:
                request["rule_links"] = links
                if comparison:
                    request["scope_check"] = scope_instruction(comparison_links(question, links))
            request = compact_coverage(request)
            # Key every material input including order, alias binding, grades and text.
            # A previous-support marker alone adds no new source information.
            key_data = dict(request, evidence=[{k: v for k, v in item.items() if k != "previously_supported"}
                                              for item in request["evidence"]])
            keys[qid] = sha256(json.dumps([available, sorted(paired), key_data], sort_keys=True).encode()).hexdigest()
            if (previous.get(qid, {}).get("coverage_status") == "Covered"
                    and s.get("coverage_keys", {}).get(qid) == keys[qid]
                    and not s.get("recovery") and self._uses_recovery(s)):
                assessments.append(previous[qid])
                plans.append(dict(query, status="covered"))
                reused.append(qid)
                continue
            statute_gap = missing_statute(s["original_question"], evidence) if len(s["sub_queries"]) == 1 else None
            if statute_gap:
                result = EvidenceCoverage(subquery_id=qid, supporting_chunk_ids=[], coverage_status="Unanswerable",
                                          missing_information=statute_gap, reasoning=statute_gap)
            elif evidence:
                result = ask("coverage", request, EvidenceCoverage)
                ids = list(dict.fromkeys(aliases[alias]["chunk_id"] for alias in result.supporting_chunk_ids if alias in aliases))
                if result.subquery_id != qid or (result.coverage_status == "Covered" and
                        (not ids or any(alias not in aliases for alias in result.supporting_chunk_ids))):
                    result = EvidenceCoverage(subquery_id=qid, supporting_chunk_ids=retained, coverage_status="Missing",
                                              missing_information=query["expected_evidence"], reasoning="模型未提供有效证据定位。")
                else:
                    # Omission on reassessment alone cannot displace direct support.
                    # Never use historical IDs to turn an invalid response into Covered.
                    if result.coverage_status != "Unanswerable":
                        ids = list(dict.fromkeys([*ids, *retained]))
                    result.supporting_chunk_ids = ids
                if result.coverage_status == "Unanswerable":
                    missing = [location for location in explicit_locations(query["question"])
                               if self.evidence.has_location(location) and
                               not any(matches_location(row, location) for row in chunks.values())]
                    if missing:
                        result.coverage_status = "Missing"
                        result.missing_information = "尚未召回问题明确指定且在当前快照中存在的条款。"
                        result.reasoning = "固定快照的条款定位确认该目标可继续检索。"
            else:
                result = EvidenceCoverage(subquery_id=qid, supporting_chunk_ids=[], coverage_status="Missing",
                                          missing_information=query["expected_evidence"], reasoning="未检索到可用的相关证据。")
            if asks_fee_amount(question) and payer_only(item["text"] for item in evidence):
                # Liability evidence alone supplies no price. Keep explicit location
                # gaps open for the existing correction path.
                if result.coverage_status in {"Covered", "Unanswerable"}:
                    result.coverage_status = "Unanswerable"
                    result.reasoning = FEE_GAP
                result.missing_information = FEE_GAP
            if result.coverage_status == "Covered" and paired - set(local):
                result.coverage_status = "Partially Covered"
                result.missing_information = "已定位的比较规则尚缺可用的一般规定或主体限定，请补齐两者。"
                result.reasoning = result.missing_information
            if result.coverage_status == "Covered":
                # Include graded qualifications with the selected base, even
                # when the vote cited only one side. Never upgrade a vote.
                for link in links:
                    base, special = (aliases[link[key]]["chunk_id"] for key in ("base", "special"))
                    if base in result.supporting_chunk_ids or special in result.supporting_chunk_ids:
                        result.supporting_chunk_ids = list(dict.fromkeys([*result.supporting_chunk_ids, base, special]))
            assessment = result.model_dump(exclude={"condition_spans"})
            if result.coverage_status == "Covered" and (spans := coverage_spans(result, aliases)):
                assessment["condition_spans"] = spans
            assessments.append(assessment)
            plans.append({**query, "status": "covered" if result.coverage_status == "Covered" else "incomplete"})
        return {"coverage_assessments": assessments, "sub_queries": plans,
                "coverage_keys": keys, "coverage_reused": reused}

    def _correction_targets(self, s):
        if s.get("recovery", {}).get("action") == "search":
            gaps = s["recovery"]["gaps"]
            return [{**row, "coverage_status": "Missing", "missing_information": gaps[row["subquery_id"]],
                     "reasoning": "Verifier found insufficient evidence for this objective."}
                    for row in s["coverage_assessments"] if row["subquery_id"] in gaps]
        return [row for row in s["coverage_assessments"] if row["coverage_status"]
                in {"Partially Covered", "Missing", "Conflicting"}]

    def _correct(self, s, ask):
        bilingual = self._uses_bilingual(s)
        if bilingual and s["target_planning"]["status"] == "global_fallback":
            return {"pending_queries": [], "rewrite_decisions": [{"reason": "global_fallback"}]}
        goals = {q["subquery_id"]: q for q in s["sub_queries"]}
        chunks = {row["chunk_id"]: row for row in s["merged_chunks"]}
        signatures = {query_signature(batch["queries"]) for batch in s["retrieved_chunks"]}
        attempts, ready, decisions = s["corrections"].copy(), {}, []
        targets = sorted(self._correction_targets(s), key=lambda row: attempts.get(row["subquery_id"], 0))
        for row in targets[:self._remaining(s)]:
            qid = row["subquery_id"]
            query = goals[qid]
            evidence = [model_chunk(chunks[cid], cid) for cid in row["supporting_chunk_ids"] if cid in chunks]
            result = ask("rewrite", {**self._context(s, query), "coverage": row, "evidence": evidence,
                                      "previous_queries": [batch["queries"] for batch in s["retrieved_chunks"]
                                                           if batch["subquery_id"] == qid]}, Queries)
            attempts[qid] = attempts.get(qid, 0) + 1
            # Try independently proposed English alternatives before another model call.
            variants = result.model_dump() if bilingual else {"legacy": result.english_semantic_query}
            for field, text in variants.items():
                decision = {"subquery_id": qid, "field": field, "text": text}
                decisions.append(decision)
                if bilingual:
                    reason = rewrite_rejection(text, s["original_question"], s["explicit_locations"])
                    if reason:
                        decision["reason"] = reason
                        continue
                    updated = dict(query, dense_query=text, sparse_query=text, rerank_query=text)
                else:
                    updated = {**query, **result.model_dump(), "rerank_query": query["rerank_query"],
                               "dense_query": f"{query['question']}\n{s['original_question']}\n{text}"}
                signature = query_signature(updated)
                if signature in signatures:
                    decision["reason"] = "duplicate"
                    continue
                decision["reason"] = "queued"
                ready[qid] = updated
                signatures.add(signature)
                break
        return {"rewrite_decisions": decisions, "rewrite_count": s["rewrite_count"] + 1, "corrections": attempts,
                "sub_queries": [ready.get(q["subquery_id"], q) for q in s["sub_queries"]],
                "pending_queries": [self._query_entry(s, q) for q in ready.values()]}

    def _cross(self, s, _ask):
        expansions = list(s["cross_reference_chunks"])
        current = {row["chunk_id"]: row for row in s["merged_chunks"]}
        for assessment in s["coverage_assessments"]:
            qid = assessment["subquery_id"]
            if assessment["coverage_status"] == "Unanswerable":
                continue
            if assessment["coverage_status"] == "Covered" and not s["cross_reference"]:
                continue
            grades = [row["chunk_id"] for row in s["graded_chunks"] if row["subquery_id"] == qid
                      and row["relevance"] in {"Relevant", "Partially Relevant"}]
            if not grades and assessment["coverage_status"] in {"Missing", "Partially Covered"}:
                grades = [row["chunk_id"] for row in s["merged_chunks"]
                          if any(src["subquery_id"] == qid for src in row["retrieval_sources"])][:2]
            ids = dict.fromkeys([*assessment["supporting_chunk_ids"], *grades])
            expansions.extend(self.evidence.expand([current[cid] for cid in ids if cid in current], qid, expansions,
                                                   max_chunks=self.config.max_cross_chunks - len(expansions),
                                                   max_depth=self.config.max_cross_depth,
                                                   per_reference=self.config.max_chunks_per_reference))
        selection = {}
        return {"cross_reference_chunks": expansions, "evidence_selection": selection,
                "merged_chunks": self._merge(s, s["retrieved_chunks"], expansions, selection=selection)}

    def _answer_evidence(self, s):
        rows = self._covered_evidence(s)
        atoms = self._project(rows)
        prior = s.get("evidence_selection", {}).get("prior_support", {})
        if not prior or len(s["sub_queries"]) != 1 or not (self._structural and self._structural.enabled):
            return atoms
        # A supplemental definitions passage can expand into dozens of unrelated
        # entries. Never narrow primary evidence or an explicit verifier restore.
        protected = {cid for ids in prior.values() for cid in ids}
        protected.update(s.get("recovery", {}).get("restore_ids", []))
        partial = {g["chunk_id"] for g in s["graded_chunks"] if g["relevance"] == "Partially Relevant"}
        context = [s["original_question"], *(r["text"] for r in rows if r["chunk_id"] in protected)]
        return focus_definitions(rows, atoms, partial - protected, " ".join(context))

    def _project(self, rows):
        if self._structural and self._structural.enabled:
            ids = dict.fromkeys(cid for row in rows for cid in atomic_ids(row))
            return [self.evidence.get_chunk(cid) for cid in ids]
        return rows

    @staticmethod
    def _covered_evidence(s):
        ids = set().union(*(set(row["supporting_chunk_ids"]) for row in s["coverage_assessments"]))
        ids.update(s.get("recovery", {}).get("restore_ids", []))
        return [row for row in s["merged_chunks"] if row["chunk_id"] in ids]

    def _generation_sources(self, s):
        aliases = chunk_aliases(self._answer_evidence(s))
        excerpts = {alias: source_excerpts(row["text"]) for alias, row in aliases.items()}
        removed = set()
        if len(s["sub_queries"]) == 1 and not s.get("recovery", {}).get("restore_ids"):
            question = s["original_question"]
            excerpts = {alias: focus_excerpts(question, parts) for alias, parts in excerpts.items()}
            selected = (excerpts if s.get("recovery", {}).get("include_context")
                        else project_scope(question, aliases, excerpts))
            if not s.get("recovery", {}).get("include_context"):
                selected = disclosure_branch(question, aliases, selected)
            removed = {(aliases[a]["chunk_id"], text) for a, parts in excerpts.items()
                       for eid, text in parts.items() if eid not in selected.get(a, {})}
            aliases = {a: aliases[a] for a in selected}
            excerpts = selected
        passages = {row["chunk_id"]: atomic_ids(row) for row in self._covered_evidence(s)}
        return aliases, excerpts, passages, removed

    def _generate(self, s, ask, *, observation=None):
        aliases, excerpts, passages, removed = self._generation_sources(s)
        # Search variants and ranking metadata are not additional questions.
        request = {
            "original_question": s["original_question"],
            "objectives": [{key: query[key] for key in ("subquery_id", "question", "purpose", "dependencies")}
                           for query in s["sub_queries"]],
            "evidence": [{"chunk_id": alias, **{key: row[key] for key in COORDINATES},
                          "title": row["title"], "excerpts": excerpts[alias]}
                         for alias, row in aliases.items()],
            "previous_verification": s["verification_result"],
        }
        if len(s["sub_queries"]) == 1:
            # Retrieval descriptions may include definitions needed only to locate a rule.
            request["objectives"][0].pop("purpose")
            request["objectives"][0]["question"] = s["original_question"]
        if removed:
            request["focused_evidence"] = True
        conditions = generation_conditions(s["coverage_assessments"], passages, aliases, excerpts)
        if conditions:
            request["source_conditions"] = conditions
            if any(item["relation"] == "alternative_definition"
                   and item["first"].casefold() in s["original_question"].casefold()
                   and item["second"].casefold() not in s["original_question"].casefold()
                   for item in conditions):
                request["answer_scope"] = (
                    "只回答题中选择的第一种情形。直接用“在题述情形下”代指该情形，"
                    "省略并列的另一情形及其定义、条号，保留所问期限及全部起算条件。"
                )
            elif any(item["relation"] == "override" for item in conditions):
                request["answer_scope"] = (
                    "先用“若…”写出一般规则的完整前提，包括用途限制，不能以题述情形代替限定。"
                    "只写题中所列示例。再用“但若”写明反向例外及其后果，两处均须附引。"
                )
        if len(s["sub_queries"]) == 1:
            if any("general-purpose AI model" in r["text"] for r in aliases.values()):
                request["terminology"] = {"general-purpose AI model": "通用人工智能模型"}
            checks = material_checks(s["original_question"], " ".join(
                part for parts in excerpts.values() for part in parts.values()))
            if checks:
                request["material_conditions"] = [label for label, _ in checks]
        if assumed_classification(s["original_question"]):
            request["answer_scope"] = (
                "题中提供者的风险判断是前提。只回答后续义务，勿重判分类、列举分类条件或例外。"
                "区分上市前必须完成的行动与接到请求才触发的行动，保留义务主体及时间。"
            )
            if premarket_only(s["original_question"]):
                request["answer_scope"] += "仅问上市前行动，省略依请求提交文件的独立义务。"
            if any("where applicable, the authorised representative" in " ".join(t.split())
                   for parts in excerpts.values() for t in parts.values()):
                request["answer_scope"] += "注册时写清适用时的授权代表和原文要求登记的全部对象（themselves and that system）。"
        if re.search(r"deep[ -]?fake|深度伪造", s["original_question"], re.I) and any(
               "constituting a deep fake" in t and "does not hamper" in t
               for parts in excerpts.values() for t in parts.values()):
            request["disclosure_scope"] = (
                "用一条主张只答所问情形。适用受限披露时须写出 evidently 对题述作品类型的限定，"
                "写清生成或操纵内容的存在、披露方式和不得妨碍的限制。"
            )
            if re.search(r"satirical|讽刺", s["original_question"], re.I):
                request["disclosure_scope"] += (
                    "句首明确写出“若该内容属于明显的讽刺作品的一部分”，不能只说“在题述情形下”。"
                )
        due = sorted({date for parts in excerpts.values() for text in parts.values() for date in deadlines(text)})
        if due:
            request["deadline_guidance"] = {"by": ["不迟于" + date for date in due],
                                            "before": "严格早于，不能与包含当日的 by 互换。"}
            if explicit_locations(s["original_question"]) and re.search(
                    r"^by when|截止|最迟", s["original_question"], re.I):
                request["citation_guidance"] = (
                    "所问义务及条号已由题目给定。正文用“题述义务”代称，省略转引条号及其内容，"
                    "仅回答题述主体、适用时间前提及履行截止日。附引规定截止日的摘录。"
                )
        kept = retained_claims(s, aliases, excerpts)
        if kept:
            request["retained_claims"] = [{k: claim[k] for k in ("text", "subquery_ids")} for claim in kept]
            request["repair_scope"] = "仅输出修复或补充的主张。已保留的主张将由程序合并后一起重新核验。"
        targeted = False
        if s.get("recovery"):
            request["repair"] = s["recovery"]["issues"]
            for issue in request["repair"]:
                if "invalid_pointer" in issue:
                    pointer = issue["invalid_pointer"]
                    # A previous raw ID may identify a row, never a valid excerpt by itself.
                    request["valid_pointers"] = {
                        alias: list(excerpts[alias]) for alias, row in aliases.items()
                        if pointer["chunk_id"] in {alias, row["chunk_id"]}
                    } or {alias: list(items) for alias, items in excerpts.items()}
            targeted = (any(row.get("failure_kind") for row in s["verification_result"].get("claims", []))
                        or any(i["kind"] not in {"other", "objectives"} for i in request["repair"]))
            if targeted:
                # The trace retains the full report. Avoid sending obsolete citations and duplicate quotes.
                request["previous_verification"] = {"passed": False}
        if all(row["paragraph"] is None for row in aliases.values()) and any(
            row["article"] and re.match(r"\(\d+\)", row["text"].lstrip()) for row in aliases.values()
        ):
            request["citation_guidance"] = (
                "摘录中的列表序号不是款号。正文直接写出所问内容，省略法规名称、条号、款号和项号。"
                "仅在 citations 中引用对应摘录。定义题只写一条完整定义。"
            )
        suffixes = list(dict.fromkeys(f"第{row['article']}条第{row['paragraph']}款" for row in aliases.values()
                                     if row["article"] and re.fullmatch(r"\d+[a-z]", row["paragraph"] or "")))
        if suffixes:
            request["citation_guidance"] = (
                "正文优先直接作答，省略出处编号，仅在 citations 中附引。若须说明适用范围，"
                "字母属于款号，禁止拆成项。当前带字母的款号为" + "、".join(suffixes) + "。"
                "只讨论题设情形，写清一般规则的适用前提和改变结论的例外，并分别附引。"
            )
        if len(s["sub_queries"]) == 1 and s.get("evidence_selection", {}).get("rule_links"):
            question = s["original_question"]
            visible = [dict(row, chunk_id=alias, text=" ".join(excerpts[alias].values()))
                       for alias, row in aliases.items()]
            links = rule_links(question, explicit_locations(question), visible, visible)
            if comparison := comparison_links(question, links):
                request["scope_check"] = scope_instruction(comparison)
                request["citation_guidance"] = request.get("citation_guidance", "") + (
                    "只回答题设主体。用一条主张说明比较结果，并同时附引一般规定和特别规定。"
                    "如给出具体百分比，须保留计费基数、地域和财年。"
                )
        if observation is not None:
            observation.update(deepcopy({
                "request": request,
                "source_evidence": aliases,
                "projection_inputs": self._covered_evidence(s),
                "evidence_selection": s.get("evidence_selection"),
                "selected_chunk_ids": [row["chunk_id"] for row in s["merged_chunks"]],
            }))
        draft = ask("generate", request, AnswerDraft)
        claims = list(kept)
        for item in draft.claims:
            citations = []
            for cite in item.citations:
                row = aliases.get(cite.chunk_id)
                quote = excerpts.get(cite.chunk_id, {}).get(cite.excerpt_id)
                if row is None or quote is None:
                    return {"claims": [], "citations": [], "generation_attempts": s["generation_attempts"] + 1,
                            "verification_result": {"passed": False, "error": {"type": "UnknownEvidencePointer",
                                                    "chunk_id": cite.chunk_id, "excerpt_id": cite.excerpt_id}}}
                citations.append({"chunk_id": row["chunk_id"], **{key: row[key] for key in COORDINATES}, "quote": quote})
            claim = AnswerClaim(**item.model_dump(exclude={"citations"}), citations=citations)
            ordered = order_deadline(claim.text, [c.quote for c in claim.citations])
            if ordered != claim.text:
                if observation is not None:
                    observation.setdefault("date_edits", []).append({"before": claim.text, "after": ordered})
                claim = claim.model_copy(update={"text": ordered})
            if not any(claim.text == old["text"] and set(claim.subquery_ids) == set(old["subquery_ids"])
                       for old in kept):
                claims.append({**claim.model_dump(), "evidence_chunk_ids": claim.evidence_chunk_ids})
        if len(claims) > 10:
            raise ModelOutputError("generate", ValueError("Merged draft exceeds claim budget"))
        # Allow one reassessment for legacy, unclassified verifier feedback.
        if claims == s["claims"] and (targeted or s["generation_attempts"] > 1):
            return {"claims": claims, "citations": [], "generation_attempts": s["generation_attempts"] + 1,
                    "verification_result": {**s["verification_result"], "repeated_draft": True}}
        return {"claims": claims, "generation_attempts": s["generation_attempts"] + 1, "citations": [],
                "verification_result": {}}

    def _verify(self, s, ask):
        check = s["claims"] and not s["verification_result"].get("repeated_draft")
        updates = self._check_draft(s, ask) if check else {"verification_result": s["verification_result"]}
        result = updates["verification_result"]
        if result.get("passed"):
            return {**updates, "recovery": {}}
        if result.get("repeated_draft") or s["generation_attempts"] >= self.config.max_generation_attempts:
            reason = "repeated_draft" if result.get("repeated_draft") else "generation_budget"
            return {**updates, "recovery": {"action": "stop", "reason": reason}}
        aliases, _, _, removed = self._generation_sources(s)
        sent = {row["chunk_id"] for row in aliases.values()}
        plan = plan_recovery(s, result, self._project, sent)
        # Try the complete, already-covered passages before spending a search on
        # a gap that might have resulted from narrowing the generator input.
        if removed and plan["action"] == "search":
            plan = {"action": "repair", "issues": plan["issues"], "include_context": True}
        if plan["action"] == "search" and not (
            s["strategy"] in "DE" and self._remaining(s) > 0 and s["retrieval_round"] < self.config.max_rounds
            and s["rewrite_count"] < self.config.max_rewrites
            and s.get("target_planning", {}).get("status") != "global_fallback"
        ):
            plan = {"action": "stop", "reason": "no_search_budget"}
        if plan["action"] == "search":
            plan["previous_selection"] = sorted({cid for row in s["merged_chunks"] for cid in atomic_ids(row)})
        return {**updates, "recovery": retain_supported(s, result, plan)}

    def _prune(self, s, _ask):
        # All objectives had direct answers. Remove only standalone excess,
        # then run the complete verifier again against the unchanged evidence.
        return {"claims": [s["claims"][i - 1] for i in s["recovery"]["keep"]],
                "verification_result": {}, "citations": []}

    def _check_draft(self, s, ask):
        claims = [AnswerClaim.model_validate({key: value for key, value in row.items() if key != "evidence_chunk_ids"})
                  for row in s["claims"]]
        aliases, excerpts, passages, removed = self._generation_sources(s)
        eligible = {row["chunk_id"] for row in aliases.values()}
        by_goal = {}
        for assessment in s["coverage_assessments"]:
            ids = {atom for cid in assessment["supporting_chunk_ids"] for atom in passages.get(cid, ())}
            by_goal[assessment["subquery_id"]] = [
                (row, text) for alias, row in aliases.items() if row["chunk_id"] in ids
                for text in excerpts[alias].values()]
        # Search phrases may omit the interrogative, actor or scope.
        objectives = {q["subquery_id"]: s["original_question"] if len(s["sub_queries"]) == 1 else q["question"]
                      for q in s["sub_queries"]}
        result, citations = verify_claims(claims, eligible, objectives, self.evidence, ask, by_goal,
                                          original_question=s["original_question"], excluded=removed)
        return {"verification_result": result, "citations": citations}

    def _finalize(self, s, _ask):
        if s["status"] == "error":
            return {}
        if s["retrieval_only"]:
            return {"status": "retrieval_complete"}
        if s["verification_result"].get("passed"):
            sections = {}
            for claim in s["claims"]:
                lines = sections.setdefault(claim["section"], [])
                lines.append(f"- **{claim['kind']}** {claim['text']}")
                for citation in claim["citations"]:
                    where = " ".join(f"{label} {citation[k]}" for k, label in
                                     (("article", "Article"), ("paragraph", "para."), ("annex", "Annex"),
                                      ("recital", "Recital")) if citation[k])
                    lines.extend(f"> {line}" for line in citation["quote"].splitlines())
                    lines.append(f"  — {where} · {citation['celex']} · {citation['document_version']}")
            return {"status": "answered",
                    "answer": "\n\n".join(f"### {header}\n\n" + "\n".join(lines) for header, lines in sections.items())}
        if s["generation_attempts"]:
            recovery = s.get("recovery", {})
            if recovery.get("action") == "search":
                last = s["execution_trace"][-1]["node"]
                reason = {"correct": "no_new_query", "retrieve": "no_new_selection",
                          "coverage": "no_new_support"}[last]
                recovery = {"action": "stop", "reason": reason}
            if recovery.get("reason") in {"outside_corpus", "no_search_budget", "no_new_query",
                                          "no_new_selection", "no_new_support"} or any(
                row.get("failure_kind") in {"outside_corpus", "missing_evidence"}
                for row in s["verification_result"].get("claims", [])
            ):
                return {"status": "verification_failed", "answer": "现有法规证据不足以核实必要事实，已停止生成，无法提供完整结论。",
                        "claims": [], "citations": [], "recovery": recovery}
            return {"status": "verification_failed", "answer": "引文或证据支持核验未通过，无法提供经核验的法规结论。",
                    "claims": [], "citations": []}
        if not s["needs_regulation"]:
            return {"status": "out_of_scope", "answer": "请提出需要查阅欧盟《人工智能法案》的法规研究问题。"}
        if s["task_type"] == "Unclear":
            return {"status": "unclear", "answer": "需要补充适用场景、主体或具体研究目标，才能开展法规检索。"}
        coverage = {row["subquery_id"]: row for row in s["coverage_assessments"]}
        goals = [{**q, "status": "blocked"} if q["status"] == "pending" else q for q in s["sub_queries"]]
        gaps = []
        for q in goals:
            if q["status"] != "covered":
                question = s["original_question"] if len(goals) == 1 else q["question"]
                gap = coverage.get(q["subquery_id"], {}).get("missing_information") or "缺少可核验的必要证据。"
                gaps.append(f"- {question} · {gap}")
        return {"status": "insufficient_evidence", "sub_queries": goals,
                "answer": "\n".join(["当前法规资料或检索预算不足以支持完整结论。", *gaps])}

    def _after_retrieve(self, s):
        if s["strategy"] in "AB":
            return "finalize"
        if s.get("recovery", {}).get("action") == "search":
            previous = set(s["recovery"]["previous_selection"])
            if not any(cid not in previous for row in s["merged_chunks"] for cid in atomic_ids(row)):
                return "finalize"
        return "grade"

    def _route(self, s, *, after_cross=False):
        if s.get("recovery", {}).get("action") == "search":
            previous = set(s["recovery"]["previous_atoms"])
            fresh = {row["chunk_id"] for row in s["merged_chunks"] if not previous.issuperset(atomic_ids(row))}
            improved = {row["subquery_id"] for row in s["coverage_assessments"]
                        if fresh.intersection(row["supporting_chunk_ids"])}
            complete = all(q["status"] == "covered" for q in s["sub_queries"])
            return "generate" if complete and improved.issuperset(s["recovery"]["gaps"]) else "finalize"
        room = s["retrieval_round"] < self.config.max_rounds and self._remaining(s) > 0
        if room and self._ready(s):
            return "expand"
        complete = all(q["status"] == "covered" for q in s["sub_queries"])
        can_cross = (s["strategy"] == "E" and self.config.max_cross_depth > 0
                     and len(s["cross_reference_chunks"]) < self.config.max_cross_chunks)
        if (can_cross and not after_cross and (s["cross_reference"] and complete
                                              or self._correction_targets(s))):
            return "cross"
        if (room and s["strategy"] in "DE" and s["rewrite_count"] < self.config.max_rewrites
                and self._correction_targets(s)):
            return "correct"
        return "generate" if complete and not s["retrieval_only"] else "finalize"

    def _build_graph(self):
        graph = StateGraph(AgentState)
        methods = ("understand", "decompose", "expand", "retrieve", "grade", "coverage",
                   "correct", "cross", "generate", "verify", "prune", "finalize")
        for name in methods:
            graph.add_node(name, partial(self._timed, name, getattr(self, f"_{name}")))
        graph.add_edge(START, "understand")
        graph.add_edge("finalize", END)

        def route(source, routing, destinations):
            graph.add_conditional_edges(source,
                                        lambda state: "finalize" if state["status"] == "error" else routing(state),
                                        {name: name for name in {*destinations, "finalize"}})

        route("understand", lambda s: "decompose" if s["needs_regulation"] else "finalize", ["decompose"])
        route("decompose", lambda s: "expand" if s["task_type"] != "Unclear" else "finalize", ["expand"])
        route("expand", lambda s: "retrieve" if s["pending_queries"] else "finalize", ["retrieve"])
        route("retrieve", self._after_retrieve, ["grade"])
        route("grade", lambda _: "coverage", ["coverage"])
        route("coverage", self._route, ["expand", "cross", "correct", "generate"])
        route("cross", lambda s: "grade" if s["execution_trace"][-1]["cross_reference_chunks"]
              else self._route(s, after_cross=True), ["grade", "expand", "correct", "generate"])
        route("correct", lambda s: "retrieve" if s["pending_queries"] else "finalize", ["retrieve"])
        route("generate", lambda _: "verify", ["verify"])
        route("prune", lambda _: "verify", ["verify"])
        route("verify", lambda s: {"prune": "prune", "repair": "generate", "restore": "generate", "search": "correct"}
              .get(s.get("recovery", {}).get("action"), "finalize"), ["generate", "correct", "prune"])
        return graph.compile()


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


def open_agent(*, provider=None, config=None):
    """Context-manager factory managing Stage 03 Retriever and model connections."""
    from contextlib import contextmanager

    @contextmanager
    def open_resources():
        with Retriever() as retriever:
            model = ChatModel.from_settings(provider)
            try:
                yield ReguLensAgent(retriever, model, config=config)
            finally:
                model.close()

    return open_resources()

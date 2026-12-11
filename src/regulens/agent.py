"""LangGraph workflow and stable Stage 05 API."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from time import perf_counter

import httpx
from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from .agent_model import ChatModel
from .agent_retrieval import SnapshotEvidence, explicit_locations, matches_location, query_signature, round_robin, rule_plan
from .agent_schema import (
    AgentState, AnswerClaim, AnswerDraft, EvidenceCoverage, GradeReport, Plan, Queries, SubQuery, Understanding,
)
from .agent_verifier import COORDINATES, verify_claims
from .dual_retrieval import atomic_ids, select_covered_evidence, select_evidence
from .retrieval import Retriever
from .retrieval_targets import (
    CJK, TARGET_RETRY, TargetPlan, complete_grounded_targets, refine_target_query, target_request, validate_plan,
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

        def complete(stage, data, schema, correction):
            call = {"stage": stage, "schema": schema.__name__}
            calls.append(call)
            call_started = perf_counter()
            try:
                if self.model is None:
                    raise ValueError("This strategy requires a structured model")
                system = self.prompts["system"] + "\n" + self.prompts[stage]
                if correction and stage == "bilingual_targets":
                    system += TARGET_RETRY
                elif correction:
                    system += ("\nThe previous response failed JSON/schema validation. Start a new concise JSON object, "
                               "use only schema keys, close all lists and objects. Schema issues: " + repr(correction))
                reply = self.model.complete(stage, system, data, schema)
                call.update(input_tokens=reply.input_tokens, output_tokens=reply.output_tokens)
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
            updates = method(state, ask)
        except ModelOutputError as exc:
            error = {"stage": exc.stage, "type": type(exc.__cause__).__name__}
            if name in {"generate", "verify"}:
                updates = {"generation_attempts": state["generation_attempts"] + (name == "generate"),
                           "claims": [], "citations": [], "verification_result": {"passed": False, "error": error}}
            else:
                updates = {"status": "error", "answer": "模型调用或结构化输出失败，当前没有可核验的完整结论。",
                           "error": error}
        trace = {"node": name, "duration_ms": (perf_counter() - started) * 1000, "llm_calls": calls,
                 "retrieval_round": updates.get("retrieval_round", state["retrieval_round"]),
                 "rewrite_count": updates.get("rewrite_count", state["rewrite_count"])}
        keys = ("status", "input_language", "intent", "needs_regulation", "cross_reference", "task_type",
                "explicit_locations", "sub_queries", "target_planning", "pending_queries", "graded_chunks",
                "evidence_selection",
                "coverage_assessments", "claims", "citations", "verification_result", "error")
        trace.update({key: updates[key] for key in keys if key in updates})
        for key in ("retrieved_chunks", "cross_reference_chunks"):
            if key in updates:
                trace[key] = updates[key][len(state[key]):]
        if "merged_chunks" in updates:
            trace["merged_chunk_ids"] = [row["chunk_id"] for row in updates["merged_chunks"]]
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
            selector = select_covered_evidence if self._uses_recovery(s) else select_evidence
            kept, _ = selector(ranked, tokenizer, self.config.top_k, metrics=selection)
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
        assessments, plans = [], []
        for query in s["sub_queries"]:
            qid = query["subquery_id"]
            if qid not in s["work"]:
                plans.append(query)
                continue
            labels = {row["chunk_id"]: row["relevance"] for row in s["graded_chunks"] if row["subquery_id"] == qid}
            aliases = chunk_aliases(chunks[cid] for cid in labels
                                    if labels[cid] in {"Relevant", "Partially Relevant"})
            evidence = [{**model_chunk(row, alias), "relevance": labels[row["chunk_id"]]} for alias, row in aliases.items()]
            if evidence:
                result = ask("coverage", {**self._context(s, query), "evidence": evidence}, EvidenceCoverage)
                ids = list(dict.fromkeys(aliases[alias]["chunk_id"] for alias in result.supporting_chunk_ids if alias in aliases))
                if result.subquery_id != qid or (result.coverage_status == "Covered" and
                        (not ids or any(alias not in aliases for alias in result.supporting_chunk_ids))):
                    result = EvidenceCoverage(subquery_id=qid, supporting_chunk_ids=[], coverage_status="Missing",
                                              missing_information=query["expected_evidence"], reasoning="模型未提供有效证据定位。")
                else:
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
            assessments.append(result.model_dump())
            plans.append({**query, "status": "covered" if result.coverage_status == "Covered" else "incomplete"})
        return {"coverage_assessments": assessments, "sub_queries": plans}

    def _correction_targets(self, s):
        return [row for row in s["coverage_assessments"] if row["coverage_status"]
                in {"Partially Covered", "Missing", "Conflicting"}]

    def _correct(self, s, ask):
        bilingual = self._uses_bilingual(s)
        if bilingual and s["target_planning"]["status"] == "global_fallback":
            return {"rewrite_count": self.config.max_rewrites, "pending_queries": []}
        goals = {q["subquery_id"]: q for q in s["sub_queries"]}
        chunks = {row["chunk_id"]: row for row in s["merged_chunks"]}
        signatures = {query_signature(batch["queries"]) for batch in s["retrieved_chunks"]}
        attempts, ready = s["corrections"].copy(), {}
        targets = sorted(self._correction_targets(s), key=lambda row: attempts.get(row["subquery_id"], 0))
        for row in targets[:self._remaining(s)]:
            qid = row["subquery_id"]
            query = goals[qid]
            evidence = [model_chunk(chunks[cid], cid) for cid in row["supporting_chunk_ids"] if cid in chunks]
            result = ask("rewrite", {**self._context(s, query), "coverage": row, "evidence": evidence,
                                      "previous_queries": [batch["queries"] for batch in s["retrieved_chunks"]
                                                           if batch["subquery_id"] == qid]}, Queries)
            if bilingual:
                new_text = result.english_semantic_query
                if CJK.search(new_text) or any(loc not in s["explicit_locations"]
                                               for loc in explicit_locations(new_text)):
                    continue
                updated = {**query, "dense_query": new_text, "sparse_query": new_text}
            else:
                updated = {**query, **result.model_dump(), "rerank_query": query["rerank_query"],
                           "dense_query": f"{query['question']}\n{s['original_question']}\n{result.english_semantic_query}"}
            entry = self._query_entry(s, updated)
            attempts[qid] = attempts.get(qid, 0) + 1
            if query_signature(entry) not in signatures:
                ready[qid] = updated
                signatures.add(query_signature(entry))
        return {"rewrite_count": s["rewrite_count"] + 1, "corrections": attempts,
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
        ids = set().union(*(set(row["supporting_chunk_ids"]) for row in s["coverage_assessments"]))
        rows = [row for row in s["merged_chunks"] if row["chunk_id"] in ids]
        if self._structural and self._structural.enabled:
            ids = dict.fromkeys(cid for row in rows for cid in atomic_ids(row))
            return [self.evidence.get_chunk(cid) for cid in ids]
        return rows

    def _generate(self, s, ask):
        aliases = chunk_aliases(self._answer_evidence(s))
        excerpts = {alias: source_excerpts(row["text"]) for alias, row in aliases.items()}
        draft = ask("generate", {"original_question": s["original_question"], "objectives": s["sub_queries"],
                                 "evidence": [{"chunk_id": alias, **{key: row[key] for key in COORDINATES},
                                               "title": row["title"], "excerpts": excerpts[alias]}
                                              for alias, row in aliases.items()],
                                 "previous_verification": s["verification_result"]}, AnswerDraft)
        claims = []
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
            claims.append({**claim.model_dump(), "evidence_chunk_ids": claim.evidence_chunk_ids})
        return {"claims": claims, "generation_attempts": s["generation_attempts"] + 1, "citations": [],
                "verification_result": {}}

    def _verify(self, s, ask):
        if not s["claims"]:
            return {}
        claims = [AnswerClaim.model_validate({key: value for key, value in row.items() if key != "evidence_chunk_ids"})
                  for row in s["claims"]]
        eligible = {row["chunk_id"] for row in self._answer_evidence(s)}
        result, citations = verify_claims(claims, eligible,
                                          {q["subquery_id"]: q["question"] for q in s["sub_queries"]},
                                          self.evidence, ask)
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
            return {"status": "verification_failed", "answer": "引文或证据支持核验未通过，无法提供经核验的法规结论。",
                    "claims": [], "citations": []}
        if not s["needs_regulation"]:
            return {"status": "out_of_scope", "answer": "请提出需要查阅欧盟《人工智能法案》的法规研究问题。"}
        if s["task_type"] == "Unclear":
            return {"status": "unclear", "answer": "需要补充适用场景、主体或具体研究目标，才能开展法规检索。"}
        coverage = {row["subquery_id"]: row for row in s["coverage_assessments"]}
        goals = [{**q, "status": "blocked"} if q["status"] == "pending" else q for q in s["sub_queries"]]
        gaps = [f"- {q['question']} · {coverage.get(q['subquery_id'], {}).get('missing_information') or '缺少可核验的必要证据。'}"
                for q in goals if q["status"] != "covered"]
        return {"status": "insufficient_evidence", "sub_queries": goals,
                "answer": "\n".join(["当前法规资料或检索预算不足以支持完整结论。", *gaps])}

    def _route(self, s, *, after_cross=False):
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
                   "correct", "cross", "generate", "verify", "finalize")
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
        route("retrieve", lambda s: "finalize" if s["strategy"] in "AB" else "grade", ["grade"])
        route("grade", lambda _: "coverage", ["coverage"])
        route("coverage", self._route, ["expand", "cross", "correct", "generate"])
        route("cross", lambda s: "grade" if s["execution_trace"][-1]["cross_reference_chunks"]
              else self._route(s, after_cross=True), ["grade", "expand", "correct", "generate"])
        route("correct", lambda s: "retrieve" if s["pending_queries"] else self._route(s, after_cross=True),
              ["retrieve", "expand", "correct", "generate"])
        route("generate", lambda _: "verify", ["verify"])
        route("verify", lambda s: "finalize" if s["verification_result"].get("passed")
              or s["generation_attempts"] >= self.config.max_generation_attempts else "generate", ["generate"])
        return graph.compile()


class ModelOutputError(RuntimeError):
    def __init__(self, stage, exc):
        super().__init__(f"Invalid {stage} model response ({type(exc).__name__})")
        self.stage = stage


def chunk_aliases(rows):
    return {f"c{i}": row for i, row in enumerate(rows, 1)}


def model_chunk(row, alias):
    return {"chunk_id": alias, **{key: row[key] for key in COORDINATES},
            "title": row["title"], "text": row["text"]}


def source_excerpts(text):
    # Ignore isolated list numbers or headings when a substantive excerpt is available.
    parts = [part.strip() for part in text.split("\n\n") if len(part.split()) >= 4]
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

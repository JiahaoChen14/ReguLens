"""Optional Ragas collections API with independent judge configuration."""

import asyncio
from importlib.metadata import version
from inspect import getfile
from math import isfinite
import os
from pathlib import Path

import httpx

from regulens.retrieval_data import hash_file


class RagasJudge:
    @classmethod
    def from_env(cls):
        provider = os.getenv("REGULENS_JUDGE_PROVIDER")
        if not provider:
            return None
        if provider not in {"ollama", "openai_compatible"}:
            raise ValueError("Judge provider must implement the OpenAI-compatible API")
        endpoint = os.getenv("REGULENS_JUDGE_BASE_URL")
        model = os.getenv("REGULENS_JUDGE_MODEL")
        embedding = os.getenv("REGULENS_JUDGE_EMBEDDING_MODEL")
        if not (endpoint and model and embedding):
            raise ValueError("Configure the judge URL, chat model and embedding model independently")
        key = os.getenv("REGULENS_JUDGE_API_KEY") or (provider if provider == "ollama" else None)
        if not key:
            raise ValueError("Configure REGULENS_JUDGE_API_KEY for an authenticated compatible endpoint")
        max_tokens = int(os.getenv("REGULENS_JUDGE_MAX_TOKENS", "4096"))
        if max_tokens < 1:
            raise ValueError("REGULENS_JUDGE_MAX_TOKENS must be positive")
        reasoning = os.getenv("REGULENS_JUDGE_REASONING_EFFORT", "none" if provider == "ollama" else "auto")
        os.environ.setdefault("RAGAS_DO_NOT_TRACK", "true")
        return cls(provider, endpoint, model, embedding, key, max_tokens=max_tokens, reasoning=reasoning)

    def __init__(self, provider, endpoint, model, embedding, key, *, max_tokens, reasoning):
        from openai import AsyncOpenAI
        from ragas.embeddings.base import embedding_factory
        from ragas.llms import llm_factory
        from ragas.metrics.collections import AnswerRelevancy, ContextPrecisionWithReference, ContextRecall, Faithfulness

        self.provider, self.model, self.embedding = provider, model, embedding
        self.max_tokens, self.reasoning = max_tokens, reasoning
        self.ragas_version = version("ragas")
        self.chat_calls = self.embedding_calls = 0
        self.reported_chat_calls = self.reported_embedding_calls = 0
        self.input_tokens = self.output_tokens = self.embedding_tokens = 0
        self.http = httpx.AsyncClient(trust_env=False, timeout=120,
                                      event_hooks={"request": [self._request], "response": [self._response]})
        self.client = AsyncOpenAI(base_url=endpoint, api_key=key, http_client=self.http, max_retries=0)
        # Both configured providers expose the same API protocol.
        options = {"max_tokens": max_tokens}
        if reasoning != "auto":
            options["reasoning_effort"] = reasoning
        llm = llm_factory(model, client=self.client, **options)
        embeddings = embedding_factory("openai", model=embedding, client=self.client)
        self.metrics = {
            "faithfulness": Faithfulness(llm=llm),
            "answer_relevancy": AnswerRelevancy(llm=llm, embeddings=embeddings),
            "context_precision": ContextPrecisionWithReference(llm=llm),
            "context_recall": ContextRecall(llm=llm),
        }
        self.runner = asyncio.Runner()

    async def _request(self, request):
        if request.url.path.endswith("/embeddings"):
            self.embedding_calls += 1
        else:
            self.chat_calls += 1

    async def _response(self, response):
        await response.aread()
        if not response.is_success:
            return
        try:
            usage = response.json().get("usage") or {}
        except (AttributeError, ValueError):
            return
        prompt = usage.get("prompt_tokens")
        completion = usage.get("completion_tokens")
        if response.request.url.path.endswith("/embeddings"):
            if isinstance(prompt, int):
                self.embedding_tokens += prompt
                self.reported_embedding_calls += 1
        elif isinstance(prompt, int) and isinstance(completion, int):
            self.reported_chat_calls += 1
            self.input_tokens += prompt
            self.output_tokens += completion

    def description(self, agent_model):
        return {"provider": self.provider, "model": self.model, "embedding_model": self.embedding,
                "ragas_version": self.ragas_version, "api": "collections", "metric_type": "LLM-as-a-Judge",
                "max_tokens": self.max_tokens, "reasoning_effort": self.reasoning,
                "metric_source_sha256": {name: hash_file(Path(getfile(type(metric))))
                                         for name, metric in self.metrics.items()},
                "evaluation": "Self-evaluation" if agent_model and agent_model["model"] == self.model
                else "different model identifier", "sample_calibration": "see paired human metrics if available"}

    def usage(self):
        return {"llm_calls": self.chat_calls, "embedding_calls": self.embedding_calls,
                "reported_llm_calls": self.reported_chat_calls, "reported_embedding_calls": self.reported_embedding_calls,
                "input_tokens": self.input_tokens if self.reported_chat_calls else None,
                "output_tokens": self.output_tokens if self.reported_chat_calls else None,
                "embedding_tokens": self.embedding_tokens if self.reported_embedding_calls else None}

    def close(self):
        try:
            self.runner.run(self.client.close())
        finally:
            self.runner.close()

    def score(self, case, state, generation_context):
        return self.runner.run(self._score(case, state, generation_context))

    async def _score(self, case, state, generation_context):
        from time import perf_counter

        started = perf_counter()
        question = {"user_input": case.question}
        retrieved = [row["text"] for row in state["merged_chunks"]]
        supplied = ["\n".join(row["excerpts"]) for row in generation_context if row["excerpts"]]
        response = {"response": state["answer"]}
        inputs = {
            "faithfulness": {**question, **response, "retrieved_contexts": supplied}
            if state["status"] == "answered" and supplied else None,
            "answer_relevancy": {**question, **response} if state["status"] == "answered" else None,
            "context_precision": {**question, "retrieved_contexts": retrieved, "reference": case.reference_answer}
            if retrieved else None,
            "context_recall": {**question, "retrieved_contexts": retrieved, "reference": case.reference_answer}
            if retrieved else None,
        }
        output = {}
        for name, inputs_for_metric in inputs.items():
            if inputs_for_metric is None:
                output[name] = {"skip": "missing applicable response or context"}
                continue
            try:
                result = await self.metrics[name].ascore(**inputs_for_metric)
                value = float(result.value)
                output[name] = {"value": value} if isfinite(value) else {"skip": "non-finite score"}
            except Exception as exc:
                # Some provider errors include headers or response bodies.
                output[name] = {"error_type": type(exc).__name__}
        if any("value" in metric for metric in output.values()):
            availability = "scored"
        elif any("error_type" in metric for metric in output.values()):
            availability = "judge failed"
        else:
            availability = "no applicable answer or context"
        return {"metrics": output, "availability": availability, "duration_ms": (perf_counter() - started) * 1000}

"""Minimal JSON-schema chat adapter for the project's configured LLM providers."""
from dataclasses import dataclass
import json
import os
from typing import Protocol

import httpx
from pydantic import BaseModel

from .config import load_settings


@dataclass
class ModelReply:
    content: str
    input_tokens: int | None = None
    output_tokens: int | None = None


class StructuredModel(Protocol):
    def complete(self, stage: str, system: str, data: dict, schema: type[BaseModel]) -> ModelReply: ...


class ChatModel:
    def __init__(self, provider, base_url, model, api_key=None, *, context=12288, timeout=180):
        if provider not in {"ollama", "openai_compatible"} or not base_url or not model:
            raise ValueError("Configure the provider, base URL and model before running Stage 04")
        self.provider = provider
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.context = context
        self.client = httpx.Client(timeout=timeout, trust_env=False,
                                   headers={"Authorization": f"Bearer {api_key}"} if api_key else {})

    @classmethod
    def from_settings(cls, provider=None):
        settings = load_settings()["llm"]
        selected = provider or os.getenv("REGULENS_LLM_PROVIDER") or settings["provider"]
        profile = settings["providers"][selected]
        return cls(selected,
                   os.getenv(profile["base_url_env"], "http://127.0.0.1:11434" if selected == "ollama" else ""),
                   os.getenv(profile["model_env"], ""),
                   os.getenv(profile["api_key_env"]) if "api_key_env" in profile else None)

    def complete(self, stage, system, data, schema):
        messages = [{"role": "system", "content": system},
                    {"role": "user", "content": json.dumps(data, ensure_ascii=False)}]
        body = {"model": self.model, "messages": messages, "stream": False}
        if self.provider == "ollama":
            suffix = "/chat" if self.base_url.endswith("/api") else "/api/chat"
            body.update(format=schema.model_json_schema(), think=False, keep_alive="5m",
                        options={"temperature": 0, "seed": 42, "num_ctx": self.context, "num_predict": 2048})
        else:
            suffix = "/chat/completions"
            # Compatible providers vary in native json_schema support. Validate locally in both modes.
            messages[0]["content"] += "\nReturn one JSON object matching this JSON Schema:\n"
            messages[0]["content"] += json.dumps(schema.model_json_schema(), ensure_ascii=False)
            body.update(temperature=0, response_format={"type": "json_object"})
        response = self.client.post(self.base_url + suffix, json=body)
        response.raise_for_status()
        result = response.json()
        if self.provider == "ollama":
            return ModelReply(result["message"]["content"], result.get("prompt_eval_count"), result.get("eval_count"))
        usage = result.get("usage") or {}
        return ModelReply(result["choices"][0]["message"]["content"], usage.get("prompt_tokens"),
                          usage.get("completion_tokens"))

    def close(self):
        self.client.close()

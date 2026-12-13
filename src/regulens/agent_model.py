"""Minimal JSON-schema chat adapter for the project's configured LLM providers."""
from dataclasses import dataclass
import json
import os
from urllib.parse import urlsplit
from typing import Protocol

import httpx
from pydantic import BaseModel, TypeAdapter

from .agent_schema import ScopeRole
from .config import load_settings

OLLAMA = "http://127.0.0.1:11434"
MODEL = "qwen3.5:9b-q4_K_M"
DEEPSEEK_URL = "https://api.deepseek.com"
DEEPSEEK_OPTIONS = {"temperature": 0, "max_tokens": 2048, "thinking": {"type": "disabled"},
                    "response_format": {"type": "json_object"}}


@dataclass
class ModelReply:
    content: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    cached_input_tokens: int | None = None


class StructuredModel(Protocol):
    def complete(self, stage: str, system: str, data: dict, schema: type[BaseModel]) -> ModelReply: ...


def response_schema(stage, data, schema):
    """Require a scope verdict on the wire whenever the verifier will check it."""
    spec = schema.model_json_schema()
    if stage == "verify" and "scope_question" in data:
        # Keep parsing old replies permissive so an omitted verdict remains
        # a failed check with a repair path, never an implicit positive vote.
        spec["properties"]["scope_role"] = TypeAdapter(ScopeRole).json_schema()
        spec["required"].append("scope_role")
    return spec


def connection(provider=None, model=None, endpoint=None):
    settings = load_settings()["llm"]
    selected = provider or os.getenv("REGULENS_LLM_PROVIDER") or settings["provider"]
    if selected not in settings["providers"]:
        raise ValueError("Unknown model provider")
    profile = settings["providers"][selected]
    default_url = {"ollama": OLLAMA, "deepseek": DEEPSEEK_URL}.get(selected, "")
    url = endpoint or os.getenv(profile["base_url_env"]) or default_url
    name = model or os.getenv(profile["model_env"]) or (MODEL if selected == "ollama" else "")
    key = os.getenv(profile["api_key_env"]) if "api_key_env" in profile else None
    if not name or not url:
        raise ValueError("Set the model and base URL for the selected provider")
    return selected, url.rstrip("/"), name, key


class ChatModel:
    def __init__(self, provider, base_url, model, api_key=None, *, context=12288, timeout=180):
        url = urlsplit(base_url or "")
        if url.scheme not in {"http", "https"} or not url.hostname or url.username is not None or url.query or url.fragment:
            raise ValueError("Use an HTTP(S) endpoint without credentials, query or fragment")
        if provider == "deepseek" and (base_url != DEEPSEEK_URL or not api_key):
            raise ValueError("DeepSeek requires the official endpoint and DEEPSEEK_API_KEY")
        if provider not in {"ollama", "openai_compatible", "deepseek"} or not base_url or not model:
            raise ValueError("Configure the provider, base URL and model before inference")
        self.provider = provider
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.context = context
        self.client = httpx.Client(timeout=timeout, trust_env=False,
                                   headers={"Authorization": f"Bearer {api_key}"} if api_key else {})

    @classmethod
    def from_settings(cls, provider=None):
        return cls(*connection(provider))

    def complete(self, stage, system, data, schema):
        compact = stage in {"coverage", "verify"} and not data.get("cross_references")
        separators = (",", ":") if compact else None
        messages = [{"role": "system", "content": system},
                    {"role": "user", "content": json.dumps(data, ensure_ascii=False, separators=separators)}]
        spec = response_schema(stage, data, schema)
        body = {"model": self.model, "messages": messages, "stream": False}
        if self.provider == "ollama":
            suffix = "/chat" if self.base_url.endswith("/api") else "/api/chat"
            body.update(format=spec, think=False, keep_alive="5m",
                        options={"temperature": 0, "seed": 42, "num_ctx": self.context, "num_predict": 2048})
        else:
            suffix = "/chat/completions"
            # Compatible providers vary in native json_schema support. Validate locally in both modes.
            messages[0]["content"] += "\nReturn one JSON object matching this JSON Schema:\n"
            messages[0]["content"] += json.dumps(spec, ensure_ascii=False)
            body.update(temperature=0, response_format={"type": "json_object"})
            if self.provider == "deepseek":
                body.update(DEEPSEEK_OPTIONS)
        response = self.client.post(self.base_url + suffix, json=body)
        response.raise_for_status()
        result = response.json()
        if self.provider == "ollama":
            return ModelReply(result["message"]["content"], result.get("prompt_eval_count"), result.get("eval_count"))
        usage = result.get("usage") or {}
        details = usage.get("prompt_tokens_details") or {}
        cached = details.get("cached_tokens") if isinstance(details, dict) else None
        return ModelReply(result["choices"][0]["message"]["content"], usage.get("prompt_tokens"),
                          usage.get("completion_tokens"), cached)

    def close(self):
        self.client.close()

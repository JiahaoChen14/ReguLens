"""Explicit chat-completions reviewer. Offline replay reads only the saved identity."""
import json
import os
from pathlib import Path

import httpx

from regulens.config import env_values
from regulens.retrieval_data import write_json
from .settings import endpoint_identity, object_digest


def configure(base, invoke):
    path = base / "reviewer.json"
    if not invoke:
        identity = json.loads(path.read_bytes())
        return label(identity), None
    defaults = env_values(Path(__file__).resolve().parents[1] / ".env")

    def setting(key):
        name = "REGULENS_JUDGE_" + key
        return os.getenv(name, defaults.get(name, "")).strip()

    url = setting("BASE_URL").rstrip("/")
    model = setting("MODEL")
    token = setting("API_KEY")
    endpoint = httpx.URL(url)
    if not model or not endpoint.host or endpoint.scheme not in ("http", "https"):
        raise ValueError("Configure REGULENS_JUDGE_BASE_URL and REGULENS_JUDGE_MODEL")
    if endpoint.userinfo or endpoint.query or endpoint.fragment:
        raise ValueError("Use a base URL without credentials, query or fragment")
    if endpoint.scheme == "http" and endpoint.host not in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("Use HTTPS for remote reviewers")
    identity = dict(model=model, endpoint_sha256=endpoint_identity(url), temperature=0,
                    protocol="chat/completions-json")
    if path.exists() and json.loads(path.read_bytes()) != identity:
        raise ValueError("This run already has a different LLM reviewer")
    if not path.exists():
        write_json(path, identity)

    def review(request):
        messages = [
            dict(role="system", content=request["prompt"] + " Return only a JSON object matching this schema: "
                 + json.dumps(request["schema"])),
            dict(role="user", content=json.dumps(request["data"], ensure_ascii=False)),
        ]
        headers = {"Authorization": "Bearer " + token} if token else {}
        try:
            response = httpx.post(url + "/chat/completions", headers=headers, timeout=180,
                                  json=dict(model=model, messages=messages, temperature=0,
                                            response_format={"type": "json_object"}))
            payload = response.raise_for_status().json()
            content = payload["choices"][0]["message"]["content"]
            usage = payload.get("usage") or {}
            return json.loads(content), dict(input_tokens=usage.get("prompt_tokens") or 0,
                                             output_tokens=usage.get("completion_tokens") or 0)
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
            raise ValueError(f"LLM review failed ({type(exc).__name__})") from None

    return label(identity), review


def label(identity):
    return f"LLM/{identity['model']}@{object_digest(identity)[:16]}"

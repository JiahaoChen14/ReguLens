from __future__ import annotations

import os
import tomllib
from pathlib import Path


def load_env_file(path: Path) -> None:
    """Load KEY=VALUE entries without overriding variables already in the process."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def load_settings(project_root: Path | None = None) -> dict:
    root = project_root or Path(__file__).resolve().parents[2]
    load_env_file(root / ".env")
    with (root / "config" / "settings.toml").open("rb") as stream:
        settings = tomllib.load(stream)

    provider = settings["llm"]["provider"]
    profiles = settings["llm"]["providers"]
    if provider not in profiles:
        raise ValueError(f"Unknown LLM provider: {provider}")

    selected = profiles[provider]
    settings["llm"]["resolved"] = {
        "provider": provider,
        "base_url": os.getenv(selected["base_url_env"], ""),
        "model": os.getenv(selected["model_env"], ""),
        "api_key_configured": bool(os.getenv(selected["api_key_env"], ""))
        if "api_key_env" in selected else None,
    }
    return settings

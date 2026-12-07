"""Configuration loading: environment (.env) + trusted YAML policy."""

from __future__ import annotations

import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_POLICY = ROOT / "config" / "review_policy.yml"


def load_env() -> None:
    """Load .env if python-dotenv is available. Never prints values."""
    try:
        from dotenv import load_dotenv
    except ImportError:  # pragma: no cover
        return
    load_dotenv(ROOT / ".env", override=False)


def load_policy(path: Path | None = None) -> dict:
    with open(path or DEFAULT_POLICY, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def env_flag(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes"}


def repository() -> str:
    return os.environ.get("GITHUB_REPOSITORY", "local/synthetic-demo")

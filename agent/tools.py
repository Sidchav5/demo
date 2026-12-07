"""Safe subprocess helpers: fixed argument arrays, no shell, bounded time."""

from __future__ import annotations

import os
import shutil
import subprocess  # nosec B404 - fixed argument lists only, never shell=True
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from agent.config import ROOT

SENSITIVE_ENV = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GITHUB_TOKEN", "GH_TOKEN")


@dataclass
class Proc:
    returncode: int
    stdout: str
    stderr: str
    duration_ms: int
    timed_out: bool = False


def scrubbed_env() -> dict:
    """Environment for child processes with credentials removed."""
    env = {k: v for k, v in os.environ.items() if k not in SENSITIVE_ENV}
    env["PYTHONIOENCODING"] = "utf-8"  # avoid cp1252 crashes on Windows
    env["PYTHONUTF8"] = "1"
    return env


def run(args: list[str], timeout: int = 120, cwd: Path | None = None) -> Proc:
    start = time.monotonic()
    try:
        cp = subprocess.run(  # noqa: S603  # nosec B603 - args is a fixed list built by this module
            args, cwd=cwd or ROOT, capture_output=True, text=True, timeout=timeout,
            env=scrubbed_env(), encoding="utf-8", errors="replace",
        )
        return Proc(cp.returncode, cp.stdout, cp.stderr, int((time.monotonic() - start) * 1000))
    except subprocess.TimeoutExpired as exc:
        return Proc(-1, exc.stdout or "", f"timed out after {timeout}s",
                    int((time.monotonic() - start) * 1000), timed_out=True)


def python_module_available(module: str) -> bool:
    import importlib.util
    return importlib.util.find_spec(module) is not None


def py_cmd(module: str) -> list[str]:
    return [sys.executable, "-m", module]


def find_binary(name: str) -> str | None:
    env_path = os.environ.get(f"{name.upper()}_PATH")
    if env_path and Path(env_path).exists():
        return env_path
    local = ROOT / "tools" / (name + (".exe" if os.name == "nt" else ""))
    if local.exists():
        return str(local)
    return shutil.which(name)

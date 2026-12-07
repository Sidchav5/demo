"""One command to start the whole local demo system.

    python start_demo.py            # setup (if needed) + health check + launch dashboard
    python start_demo.py --check    # also run the full agent test suite before launching
    python start_demo.py --no-ui    # setup + health check only

What it does (idempotent):
 1. Creates .venv if missing and re-runs itself inside it.
 2. Installs requirements.txt + requirements-ui.txt if anything is missing.
 3. Creates .env from .env.example if missing (never prints secrets).
 4. Installs the pinned Gitleaks binary into tools/ (SHA-256 verified) if not found.
 5. Runs a quick health check of the review engine (real tools on the demo app).
 6. Launches Streamlit bound to 127.0.0.1 (localhost only).
The review engine is an in-process Python library: there is no separate backend server to start.
"""

from __future__ import annotations

import hashlib
import importlib.util
import io
import os
import platform
import shutil
import subprocess  # nosec B404 - fixed argument lists only
import sys
import tarfile
import urllib.request
import venv
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
VPY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
GL_VER = "8.30.1"
GL_SHA = {  # from the official gitleaks_8.30.1_checksums.txt
    ("Windows", "AMD64"): ("windows_x64.zip", "d29144deff3a68aa93ced33dddf84b7fdc26070add4aa0f4513094c8332afc4e"),
    ("Linux", "x86_64"): ("linux_x64.tar.gz", "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb"),
    ("Darwin", "arm64"): ("darwin_arm64.tar.gz", "b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5"),
    ("Darwin", "x86_64"): ("darwin_x64.tar.gz", "dfe101a4db2255fc85120ac7f3d25e4342c3c20cf749f2c20a18081af1952709"),
}


def step(msg: str) -> None:
    print(f"\n==> {msg}", flush=True)


def sh(args: list[str], **kw) -> int:
    return subprocess.call(args, cwd=ROOT, **kw)  # noqa: S603  # nosec B603


def ensure_venv() -> None:
    if Path(sys.prefix).resolve() == VENV.resolve():
        return
    if not VPY.exists():
        step("Creating virtual environment .venv")
        venv.EnvBuilder(with_pip=True).create(VENV)
    step("Re-launching inside .venv")
    sys.exit(sh([str(VPY), str(ROOT / "start_demo.py"), *sys.argv[1:]]))


def ensure_packages() -> None:
    needed = ["google.genai", "pydantic", "yaml", "dotenv", "ruff", "bandit", "pytest", "pytest_cov",
              "pip_audit", "streamlit", "pandas", "requests"]
    missing = [m for m in needed if importlib.util.find_spec(m) is None]
    if missing:
        step(f"Installing dependencies (missing: {', '.join(missing)})")
        rc = sh([sys.executable, "-m", "pip", "install", "-q", "-r", "requirements.txt", "-r", "requirements-ui.txt"])
        if rc:
            sys.exit("Dependency installation failed - see pip output above.")
    else:
        step("Dependencies OK")


def ensure_env() -> None:
    env = ROOT / ".env"
    if not env.exists():
        shutil.copy(ROOT / ".env.example", env)
        step("Created .env from .env.example - add GEMINI_API_KEY there to enable the AI reviewer")
    else:
        has_key = any(line.startswith("GEMINI_API_KEY=") and line.strip() != "GEMINI_API_KEY="
                      for line in env.read_text(encoding="utf-8").splitlines())
        step(f".env present (Gemini key {'configured' if has_key else 'NOT configured'}; value not shown)")


def ensure_gitleaks() -> None:
    exe = ROOT / "tools" / ("gitleaks.exe" if os.name == "nt" else "gitleaks")
    if exe.exists() or shutil.which("gitleaks"):
        step("Gitleaks OK")
        return
    key = (platform.system(), platform.machine())
    if key not in GL_SHA:
        print(f"!! No pinned Gitleaks build for {key}; credential scan will report UNAVAILABLE.")
        return
    suffix, sha = GL_SHA[key]
    url = f"https://github.com/gitleaks/gitleaks/releases/download/v{GL_VER}/gitleaks_{GL_VER}_{suffix}"
    step(f"Downloading Gitleaks {GL_VER} (checksum verified)")
    try:
        data = urllib.request.urlopen(url, timeout=60).read()  # nosec B310 - fixed https URL
    except OSError as exc:
        print(f"!! Download failed ({exc}); credential scan will report UNAVAILABLE.")
        return
    if hashlib.sha256(data).hexdigest() != sha:
        sys.exit("Gitleaks checksum mismatch - refusing to install.")
    exe.parent.mkdir(exist_ok=True)
    name = exe.name
    if suffix.endswith(".zip"):
        exe.write_bytes(zipfile.ZipFile(io.BytesIO(data)).read(name))
    else:
        with tarfile.open(fileobj=io.BytesIO(data)) as tf:
            exe.write_bytes(tf.extractfile(name).read())
        exe.chmod(0o755)


def health_check(full: bool) -> None:
    os.environ["PYTHONIOENCODING"] = "utf-8"
    if full:
        step("Running agent test suite (pytest tests)")
        if sh([sys.executable, "-m", "pytest", "tests", "-q"]):
            sys.exit("Agent tests failed - fix before demonstrating.")
    step("Health check: static analysis on demo_app (real tools)")
    sh([sys.executable, "-m", "agent.cli", "static", "demo_app"])


def launch() -> None:
    step("Launching dashboard on http://127.0.0.1:8501  (Ctrl+C to stop)")
    sys.exit(sh([sys.executable, "-m", "streamlit", "run", "app.py", "--server.address", "127.0.0.1",
                 "--server.port", "8501", "--browser.gatherUsageStats", "false"]))


if __name__ == "__main__":
    ensure_venv()
    ensure_packages()
    ensure_env()
    ensure_gitleaks()
    health_check("--check" in sys.argv)
    if "--no-ui" not in sys.argv:
        launch()

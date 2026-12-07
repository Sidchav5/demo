"""Local demo playground adapter used by the Streamlit dashboard.

It does NOT contain review logic: it only prepares isolated inputs and calls the existing workers,
orchestrator, policy engine and report generator.

Safety rules:
- Editable code is restricted to designated synthetic target files (ALLOWED_TARGETS).
- Code is analysed as data in a temporary directory; the project source tree is never modified.
- Tests (which execute code) run ONLY when the editor content exactly matches a trusted fixture
  (a demo case snippet or the repository's own file). Arbitrary edited code is never executed.
- Gemini is called only when the user explicitly authorises it for that run; the existing secret
  gate + redaction still apply.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

import yaml

from agent.config import ROOT, load_policy
from agent.diff import ChangedFile
from agent.llm_worker import run_llm
from agent.orchestrator import ReviewInput, review
from agent.schemas import ReviewReport, WorkerResult, WorkerStatus
from agent.static_worker import run_static
from agent.test_worker import run_tests

CASES_DIR = ROOT / "demo_cases"
ALLOWED_TARGETS = {"demo_app/wallet.py", "demo_app/reports.py", "demo_app/config.py",
                   "demo_app/tests/test_wallet.py", "requirements.txt"}


def _norm(text: str) -> str:
    return text.replace("\r\n", "\n").strip()


def load_cases() -> list[dict]:
    cases = []
    for d in sorted(p for p in CASES_DIR.iterdir() if p.is_dir()):
        meta = yaml.safe_load((d / "case.yml").read_text(encoding="utf-8"))
        meta["flawed"] = (d / "flawed.txt").read_text(encoding="utf-8")
        meta["corrected"] = (d / "corrected.txt").read_text(encoding="utf-8")
        cases.append(meta)
    return cases


def trusted_fixture(target: str, code: str) -> bool:
    """True if code is byte-identical (modulo line endings) to a known synthetic fixture."""
    want = _norm(code)
    repo_file = ROOT / target
    if repo_file.exists() and target != "requirements.txt" and _norm(repo_file.read_text(encoding="utf-8")) == want:
        return True
    return any(c["target"] == target and want in (_norm(c["flawed"]), _norm(c["corrected"]))
               for c in load_cases())


@contextmanager
def llm_authorised(allow: bool):
    """Temporarily set ALLOW_EXTERNAL_LLM for this run only (explicit per-run consent)."""
    old = os.environ.get("ALLOW_EXTERNAL_LLM")
    os.environ["ALLOW_EXTERNAL_LLM"] = "true" if allow else "false"
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("ALLOW_EXTERNAL_LLM", None)
        else:
            os.environ["ALLOW_EXTERNAL_LLM"] = old


def _check_target(target: str) -> None:
    if target not in ALLOWED_TARGETS:
        raise ValueError(f"{target} is not a designated synthetic demo file")


def run_static_only(target: str, code: str, policy: dict | None = None) -> list[WorkerResult]:
    _check_target(target)
    policy = policy or load_policy()
    with tempfile.TemporaryDirectory(prefix="ui-static-") as td:
        tmp = Path(td)
        f = tmp / target
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(code, encoding="utf-8")
        py = [str(f)] if target.endswith(".py") else []
        manifests = [str(f)] if target in policy.get("dependency_manifests", []) else []
        return run_static(py, [str(tmp)], manifests, policy, root=tmp)


def run_tests_only(target: str, code: str, policy: dict | None = None) -> WorkerResult:
    """Run the demo test-suite in an isolated copy of demo_app with the target substituted.
    Only trusted fixtures are executed."""
    _check_target(target)
    policy = policy or load_policy()
    if not target.startswith("demo_app/"):
        return WorkerResult(worker="pytest", status=WorkerStatus.COMPLETE,
                            message="target is not part of the test suite; baseline suite not affected")
    if not trusted_fixture(target, code):
        return WorkerResult(worker="pytest", status=WorkerStatus.INCOMPLETE,
                            message="tests NOT executed: edited code is not a trusted demo fixture and no "
                                    "sandbox is available. Load the flawed/corrected snippet, or use a PR "
                                    "(GitHub runs tests in a secretless, ephemeral runner).")
    with tempfile.TemporaryDirectory(prefix="ui-tests-") as td:
        tmp = Path(td)
        shutil.copytree(ROOT / "demo_app", tmp / "demo_app",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (tmp / target).write_text(code, encoding="utf-8")
        (tmp / "pyproject.toml").write_text("[tool.pytest.ini_options]\naddopts = \"-p no:cacheprovider\"\n")
        return run_tests(policy, test_path="demo_app/tests", cov_pkg="demo_app", cwd=tmp)


def run_llm_only(target: str, code: str, allow_llm: bool, simulate: str | None = None,
                 policy: dict | None = None) -> WorkerResult:
    _check_target(target)
    policy = policy or load_policy()
    files = {target: code} if target.endswith(".py") else {}
    with llm_authorised(allow_llm):
        return run_llm(files, policy, simulate=simulate)


def run_complete(target: str, code: str, allow_llm: bool, simulate: str | None = None,
                 force_unavailable: str | None = None) -> tuple[ReviewReport, float]:
    """Full pipeline through the existing orchestrator. Tests are a required worker here."""
    _check_target(target)
    start = time.monotonic()
    policy = load_policy()
    policy = {**policy, "ci_required_workers": ["pytest"]}   # make the playground test run mandatory
    tests = run_tests_only(target, code, policy)
    if force_unavailable == "pytest":
        tests = WorkerResult(worker="pytest", status=WorkerStatus.ERROR, simulated=True,
                             message="SIMULATED test execution failure (runner crashed)")
    inp = ReviewInput(repo=os.environ.get("GITHUB_REPOSITORY", "local/synthetic-demo"),
                      files=[ChangedFile(path=target, status="added")], contents={target: code},
                      title="Local dashboard review")
    with llm_authorised(allow_llm):
        if force_unavailable == "gitleaks":
            from agent import static_worker
            orig = static_worker.find_binary
            static_worker.find_binary = lambda name: None      # SIMULATED: scanner missing
            try:
                rep = review(inp, policy, simulate_llm=simulate, extra_workers=[tests])
            finally:
                static_worker.find_binary = orig
            for w in rep.workers:
                if w.worker == "gitleaks":
                    w.simulated = True
                    w.message = "SIMULATED: " + w.message
        else:
            rep = review(inp, policy, simulate_llm=simulate, extra_workers=[tests])
    return rep, time.monotonic() - start

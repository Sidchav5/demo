"""Local CLI (X01).

Examples:
  python -m agent.cli static demo_app
  python -m agent.cli tests
  python -m agent.cli llm demo_app/wallet.py
  python -m agent.cli review demo_app --json reports/review.json --md reports/review.md
  python -m agent.cli gemini-smoke | gemini-models
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from agent.config import ROOT, load_env, load_policy, repository
from agent.llm_worker import list_models, run_llm, smoke_test
from agent.report import to_markdown
from agent.schemas import WorkerResult
from agent.static_worker import run_static
from agent.test_worker import run_tests

EXCLUDE_PARTS = {".venv", "demo_cases", "fixtures", "__pycache__", "tools", ".git"}


def collect_py(paths: list[str]) -> list[str]:
    out = []
    for p in paths:
        path = (ROOT / p) if not Path(p).is_absolute() else Path(p)
        items = [path] if path.is_file() else sorted(path.rglob("*.py"))
        for f in items:
            if f.suffix == ".py" and not EXCLUDE_PARTS.intersection(f.parts):
                try:
                    out.append(f.resolve().relative_to(ROOT).as_posix())
                except ValueError:
                    out.append(f.as_posix())
    return out


def print_worker(w: WorkerResult) -> None:
    sim = " [SIMULATED]" if w.simulated else ""
    print(f"\n== {w.worker}: {w.status.value}{sim} ({len(w.findings)} findings, {w.duration_ms} ms)")
    if w.message:
        print(f"   {w.message}")
    if w.metrics:
        print(f"   metrics: {w.metrics}")
    for f in w.findings:
        loc = f"{f.file}:{f.line}" if f.line else (f.file or "-")
        tag = " (AI candidate)" if f.verification.value == "AI_candidate" else ""
        print(f"   [{f.severity.value}] {f.rule_id} {loc}{tag}\n      {f.description[:200]}")
        if f.recommendation:
            print(f"      fix: {f.recommendation[:200]}")


def llm_inputs(py_files: list[str]) -> dict[str, str]:
    return {p: (ROOT / p).read_text(encoding="utf-8") for p in py_files
}


def main(argv: list[str] | None = None) -> int:
    load_env()
    ap = argparse.ArgumentParser(prog="agent.cli", description="AI code review agent (local)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("static", "llm", "review"):
        sp = sub.add_parser(name)
        sp.add_argument("paths", nargs="*", default=["demo_app"])
        sp.add_argument("--json", help="write JSON output to this file")
        if name in ("llm", "review"):
            sp.add_argument("--simulate-llm", choices=["rate_limit", "outage", "invalid_json",
                                                       "auth_error"], help="inject a fake LLM failure")
        if name == "review":
            sp.add_argument("--md", help="write Markdown report to this file")
            sp.add_argument("--skip-tests", action="store_true",
                            help="do not run tests (CI: tests run in a separate secretless job)")
            sp.add_argument("--base", help="git base ref: review only changes base...head")
            sp.add_argument("--head", default="HEAD")
    tp = sub.add_parser("tests")
    tp.add_argument("--path")
    tp.add_argument("--cov")
    tp.add_argument("--timeout", type=int)
    tp.add_argument("--json")
    sub.add_parser("gemini-smoke")
    sub.add_parser("gemini-models")
    a = ap.parse_args(argv)
    policy = load_policy()

    if a.cmd == "gemini-smoke":
        ok, msg = smoke_test()
        print(("OK: " if ok else "FAILED: ") + msg)
        return 0 if ok else 1
    if a.cmd == "gemini-models":
        try:
            for m in list_models():
                print(m)
            return 0
        except KeyError:
            print("FAILED: GEMINI_API_KEY not set")
            return 1

    if a.cmd == "review":
        from agent.orchestrator import local_input, review
        inp = local_input(repository(), a.base, a.head, a.paths)
        report = review(inp, policy, run_test_worker=not a.skip_tests, simulate_llm=a.simulate_llm)
        for w in report.workers:
            print_worker(w)
        print(f"\n#### DECISION: {report.decision.value}")
        for b in report.blocking_reasons:
            print(f"  BLOCK: {b}")
        for i in report.incomplete_checks:
            print(f"  INCOMPLETE: {i}")
        if a.json:
            Path(a.json).parent.mkdir(parents=True, exist_ok=True)
            Path(a.json).write_text(report.model_dump_json(indent=2), encoding="utf-8")
        if a.md:
            Path(a.md).parent.mkdir(parents=True, exist_ok=True)
            Path(a.md).write_text(to_markdown(report), encoding="utf-8")
        return {"PASS": 0, "FAIL": 1, "INCOMPLETE": 2}[report.decision.value]

    workers: list[WorkerResult] = []
    if a.cmd == "tests":
        workers.append(run_tests(policy, a.path, a.cov, a.timeout))
    else:
        py_files = collect_py(a.paths)
        if a.cmd == "static":
            workers += run_static(py_files, a.paths, policy.get("dependency_manifests", []), policy)
        if a.cmd == "llm":
            workers.append(run_llm(llm_inputs(py_files), policy, simulate=a.simulate_llm))

    for w in workers:
        print_worker(w)
    if a.json:
        Path(a.json).write_text(json.dumps([w.model_dump(mode="json") for w in workers], indent=2),
                                encoding="utf-8")
    return 0 if all(w.status.value == "COMPLETE" for w in workers) else 2


if __name__ == "__main__":
    sys.exit(main())

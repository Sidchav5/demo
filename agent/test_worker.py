"""Component 2: Automated testing & coverage worker (no LLM).

Runs pytest with pytest-cov in a child process whose environment has credentials removed.
In CI this runs in a separate secretless, read-only job (engineering-tests).
"""

from __future__ import annotations

import json
import tempfile
import xml.etree.ElementTree as ET  # nosec B405 - parsing our own junit output
from pathlib import Path

from agent.redaction import redact
from agent.schemas import Finding, Severity, WorkerResult, WorkerStatus
from agent.test_report import coverage_by_file, per_file
from agent.tools import py_cmd, python_module_available, run

# pytest exit codes: 0 ok, 1 tests failed, 2 interrupted, 3 internal, 4 usage, 5 no tests
def run_tests(policy: dict, test_path: str | None = None, cov_pkg: str | None = None,
              timeout: int | None = None, cwd: Path | None = None) -> WorkerResult:
    cfg = policy.get("testing", {})
    test_path = test_path or cfg.get("test_path", "tests")
    cov_pkg = cov_pkg or cfg.get("coverage_package", "")
    timeout = timeout or int(cfg.get("timeout_seconds", 120))
    threshold = float(cfg.get("coverage_threshold", 80))
    sev = policy.get("rule_severity", {}).get("pytest", {})

    if not python_module_available("pytest") or not python_module_available("pytest_cov"):
        return WorkerResult(worker="pytest", status=WorkerStatus.UNAVAILABLE,
                            message="pytest / pytest-cov not installed")
    with tempfile.TemporaryDirectory() as td:
        junit, cov_json = Path(td) / "junit.xml", Path(td) / "cov.json"
        args = py_cmd("pytest") + [test_path, "-q", "-p", "no:cacheprovider",
                                    f"--junitxml={junit}"]
        if cov_pkg:
            args += [f"--cov={cov_pkg}", f"--cov-report=json:{cov_json}", "--cov-report="]
        p = run(args, timeout=timeout, cwd=cwd)
        if p.timed_out:
            return WorkerResult(worker="pytest", status=WorkerStatus.ERROR, duration_ms=p.duration_ms,
                                message=f"test execution timed out after {timeout}s")
        if p.returncode not in (0, 1) or not junit.exists():
            return WorkerResult(worker="pytest", status=WorkerStatus.ERROR, duration_ms=p.duration_ms,
                                message=f"pytest exit code {p.returncode}: "
                                        f"{redact(p.stdout + p.stderr)[-400:]}")
        findings, metrics = [], {}
        root = ET.parse(junit).getroot()  # noqa: S314  # nosec B314 - trusted file we just generated
        suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
        for key in ("tests", "failures", "errors", "skipped"):
            metrics[key] = sum(int(s.get(key, 0)) for s in suites)
        for case in root.iter("testcase"):
            fail = case.find("failure")
            if fail is None:
                fail = case.find("error")
            if fail is None:
                continue
            name = f"{case.get('classname')}::{case.get('name')}"
            file = (case.get("file") or case.get("classname", "").replace(".", "/") + ".py")
            findings.append(Finding(
                source="pytest", rule_id="test_failure", category="test_failure",
                severity=Severity(sev.get("test_failure", "HIGH")), file=file,
                line=int(case.get("line")) + 1 if case.get("line") else None,
                description=f"Test failed: {name}",
                evidence=redact((fail.get("message") or "")[:400]),
                recommendation="Fix the regression or, if the behaviour change is intended, update "
                               "the test in the same PR with justification.",
            ))
        metrics["per_file"] = per_file(junit)
        if cov_pkg and cov_json.exists():
            cov = json.loads(cov_json.read_text(encoding="utf-8"))
            pct = round(cov["totals"]["percent_covered"], 2)
            metrics.update(coverage_percent=pct, coverage_threshold=threshold,
                           coverage_by_file=coverage_by_file(cov_json))
            if pct < threshold:
                findings.append(Finding(
                    source="pytest-cov", rule_id="low_coverage", category="coverage",
                    severity=Severity(sev.get("low_coverage", "MEDIUM")), file=cov_pkg,
                    description=f"Coverage {pct}% is below the {threshold}% threshold",
                    recommendation="Add tests for uncovered branches (see coverage report).",
                ))
        elif cov_pkg:
            return WorkerResult(worker="pytest", status=WorkerStatus.ERROR, findings=findings,
                                metrics=metrics, message="coverage report not produced")
    return WorkerResult(worker="pytest", status=WorkerStatus.COMPLETE, findings=findings,
                        metrics=metrics, duration_ms=p.duration_ms)

"""Acceptance: pytest failures and coverage are captured (Phase 1 tests 5-6)."""

from agent.schemas import WorkerStatus
from agent.test_worker import run_tests


def test_failing_test_is_reported(fixture_file, policy):
    path = fixture_file("failing_test", "test_regression.py")
    r = run_tests(policy, test_path=path, cov_pkg="")
    assert r.status == WorkerStatus.COMPLETE
    assert r.metrics["failures"] == 1
    assert any("test_withdraw" in f.description for f in r.findings)
    assert r.findings[0].severity.value == "HIGH"


def test_baseline_demo_app_passes_with_coverage(policy):
    r = run_tests(policy)
    assert r.status == WorkerStatus.COMPLETE, r.message
    assert r.metrics["failures"] == 0
    assert r.metrics["coverage_percent"] >= 80
    assert r.findings == []


def test_timeout_is_error(fixture_file, policy, tmp_path):
    slow = tmp_path / "test_slow.py"
    slow.write_text("import time\n\ndef test_slow():\n    time.sleep(30)\n")
    r = run_tests(policy, test_path=str(slow), cov_pkg="", timeout=3)
    assert r.status == WorkerStatus.ERROR and "timed out" in r.message

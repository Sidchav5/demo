"""Acceptance: real scanners detect deliberately introduced issues (Phase 1 tests 2-4, 10)."""

from agent import static_worker
from agent.schemas import WorkerStatus


def test_ruff_detects_unused_import_and_variable(fixture_file, policy):
    r = static_worker.run_ruff([fixture_file("unused_import")], policy)
    assert r.status == WorkerStatus.COMPLETE
    rules = {f.rule_id for f in r.findings}
    assert {"F401", "F841"} <= rules


def test_bandit_detects_sql_injection(fixture_file, policy):
    r = static_worker.run_bandit([fixture_file("sql_injection")], policy)
    assert r.status == WorkerStatus.COMPLETE
    f = next(f for f in r.findings if f.rule_id == "B608")
    assert f.severity.value == "HIGH"   # policy override


def test_gitleaks_detects_synthetic_secret_and_redacts(fixture_file, policy):
    path = fixture_file("hardcoded_secret")
    r = static_worker.run_gitleaks([path], policy)
    assert r.status == WorkerStatus.COMPLETE, r.message
    assert any(f.rule_id == "demo-synthetic-secret" for f in r.findings)
    assert all("DEMO_ONLY_FAKE" not in f.model_dump_json() for f in r.findings)
    assert all(f.severity.value == "CRITICAL" for f in r.findings)


def test_clean_code_has_no_findings(policy):
    for fn in (static_worker.run_ruff, static_worker.run_bandit):
        r = fn(["demo_app/wallet.py"], policy)
        assert r.status == WorkerStatus.COMPLETE and r.findings == []


def test_unavailable_tool_is_reported_honestly(monkeypatch, policy):
    monkeypatch.setattr(static_worker, "find_binary", lambda name: None)
    r = static_worker.run_gitleaks(["demo_app"], policy)
    assert r.status == WorkerStatus.UNAVAILABLE


def test_tool_execution_failure_is_error_not_success(monkeypatch, policy):
    from agent.tools import Proc
    monkeypatch.setattr(static_worker, "run", lambda *a, **k: Proc(2, "", "boom", 1))
    assert static_worker.run_ruff(["x.py"], policy).status == WorkerStatus.ERROR

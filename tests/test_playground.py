"""Dashboard adapter: case loading, isolation and execution restrictions."""

import pytest

from agent import playground as pg
from agent.config import ROOT


def case(cid):
    return next(c for c in pg.load_cases() if c["id"] == cid)


def test_twelve_cases_with_metadata():
    cs = pg.load_cases()
    assert len(cs) == 12
    assert all({"target", "checker", "outcome", "flawed", "corrected"} <= set(c) for c in cs)
    assert all(c["target"] in pg.ALLOWED_TARGETS for c in cs)


def test_only_designated_targets():
    with pytest.raises(ValueError):
        pg.run_static_only("agent/policy.py", "x = 1\n")


def test_edited_code_is_never_executed():
    c = case("04_negative_amount")
    r = pg.run_tests_only(c["target"], c["flawed"] + "\nimport os\nos.system('echo pwned')\n")
    assert r.status.value == "INCOMPLETE" and "NOT executed" in r.message


def test_trusted_fixture_runs_in_temp_copy_without_touching_repo():
    before = (ROOT / "demo_app/wallet.py").read_text()
    c = case("07_regression")
    r = pg.run_tests_only(c["target"], c["flawed"])
    assert r.status.value == "COMPLETE" and r.metrics["failures"] >= 1
    assert (ROOT / "demo_app/wallet.py").read_text() == before


def test_static_on_case_snippet_uses_real_tools():
    c = case("02_sql_injection")
    ws = {w.worker: w for w in pg.run_static_only(c["target"], c["flawed"])}
    assert any(f.rule_id == "B608" and f.file == "demo_app/reports.py" for f in ws["bandit"].findings)


def test_llm_authorisation_is_restored(monkeypatch):
    monkeypatch.setenv("ALLOW_EXTERNAL_LLM", "false")
    with pg.llm_authorised(True):
        import os
        assert os.environ["ALLOW_EXTERNAL_LLM"] == "true"
    assert os.environ["ALLOW_EXTERNAL_LLM"] == "false"


def test_complete_review_without_llm_is_incomplete():
    c = case("12_corrected_baseline")
    rep, _ = pg.run_complete(c["target"], c["flawed"], allow_llm=False)
    assert rep.decision.value == "INCOMPLETE"

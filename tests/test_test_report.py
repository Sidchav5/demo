"""Per-file test report (CI job summary + dashboard) and the playground's PR-like diff."""

import json

from agent.playground import ALLOWED_TARGETS, changed_file, load_cases
from agent.test_report import coverage_by_file, per_file, to_markdown

JUNIT = """<?xml version="1.0"?>
<testsuites><testsuite name="pytest" tests="3" failures="1" errors="0" skipped="1">
<testcase classname="demo_app.tests.test_wallet" name="test_ok"/>
<testcase classname="demo_app.tests.test_wallet" name="test_bad"><failure message="assert 1 == 2"/></testcase>
<testcase classname="demo_app.tests.test_ledger" name="test_skip"><skipped/></testcase>
</testsuite></testsuites>"""


def test_per_file_counts_and_failures(tmp_path):
    j = tmp_path / "junit.xml"
    j.write_text(JUNIT, encoding="utf-8")
    rows = {r["file"]: r for r in per_file(j)}
    w = rows["demo_app/tests/test_wallet.py"]
    assert (w["tests"], w["passed"], w["failed"]) == (2, 1, 1)
    assert w["failures"][0] == {"test": "test_bad", "message": "assert 1 == 2"}
    assert rows["demo_app/tests/test_ledger.py"]["skipped"] == 1


def test_markdown_lists_files_failures_and_coverage(tmp_path):
    j = tmp_path / "junit.xml"
    j.write_text(JUNIT, encoding="utf-8")
    cov = tmp_path / "cov.json"
    cov.write_text(json.dumps({"files": {
        "demo_app/wallet.py": {"summary": {"num_statements": 10, "missing_lines": 1, "percent_covered": 90.0}},
        "demo_app/tests/test_wallet.py": {"summary": {"num_statements": 5, "missing_lines": 0, "percent_covered": 100}},
    }, "totals": {"percent_covered": 90.0}}), encoding="utf-8")
    md = to_markdown(per_file(j), coverage_by_file(cov), 90.0, 80)
    assert "1/3 passed" in md and "`demo_app/tests/test_wallet.py::test_bad`" in md
    assert "`demo_app/wallet.py` | 10 | 1 | 90.0%" in md
    assert "tests/test_wallet.py` | 5" not in md            # test files excluded from module coverage


def test_new_modules_are_designated_demo_targets():
    for m in ("accounts", "transfers", "ledger"):
        assert f"demo_app/{m}.py" in ALLOWED_TARGETS and f"demo_app/tests/test_{m}.py" in ALLOWED_TARGETS


def test_playground_sends_a_diff_for_edited_repo_files():
    case = next(c for c in load_cases() if c["id"] == "15_transfer_skips_authorization")
    cf = changed_file(case["target"], case["flawed"])
    assert cf.status == "modified" and "-    src_balance = src.withdraw(actor, amount)" in cf.patch
    assert cf.added_lines                                    # only the edited line is "added"
    assert changed_file(case["target"], case["corrected"]).status == "added"   # unchanged -> full review
    assert changed_file("demo_app/reports.py", "x = 1\n").status == "added"    # new file

"""Per-test-file results and per-module coverage (stdlib only: also runs in the secretless test job).

Used by:
- the engineering-tests job (scripts/test_report.py -> GitHub job summary),
- the testing worker (metrics shown in the dashboard's Test suite tab).
"""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET  # nosec B405 - parsing junit we generated ourselves
from collections import OrderedDict
from pathlib import Path


def _file_of(case: ET.Element) -> str:
    f = case.get("file")
    if f:
        return f.replace("\\", "/")
    return (case.get("classname") or "unknown").replace(".", "/") + ".py"


def per_file(junit_path: Path) -> list[dict]:
    """[{file, tests, passed, failed, skipped, failures:[{test, message}]}] ordered by file."""
    root = ET.parse(junit_path).getroot()  # noqa: S314  # nosec B314 - trusted, self-generated file
    rows: OrderedDict[str, dict] = OrderedDict()
    for case in root.iter("testcase"):
        f = _file_of(case)
        r = rows.setdefault(f, {"file": f, "tests": 0, "passed": 0, "failed": 0, "skipped": 0, "failures": []})
        r["tests"] += 1
        bad = case.find("failure")
        if bad is None:
            bad = case.find("error")
        if bad is not None:
            r["failed"] += 1
            r["failures"].append({"test": case.get("name", ""), "message": (bad.get("message") or "")[:300]})
        elif case.find("skipped") is not None:
            r["skipped"] += 1
        else:
            r["passed"] += 1
    return [rows[k] for k in sorted(rows)]


def coverage_by_file(cov_json: Path, include_tests: bool = False) -> list[dict]:
    """[{file, statements, missing, percent}] from a coverage.py JSON report."""
    data = json.loads(cov_json.read_text(encoding="utf-8"))
    out = []
    for f, d in sorted(data.get("files", {}).items()):
        f = f.replace("\\", "/")
        if (not include_tests and "/tests/" in f"/{f}") or f.endswith("__init__.py"):
            continue
        s = d["summary"]
        out.append({"file": f, "statements": s["num_statements"], "missing": s["missing_lines"],
                    "percent": round(s["percent_covered"], 1)})
    return out


def to_markdown(files: list[dict], coverage: list[dict], total_cov: float | None = None,
                threshold: float | None = None) -> str:
    t = sum(r["tests"] for r in files)
    failed = sum(r["failed"] for r in files)
    passed = sum(r["passed"] for r in files)
    skipped = sum(r["skipped"] for r in files)
    lines = [f"### Test results: {'❌' if failed else '✅'} {passed}/{t} passed"
             + (f", {skipped} skipped" if skipped else ""),
             "", "| Test file | Tests | Passed | Failed | Skipped |", "|---|---:|---:|---:|---:|"]
    for r in files:
        mark = "❌" if r["failed"] else "✅"
        lines.append(f"| {mark} `{r['file']}` | {r['tests']} | {r['passed']} | {r['failed']} | {r['skipped']} |")
    fails = [(r["file"], x) for r in files for x in r["failures"]]
    if fails:
        lines += ["", "**Failing tests**", ""]
        lines += [f"- `{f}::{x['test']}`: {x['message'].splitlines()[0] if x['message'] else ''}"
                  for f, x in fails]
    if coverage:
        head = "### Coverage by module"
        if total_cov is not None:
            head += f": {total_cov:.1f}%" + (f" (gate {threshold:.0f}%)" if threshold else "")
        lines += ["", head, "", "| Module | Statements | Missing | Covered |", "|---|---:|---:|---:|"]
        lines += [f"| `{c['file']}` | {c['statements']} | {c['missing']} | {c['percent']}% |" for c in coverage]
    return "\n".join(lines) + "\n"

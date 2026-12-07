"""Render per-test-file results and per-module coverage as Markdown.

    python scripts/test_report.py junit.xml coverage.json [threshold] >> "$GITHUB_STEP_SUMMARY"

Used by the engineering-tests job so every PR shows a table of test files and their results.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent.test_report import coverage_by_file, per_file, to_markdown  # noqa: E402


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    junit, cov = Path(argv[0]), Path(argv[1])
    threshold = float(argv[2]) if len(argv) > 2 else None
    if not junit.exists():
        print("### Test results\n\nNo JUnit report was produced (collection or setup error); see the job log.")
        return 0
    coverage, total = [], None
    if cov.exists():
        coverage = coverage_by_file(cov)
        total = json.loads(cov.read_text(encoding="utf-8"))["totals"]["percent_covered"]
    print(to_markdown(per_file(junit), coverage, total, threshold))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""Demo helper: copy a demo-case snippet into its designated synthetic target file.

    python scripts/demo.py list
    python scripts/demo.py apply 04_negative_amount        # writes the FLAWED snippet
    python scripts/demo.py apply 04_negative_amount --fixed # writes the CORRECTED snippet
    python scripts/demo.py restore                          # undo all demo changes (git checkout / delete)

It only touches designated synthetic demo files, and never commits, pushes or merges.
"""

from __future__ import annotations

import subprocess  # nosec B404 - fixed git argument lists only
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent.playground import ALLOWED_TARGETS, load_cases  # noqa: E402

NEW_FILES = {"demo_app/reports.py", "demo_app/config.py"}   # created by cases, not in the baseline
REFUSE = {"requirements.txt"}                                 # reviewer installs main's manifest: use dashboard


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in {"list", "apply", "restore"}:
        print(__doc__)
        return 2
    cases = {c["id"]: c for c in load_cases()}
    if argv[0] == "list":
        for c in cases.values():
            print(f"{c['id']:<28} {c['target']:<32} {c['checker']}")
        return 0
    if argv[0] == "restore":
        tracked = sorted(t for t in ALLOWED_TARGETS if t not in NEW_FILES | REFUSE)
        subprocess.call(["git", "checkout", "--", *tracked], cwd=ROOT)  # noqa: S603,S607  # nosec
        for f in NEW_FILES:
            if (ROOT / f).exists():
                (ROOT / f).unlink()
                print(f"deleted {f}")
        print("restored demo files to the committed version")
        return 0
    if len(argv) < 2 or argv[1] not in cases:
        print("unknown case; run: python scripts/demo.py list")
        return 2
    c = cases[argv[1]]
    if c["target"] in REFUSE:
        print("This case is demonstrated in the dashboard only (the GitHub reviewer installs main's "
              "requirements.txt; never commit deliberately vulnerable pins).")
        return 2
    if c["target"] not in ALLOWED_TARGETS:
        print("refusing: target is not a designated demo file")
        return 2
    kind = "corrected" if "--fixed" in argv else "flawed"
    (ROOT / c["target"]).write_text(c[kind], encoding="utf-8", newline="\n")
    print(f"wrote {kind} snippet of {c['id']} to {c['target']}  (nothing committed)")
    if c.get("simulate_llm"):
        print(f"note: this case is a SIMULATED failure - run: python -m agent.cli review demo_app "
              f"--simulate-llm {c['simulate_llm']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""Regenerate the module map in config/review_context.md from the code.

    python scripts/update_context.py           # rewrite the auto-generated section
    python scripts/update_context.py --check   # exit 1 if the section is out of date (used by CI)

Only the section between the AUTO-GENERATED markers is touched; hand-written rules are preserved.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent.config import load_policy  # noqa: E402
from agent.context import context_settings, refreshed_context  # noqa: E402


def main(argv: list[str]) -> int:
    policy = load_policy()
    path = ROOT / context_settings(policy)["file"]
    current, fresh = refreshed_context(ROOT, policy)
    if "--check" in argv:
        if current.replace("\r\n", "\n") != fresh.replace("\r\n", "\n"):
            print(f"{path.relative_to(ROOT)} is out of date: run `python scripts/update_context.py` and commit it.")
            return 1
        print("review context is up to date")
        return 0
    path.write_text(fresh, encoding="utf-8", newline="\n")
    print(f"updated {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

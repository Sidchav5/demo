"""One-command GitHub PR demo (works while the dashboard is running; never touches your files).

    python scripts/pr_demo.py new 04_negative_amount              # new branch + flawed code -> opens "Create PR" page
    python scripts/pr_demo.py fix demo/04-negative-amount-101530 04_negative_amount   # push the fix to that PR

The commit is built on top of origin/main with git plumbing; only demo/... branches are pushed; nothing is merged.
"""

from __future__ import annotations

import sys
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent.github_demo import DemoGitError, create_demo_pr, push_update  # noqa: E402
from agent.playground import load_cases  # noqa: E402


def main(argv: list[str]) -> int:
    cases = {c["id"]: c for c in load_cases()}
    try:
        if len(argv) == 2 and argv[0] == "new" and argv[1] in cases:
            c = cases[argv[1]]
            r = create_demo_pr(c["id"], c["title"], c["target"], c["flawed"])
            print(f"pushed branch: {r['branch']}  (commit {r['sha'][:7]}, file {c['target']})")
            url = r["pr_url"] or r["compare_url"]
            print(("PR created: " if r["pr_url"] else "Open this and click 'Create pull request':\n  ") + url)
            webbrowser.open(url)
            print(f"\nTo push the fix later:\n  python scripts/pr_demo.py fix {r['branch']} {c['id']}")
            return 0
        if len(argv) == 3 and argv[0] == "fix" and argv[2] in cases:
            c = cases[argv[2]]
            sha = push_update(argv[1], c["target"], c["corrected"], f"fix: {c['title']} ({c['id']})")
            print(f"pushed fix to {argv[1]} (commit {sha[:7]}) -> GitHub re-reviews automatically")
            return 0
    except DemoGitError as exc:
        print(f"ERROR: {exc}")
        return 1
    print(__doc__)
    print("cases:", ", ".join(cases))
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

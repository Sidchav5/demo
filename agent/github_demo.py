"""Local dashboard helper: send a demo snippet to GitHub as a new PR branch (or update it).

Explicit, per-click user action only. Safety properties:
- Only designated synthetic demo files (ALLOWED_TARGETS) can be written.
- Commits are built with git plumbing on top of origin/main using a temporary index, so the working tree,
  the current branch and the running dashboard are never touched.
- Pushes only to new `demo/...` branches, never to main; never merges or approves.
- PR creation: `gh pr create` if the GitHub CLI is authenticated; otherwise a prefilled
  "Open a pull request" link (one click). No Personal Access Token is required.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess  # nosec B404 - fixed git/gh argument lists only
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

from agent.config import ROOT

ALLOWED = {"demo_app/wallet.py", "demo_app/accounts.py", "demo_app/transfers.py", "demo_app/ledger.py",
           "demo_app/reports.py", "demo_app/config.py", "demo_app/tests/test_wallet.py",
           "demo_app/tests/test_accounts.py", "demo_app/tests/test_transfers.py", "demo_app/tests/test_ledger.py"}
GITHUB_ONLY_DASHBOARD = {"09_vulnerable_dependency", "11_gemini_failure"}


class DemoGitError(Exception):
    pass


def _git(args: list[str], cwd: Path, env: dict | None = None, inp: str | None = None, timeout: int = 90) -> str:
    # bytes I/O: text-mode pipes on Windows would turn LF into CRLF inside the committed file
    p = subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, timeout=timeout,  # noqa: S603,S607
                       input=inp.encode("utf-8") if inp is not None else None)  # nosec B603 B607
    if p.returncode != 0:
        raise DemoGitError(f"git {args[0]} failed: {p.stderr.decode('utf-8', 'replace').strip()[:300]}")
    return p.stdout.decode("utf-8", "replace").strip()


def repo_slug(cwd: Path = ROOT) -> str:
    url = _git(["remote", "get-url", "origin"], cwd)
    m = re.search(r"github\.com[:/](.+?/.+?)(?:\.git)?$", url)
    if not m:
        raise DemoGitError("origin is not a GitHub repository")
    return m.group(1)


def _commit(cwd: Path, parent_ref: str, target: str, content: str, message: str) -> str:
    """Create a commit = parent tree with `target` replaced by `content`, without touching the work tree."""
    with tempfile.TemporaryDirectory(prefix="demo-index-") as td:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(td) / "index")}
        _git(["read-tree", parent_ref], cwd, env)
        blob = _git(["hash-object", "-w", "--stdin"], cwd, env, inp=content.replace("\r\n", "\n"))
        _git(["update-index", "--add", "--cacheinfo", f"100644,{blob},{target}"], cwd, env)
        tree = _git(["write-tree"], cwd, env)
        return _git(["commit-tree", tree, "-p", parent_ref, "-m", message], cwd, env)


def _gh_ready() -> bool:
    if not shutil.which("gh"):
        return False
    p = subprocess.run(["gh", "auth", "status"], capture_output=True, text=True, timeout=20)  # noqa: S603,S607  # nosec
    return p.returncode == 0


def create_demo_pr(case_id: str, title: str, target: str, content: str, cwd: Path = ROOT,
                   remote: str = "origin", base: str = "main", open_pr: bool = True) -> dict:
    if target not in ALLOWED:
        raise DemoGitError(f"{target} is not a designated demo file")
    if case_id in GITHUB_ONLY_DASHBOARD:
        raise DemoGitError("this case is demonstrated in the dashboard only")
    _git(["fetch", "-q", remote, base], cwd)
    branch = f"demo/{case_id.replace('_', '-')}-{time.strftime('%H%M%S')}"
    sha = _commit(cwd, f"{remote}/{base}", target, content, f"demo: {title} ({case_id})")
    _git(["push", "-q", remote, f"{sha}:refs/heads/{branch}"], cwd)
    slug = repo_slug(cwd)
    body = (f"Live demo PR created from the local dashboard (case `{case_id}`, file `{target}`).\n\n"
            "Synthetic demo code. Do not merge.")
    out = {"branch": branch, "sha": sha, "repo": slug, "pr_url": None,
           "compare_url": (f"https://github.com/{slug}/compare/{base}...{quote(branch, safe='')}"
                           f"?quick_pull=1&title={quote('DEMO: ' + title)}&body={quote(body)}")}
    if open_pr and _gh_ready():
        p = subprocess.run(["gh", "pr", "create", "-R", slug, "--base", base, "--head", branch,  # noqa: S603,S607
                            "--title", f"DEMO: {title}", "--body", body],
                           cwd=cwd, capture_output=True, text=True, timeout=60)  # nosec B603 B607
        if p.returncode == 0:
            out["pr_url"] = p.stdout.strip().splitlines()[-1]
    return out


def push_update(branch: str, target: str, content: str, message: str, cwd: Path = ROOT,
                remote: str = "origin") -> str:
    """Add a commit with new content for `target` on an existing demo branch (re-review trigger)."""
    if target not in ALLOWED:
        raise DemoGitError(f"{target} is not a designated demo file")
    if not branch.startswith("demo/"):
        raise DemoGitError("only demo/ branches can be updated")
    _git(["fetch", "-q", remote, branch], cwd)
    sha = _commit(cwd, f"{remote}/{branch}", target, content, message)
    _git(["push", "-q", remote, f"{sha}:refs/heads/{branch}"], cwd)
    return sha

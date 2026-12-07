"""Privileged PR reviewer entry point (runs from the TRUSTED base branch in GitHub Actions).

Never checks out, imports, installs or executes PR code: PR files are fetched through the REST API as
data. Publishes one summary comment, optional inline COMMENT review, and the `engineering-review`
commit status on the exact head SHA. The agent can never approve, merge or deploy.

Usage: python -m agent.ci_review --pr 12 [--simulate-llm rate_limit]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from agent.config import load_env, load_policy
from agent.context import context_settings
from agent.diff import ChangedFile
from agent.github_client import GitHubClient, GitHubError
from agent.orchestrator import ReviewInput, review
from agent.report import MARKER, to_markdown
from agent.schemas import Finding, Severity, WorkerResult, WorkerStatus

CONTEXT = "engineering-review"
MAX_PY_FILES = 25
MAX_CHANGED_LINES = 2000
STATE = {"PASS": "success", "FAIL": "failure", "INCOMPLETE": "failure"}


def run_url() -> str | None:
    s, r, i = (os.environ.get(k) for k in ("GITHUB_SERVER_URL", "GITHUB_REPOSITORY", "GITHUB_RUN_ID"))
    return f"{s}/{r}/actions/runs/{i}" if s and r and i else None


def build_input(gh: GitHubClient, pr: dict, policy: dict) -> ReviewInput:
    head, base = pr["head"]["sha"], pr["base"]["sha"]
    files = gh.pull_files(pr["number"])
    notes: list[str] = []
    py = [f for f in files if f.is_python and f.status != "removed"]
    changed_lines = sum(len(f.added_lines) for f in py)   # reviewable (Python) lines only, not docs
    if len(py) > MAX_PY_FILES or changed_lines > MAX_CHANGED_LINES:
        notes.append(f"oversized PR ({len(py)} python files, {changed_lines} changed python lines; limits "
                     f"{MAX_PY_FILES}/{MAX_CHANGED_LINES}) — split the PR or request manual review")
        py = py[:MAX_PY_FILES]
    contents: dict[str, str] = {}
    for f in py:
        text = gh.file_content(f.path, head)
        if text is None:
            notes.append(f"{f.path}: content unavailable at {head[:7]}")
        else:
            contents[f.path] = text
    by_path = {f.path for f in files}
    for m in policy.get("dependency_manifests", []):
        text = gh.file_content(m, head)
        if text is not None:
            contents[m] = text
            if m not in by_path:
                files.append(ChangedFile(path=m, status="unchanged-context"))
    # If the PR updates the context file, use its version ONLY for the drift check; the prompt keeps the
    # reviewed base-branch version so a PR cannot rewrite the rules it is judged by.
    pr_context = None
    ctx_file = context_settings(policy)["file"]
    if ctx_file in by_path:
        pr_context = gh.file_content(ctx_file, head)
    return ReviewInput(repo=gh.repo, files=files, contents=contents, pr_number=pr["number"],
                       base_sha=base, head_sha=head, title=pr.get("title") or "",
                       body=pr.get("body") or "", extra_incomplete=notes, pr_context=pr_context)


def tests_check(gh: GitHubClient, sha: str) -> WorkerResult:
    """Read the secretless engineering-tests check result for this SHA. Treated as untrusted data:
    only the conclusion and link are used. Not finished / missing => INCOMPLETE (fail closed)."""
    name = "engineering-tests"
    try:
        runs = gh.check_runs(sha, name)
    except Exception as exc:  # noqa: BLE001
        return WorkerResult(worker=name, status=WorkerStatus.INCOMPLETE, message=f"lookup failed: {type(exc).__name__}")
    if not runs:
        return WorkerResult(worker=name, status=WorkerStatus.INCOMPLETE, message="no test run found for this commit")
    run = sorted(runs, key=lambda r: r.get("started_at") or "")[-1]
    concl, url = run.get("conclusion"), run.get("html_url", "")
    if run.get("status") != "completed":
        return WorkerResult(worker=name, status=WorkerStatus.INCOMPLETE, message=f"still {run.get('status')}: {url}")
    if concl == "success":
        return WorkerResult(worker=name, status=WorkerStatus.COMPLETE,
                            message=f"passed (coverage gate 80%); per-file results in the job summary: {url}")
    if concl == "failure":
        return WorkerResult(worker=name, status=WorkerStatus.COMPLETE, message=f"failed: {url}", findings=[Finding(
            source="pytest", rule_id="engineering-tests", category="test_failure", severity=Severity.HIGH,
            description="Automated tests or the coverage gate failed in the secretless engineering-tests job",
            recommendation=f"The job summary lists every test file and the failing tests: {url}")])
    return WorkerResult(worker=name, status=WorkerStatus.INCOMPLETE, message=f"conclusion={concl}: {url}")


def inline_comments(report, files_by_path: dict[str, ChangedFile], limit: int = 10) -> list[dict]:
    out = []
    for f in report.findings:
        cf = files_by_path.get(f.file or "")
        if not f.line or not cf or f.line not in cf.added_lines or f.severity.value == "LOW":
            continue          # only valid diff anchors on changed lines
        tag = "🤖 AI candidate (unverified)" if f.verification.value == "AI_candidate" else "deterministic"
        out.append({"path": f.file, "line": f.line, "side": "RIGHT",
                    "body": f"**[{f.severity.value}] {f.source}/{f.rule_id}** — {tag}\n\n"
                            f"{f.description[:600]}\n\n**Suggested fix:** {f.recommendation[:400]}"})
        if len(out) >= limit:
            break
    return out


def main(argv: list[str] | None = None) -> int:
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--pr", type=int, required=True)
    ap.add_argument("--expected-sha", help="head SHA from the triggering event")
    ap.add_argument("--simulate-llm", choices=["rate_limit", "outage", "invalid_json", "auth_error"])
    ap.add_argument("--out", default="reports")
    ap.add_argument("--no-publish", action="store_true")
    a = ap.parse_args(argv)
    repo = os.environ["GITHUB_REPOSITORY"]
    gh, policy = GitHubClient(repo), load_policy()

    pr = gh.pull(a.pr)
    head = pr["head"]["sha"]
    # ---- identity validation ----
    if pr["base"]["repo"]["full_name"] != repo:
        print("PR does not target this repository; refusing.")
        return 2
    if a.expected_sha and a.expected_sha != head:
        print(f"Stale event: event SHA {a.expected_sha[:7]} != current head {head[:7]}; a newer run "
              "will review the latest commit.")
        return 0
    publish = not a.no_publish
    if publish:
        gh.set_status(head, "pending", "Engineering review running", CONTEXT, run_url())
    if pr["head"]["repo"] is None or pr["head"]["repo"]["full_name"] != repo:
        if publish:
            gh.set_status(head, "error", "Fork PRs unsupported: manual review required", CONTEXT, run_url())
        print("Fork PR: automated review (and Gemini) not run; manual review required.")
        return 2

    try:
        inp = build_input(gh, pr, policy)
        report = review(inp, policy, simulate_llm=a.simulate_llm,
                        extra_workers=[tests_check(gh, head)])
    except Exception as exc:  # fail closed, never leave a stale success
        if publish:
            gh.set_status(head, "error", f"Review crashed: {type(exc).__name__}. Re-run the job.",
                          CONTEXT, run_url())
        raise

    md = to_markdown(report)
    if url := run_url():
        md += f"\n- Workflow run: {url}"
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "review.json").write_text(report.model_dump_json(indent=2), encoding="utf-8")
    (out / "review.md").write_text(md, encoding="utf-8")
    print(md)

    # ---- stale check right before publishing (N09) ----
    current = gh.pull(a.pr)["head"]["sha"]
    if current != head:
        print(f"Head moved {head[:7]} -> {current[:7]} during review; discarding stale result.")
        if publish:
            gh.set_status(head, "error", "Superseded by a newer commit", CONTEXT, run_url())
        return 0
    if publish:
        print("summary comment:", gh.upsert_comment(a.pr, MARKER, md))
        try:
            gh.inline_review(a.pr, head, inline_comments(report, {f.path: f for f in inp.files}))
        except GitHubError as exc:   # inline comments are best-effort; summary has everything
            print(f"inline comments skipped: {exc}")
        counts = json.dumps({s: sum(1 for f in report.findings if f.severity.value == s)
                             for s in ("CRITICAL", "HIGH", "MEDIUM", "LOW")})
        gh.set_status(head, STATE[report.decision.value],
                      f"{report.decision.value} {counts}"[:140], CONTEXT, run_url())
    return {"PASS": 0, "FAIL": 1, "INCOMPLETE": 1}[report.decision.value]


def entry() -> int:
    """Exit 0 once a result was published or the run was legitimately skipped (the commit status is
    the gate). A crash leaves no marker, so the workflow's fail-closed step sets status=error."""
    rc = main()
    Path("reports").mkdir(exist_ok=True)
    (Path("reports") / ".published").write_text(str(rc), encoding="utf-8")
    return rc


if __name__ == "__main__":
    sys.exit(entry())

"""Deterministic central orchestrator (no LLM).

Order of operations (security-relevant):
 1. Collect PR/local metadata and changed files (bound to exact head SHA).
 2. Materialise changed files as DATA in an isolated temp dir (never imported / executed).
 3. Static & security worker (Ruff, Bandit, Gitleaks, pip-audit) run concurrently with trusted configs.
 4. Secret gate: if Gitleaks or redaction detects a secret, Gemini is NOT called.
 5. Gemini contextual review on sanitized changed code, plus repository context from the trusted
    tree: config/review_context.md and related unchanged files (callers, tests, imports).
 5b. Context drift check: new public API not described in the context file -> LOW advisory.
 6. Normalise, filter to changed lines, deduplicate, apply deterministic policy, build report.
Tests run in the separate secretless `engineering-tests` job; their result is a separate required check.
"""

from __future__ import annotations

import tempfile
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from agent import __version__
from agent.config import ROOT
from agent.context import context_drift, context_settings, load_project_context, related_context
from agent.diff import ChangedFile
from agent.llm_worker import run_llm
from agent.policy import evaluate
from agent.schemas import Finding, ReviewReport, WorkerResult, WorkerStatus
from agent.static_worker import run_static
from agent.test_worker import run_tests

LINE_SCOPED_SOURCES = {"ruff", "bandit", "gitleaks"}


@dataclass
class ReviewInput:
    repo: str
    files: list[ChangedFile]
    contents: dict[str, str]                 # head-side content of changed, non-removed files
    pr_number: int | None = None
    base_sha: str | None = None
    head_sha: str | None = None
    title: str = ""
    body: str = ""
    extra_incomplete: list[str] = field(default_factory=list)
    pr_context: str | None = None            # PR's own version of the context file, if it changed it


def _filter_to_changed_lines(w: WorkerResult, files: dict[str, ChangedFile]) -> WorkerResult:
    """Keep line findings that touch added/modified lines; file-level findings are kept."""
    if w.worker not in LINE_SCOPED_SOURCES:
        return w
    kept: list[Finding] = []
    for f in w.findings:
        cf = files.get(f.file or "")
        if f.line is None or cf is None or cf.status == "added" or f.line in cf.added_lines:
            kept.append(f)
    w.metrics["filtered_unchanged_lines"] = len(w.findings) - len(kept)
    w.findings = kept
    return w


def review(inp: ReviewInput, policy: dict, run_test_worker: bool = False,
           simulate_llm: str | None = None, llm_client=None,
           extra_workers: list[WorkerResult] | None = None,
           context_root: Path = ROOT) -> ReviewReport:
    """Run all workers and the policy. context_root is the TRUSTED tree (main in CI) used for context."""
    start = time.monotonic()
    by_path = {f.path: f for f in inp.files}
    py_paths = [f.path for f in inp.files if f.is_python and f.status != "removed"
                and f.path in inp.contents]
    manifests_cfg = set(policy.get("dependency_manifests", []))
    incomplete_notes = list(inp.extra_incomplete)
    for f in inp.files:
        if f.patch_truncated:
            incomplete_notes.append(f"{f.path}: diff not provided by GitHub (too large/binary)")

    with tempfile.TemporaryDirectory(prefix="review-") as td:
        tmp = Path(td)
        for path, text in inp.contents.items():         # data only: written, never executed
            dst = (tmp / path).resolve()
            if tmp.resolve() not in dst.parents:          # path traversal guard
                incomplete_notes.append(f"{path}: rejected unsafe path")
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(text, encoding="utf-8")
        tmp_py = [str(tmp / p) for p in py_paths]
        manifests = [str(tmp / p) for p in inp.contents if p in manifests_cfg]
        scan_targets = [str(tmp)] if inp.contents else []
        workers = run_static(tmp_py, scan_targets, manifests, policy, root=tmp)

    workers = [_filter_to_changed_lines(w, by_path) for w in workers]
    if run_test_worker:
        workers.append(run_tests(policy))
    workers += extra_workers or []

    # ---- Secret gate BEFORE any outbound LLM request ----
    gl = next(w for w in workers if w.worker == "gitleaks")
    if gl.status != WorkerStatus.COMPLETE:
        workers.append(WorkerResult(worker="gemini", status=WorkerStatus.INCOMPLETE,
                                    message="skipped: secret scan did not complete (fail closed)"))
    elif gl.findings:
        workers.append(WorkerResult(worker="gemini", status=WorkerStatus.INCOMPLETE,
                                    message="skipped: Gitleaks detected a possible secret; remove it "
                                            "and push again to get the AI review"))
    else:
        # New files are already sent in full (numbered); their diff would duplicate them. Send diffs
        # only for modified files so the model sees what changed without doubling the input size.
        diff = "\n".join(f"--- {f.path}\n{f.patch}" for f in inp.files
                         if f.is_python and f.patch and f.status != "added")
        changed_py = {p: inp.contents[p] for p in py_paths}
        project_context, related = "", {}
        if context_settings(policy)["enabled"]:
            project_context = load_project_context(policy, context_root)
            related, _ = related_context(changed_py, policy, context_root)
        workers.append(run_llm(changed_py, policy, pr_title=inp.title, pr_body=inp.body, diff=diff,
                               simulate=simulate_llm, client=llm_client,
                               project_context=project_context, related=related))
    if context_settings(policy)["enabled"]:
        workers.append(context_drift({p: inp.contents[p] for p in py_paths}, policy, context_root,
                                     pr_context=inp.pr_context))

    eff_policy = policy
    if not run_test_worker:   # tests are enforced by the separate required `engineering-tests` check
        eff_policy = {**policy, "required_workers": [w for w in policy.get("required_workers", [])
                                                     if w != "pytest"]}
    if extra_workers:
        eff_policy = {**eff_policy, "required_workers": list(eff_policy.get("required_workers", [])) +
                      [w for w in policy.get("ci_required_workers", []) if w in {x.worker for x in extra_workers}]}
    decision, findings, blocking, incomplete = evaluate(workers, eff_policy)
    incomplete = incomplete + incomplete_notes
    if incomplete_notes and decision.value == "PASS":
        from agent.schemas import ReviewDecision
        decision = ReviewDecision.INCOMPLETE
    report = ReviewReport(
        review_id=uuid.uuid4().hex[:12], repo=inp.repo, pr_number=inp.pr_number,
        base_sha=inp.base_sha, head_sha=inp.head_sha, changed_files=[f.path for f in inp.files],
        workers=workers, findings=findings, decision=decision, blocking_reasons=blocking,
        incomplete_checks=incomplete, agent_version=__version__)
    report.workers.append(WorkerResult(worker="orchestrator", status=WorkerStatus.COMPLETE,
                                       duration_ms=int((time.monotonic() - start) * 1000)))
    return report


def local_input(repo: str, base: str | None, head: str, paths: list[str]) -> ReviewInput:
    """Build input from git refs (changed files) or from explicit paths (full files)."""
    from agent.diff import local_changes
    if base:
        files = local_changes(base, head)
    else:
        files = []
        for p in paths:
            root = ROOT / p
            items = [root] if root.is_file() else sorted(root.rglob("*"))
            for f in items:
                if f.is_file() and f.suffix in (".py", ".txt", ".toml", ".yml", ".cfg") \
                        and not {".venv", "__pycache__", "fixtures", "demo_cases"} & set(f.parts):
                    files.append(ChangedFile(path=f.relative_to(ROOT).as_posix(), status="added"))
        from agent.config import load_policy
        for m in load_policy().get("dependency_manifests", []):
            if (ROOT / m).exists() and m not in {f.path for f in files}:
                files.append(ChangedFile(path=m, status="added"))
    contents = {}
    for f in files:
        if f.status != "removed" and (ROOT / f.path).exists():
            contents[f.path] = (ROOT / f.path).read_text(encoding="utf-8", errors="replace")
    return ReviewInput(repo=repo, files=files, contents=contents)

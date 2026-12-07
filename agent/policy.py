"""Deterministic policy engine (B14/X07). The LLM never decides merge eligibility."""

from __future__ import annotations

from agent.schemas import (SEVERITY_ORDER, Finding, ReviewDecision, Verification, WorkerResult,
                           WorkerStatus)

CATEGORY_ALIASES = {"hardcoded_secret": "security", "dependency_vulnerability": "security",
                    "coding_standard": "maintainability"}


def deduplicate(findings: list[Finding]) -> list[Finding]:
    """Merge findings on the same file/line/normalised category; keep highest severity and
    deterministic evidence first, preserving provenance in also_reported_by."""
    def key(f: Finding):
        cat = CATEGORY_ALIASES.get(f.category, f.category)
        if f.source in ("ruff", "bandit") or f.verification == Verification.AI_CANDIDATE:
            cat = "security" if cat in ("security", "authorization") else cat
        return (f.file, f.line, cat) if f.line else (f.source, f.rule_id, f.file, f.description)

    ordered = sorted(findings, key=lambda f: (SEVERITY_ORDER[f.severity],
                                               f.verification != Verification.DETERMINISTIC))
    merged: dict = {}
    for f in ordered:
        k = key(f)
        if k in merged:
            keep = merged[k]
            if f.source not in keep.also_reported_by and f.source != keep.source:
                keep.also_reported_by.append(f.source)
        else:
            merged[k] = f.model_copy(deep=True)
    return sorted(merged.values(), key=lambda f: (SEVERITY_ORDER[f.severity], f.file or "",
                                                   f.line or 0))


def evaluate(workers: list[WorkerResult], policy: dict):
    """Return (decision, findings, blocking_reasons, incomplete_checks)."""
    required = set(policy.get("required_workers", []))
    sev_policy = policy.get("severity_policy", {})
    findings = deduplicate([f for w in workers for f in w.findings])
    blocking, incomplete = [], []

    for w in workers:
        if w.status != WorkerStatus.COMPLETE and w.worker in required:
            incomplete.append(f"{w.worker}: {w.status.value} — {w.message}")
    present = {w.worker for w in workers}
    for name in sorted(required - present):
        incomplete.append(f"{name}: NOT RUN — required worker missing from this review")

    for f in findings:
        f.blocking = sev_policy.get(f.severity.value, "advisory") == "block"
        if f.blocking:
            tag = " (AI candidate: fix or record human adjudication)" \
                if f.verification == Verification.AI_CANDIDATE else ""
            loc = f"{f.file}:{f.line}" if f.line else (f.file or "")
            blocking.append(f"[{f.severity.value}] {f.source}/{f.rule_id} {loc}{tag}")

    if incomplete:
        decision = ReviewDecision.INCOMPLETE
    elif blocking:
        decision = ReviewDecision.FAIL
    else:
        decision = ReviewDecision.PASS
    return decision, findings, blocking, incomplete

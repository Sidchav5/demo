"""Markdown + JSON report rendering. Output is escaped: no @mentions or raw HTML."""

from __future__ import annotations

import re

from agent.schemas import ReviewReport, Severity, WorkerStatus

MARKER = "<!-- engineering-review-bot:summary -->"
ICON = {"PASS": "✅", "FAIL": "❌", "INCOMPLETE": "⚠️"}


def esc(text: str | None) -> str:
    t = str(text or "")
    t = t.replace("<", "&lt;").replace(">", "&gt;").replace("|", r"\|")
    t = re.sub(r"@(\w)", lambda m: "@\u200b" + m.group(1), t)  # neutralise @mentions
    return t.replace("\r", " ").replace("\n", " ")


def to_markdown(r: ReviewReport) -> str:
    out = [MARKER, f"## {ICON[r.decision.value]} Engineering Review: **{r.decision.value}**", ""]
    meta = [f"**Repository:** `{r.repo}`"]
    if r.pr_number:
        meta.append(f"**PR:** #{r.pr_number}")
    if r.head_sha:
        meta.append(f"**Reviewed commit:** `{r.head_sha[:12]}`")
    out += [" · ".join(meta), ""]
    counts = {s: sum(1 for f in r.findings if f.severity == s) for s in Severity}
    out.append("| Critical | High | Medium | Low |\n|---|---|---|---|\n" +
               f"| {counts[Severity.CRITICAL]} | {counts[Severity.HIGH]} | "
               f"{counts[Severity.MEDIUM]} | {counts[Severity.LOW]} |")
    out += ["", "### Worker status", "| Worker | Status | Findings | Duration | Note |",
            "|---|---|---|---|---|"]
    for w in r.workers:
        st = w.status.value + (" (SIMULATED)" if w.simulated else "")
        icon = "✅" if w.status == WorkerStatus.COMPLETE else "⚠️"
        out.append(f"| {w.worker} | {icon} {st} | {len(w.findings)} | {w.duration_ms} ms | "
                   f"{esc(w.message)[:160]} |")
    tests = next((w for w in r.workers if w.worker == "pytest"), None)
    if tests and tests.metrics:
        m = tests.metrics
        out += ["", f"**Tests:** {m.get('tests', '?')} run, {m.get('failures', 0)} failed, "
                f"{m.get('errors', 0)} errors · **Coverage:** {m.get('coverage_percent', 'n/a')}% "
                f"(threshold {m.get('coverage_threshold', 'n/a')}%)"]
    if r.blocking_reasons:
        out += ["", "### ⛔ Blocking reasons"] + [f"- {esc(b)}" for b in r.blocking_reasons]
    if r.incomplete_checks:
        out += ["", "### ⚠️ Incomplete checks (review cannot pass)"] + \
               [f"- {esc(c)}" for c in r.incomplete_checks]
    if r.findings:
        out += ["", "### Findings", "| Sev | Source | Location | Issue | Suggested fix |",
                "|---|---|---|---|---|"]
        for f in r.findings:
            src = f.source + (" 🤖 AI candidate" if f.verification.value == "AI_candidate" else "")
            if f.also_reported_by:
                src += f" (+{', '.join(f.also_reported_by)})"
            loc = f"`{f.file}:{f.line}`" if f.line else (f"`{f.file}`" if f.file else "-")
            block = " ⛔" if f.blocking else ""
            out.append(f"| {f.severity.value}{block} | {esc(src)} | {loc} | "
                       f"**{esc(f.rule_id)}** {esc(f.description)[:300]} | "
                       f"{esc(f.recommendation)[:250]} |")
    out += ["", "---",
            "- AI findings are **unverified candidates**; a maintainer may adjudicate false "
            "positives per `docs/SECURITY.md` (human adjudication).",
            "- **PASS means no policy blockers, not bug-free.** This bot never approves or merges; "
            "an independent human approval is still required.",
            f"- Review `{r.review_id}` · agent v{r.agent_version} · {r.generated_at}"]
    return "\n".join(out)

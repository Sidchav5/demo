"""Streamlit demonstration dashboard for the AI-Powered Code Review Framework.

Local demo interface only (GitHub remains the production interface). All results shown under
"results" come from the real workers / orchestrator / policy engine; expected outcomes from the
case catalog are shown separately and labelled as guidance.

Launch:  python -m streamlit run app.py --server.address 127.0.0.1
"""

from __future__ import annotations

import html
import json
import os

import pandas as pd
import requests
import streamlit as st

from agent import __version__
from agent.config import ROOT, load_env, load_policy
from agent.context import context_settings, refreshed_context, related_context
from agent.llm_worker import credential_labels, smoke_test
from agent.playground import (ALLOWED_TARGETS, APP_MODULES, load_cases, run_complete, run_llm_only,
                              run_static_only, run_suite, run_tests_only, trusted_fixture)
from agent.report import MARKER, to_markdown
from agent.schemas import ReviewReport, Severity, WorkerResult, WorkerStatus
from agent.tools import find_binary, python_module_available

load_env()
REPO = os.environ.get("GITHUB_REPOSITORY", "Sidchav5/demo")
GH = f"https://github.com/{REPO}"
SEV_COLOR = {"CRITICAL": "#b42318", "HIGH": "#d9480f", "MEDIUM": "#b08800", "LOW": "#1971c2"}
STATUS_ICON = {"COMPLETE": "🟢", "INCOMPLETE": "🟠", "ERROR": "🔴", "UNAVAILABLE": "⚫"}
DECISION_UI = {"PASS": ("✅ Passed automated review", "success"),
               "FAIL": ("⛔ Blocked", "error"),
               "INCOMPLETE": ("⚠️ Incomplete review (cannot pass)", "warning")}

st.set_page_config(page_title="AI Code Review Framework", page_icon="🛡️", layout="wide")
st.markdown("""
<style>
.block-container {padding-top: 1.6rem;}
.badge {display:inline-block;padding:2px 8px;border-radius:10px;color:#fff;font-size:0.78rem;font-weight:600;}
.card {border:1px solid rgba(128,128,128,.25);border-radius:10px;padding:14px 16px;margin-bottom:10px;}
.flow {font-family:monospace;font-size:.92rem;line-height:1.7;}
.muted {opacity:.7;font-size:.85rem;}
</style>""", unsafe_allow_html=True)


# ---------------------------------------------------------------- helpers
@st.cache_data(show_spinner=False)
def cases() -> list[dict]:
    return load_cases()


def badge(sev: str) -> str:
    return f'<span class="badge" style="background:{SEV_COLOR.get(sev, "#666")}">{html.escape(sev)}</span>'


def tools_status() -> dict[str, bool]:
    return {"Ruff": python_module_available("ruff"), "Bandit": python_module_available("bandit"),
            "Gitleaks": find_binary("gitleaks") is not None, "pip-audit": python_module_available("pip_audit"),
            "Pytest + pytest-cov": python_module_available("pytest") and python_module_available("pytest_cov"),
            "google-genai SDK": python_module_available("google.genai")}


def ss_init():
    defaults = {"case_id": cases()[0]["id"], "editor": cases()[0]["flawed"], "results": {},
                "report": None, "duration": None, "before": None, "after": None}
    for k, v in defaults.items():
        st.session_state.setdefault(k, v)


def current_case() -> dict:
    return next(c for c in cases() if c["id"] == st.session_state.case_id)


def on_case_change():
    c = current_case()
    st.session_state.editor = c["flawed"]
    st.session_state.results, st.session_state.report = {}, None


def set_code(kind: str):
    st.session_state.editor = current_case()[kind]


def worker_table(workers: list[WorkerResult]):
    rows = [{"Worker": w.worker, "Status": f"{STATUS_ICON.get(w.status.value, '')} {w.status.value}"
             + (" (SIMULATED)" if w.simulated else ""), "Findings": len(w.findings),
             "Duration (ms)": w.duration_ms, "Version/model": w.tool_version, "Message": w.message[:180]}
            for w in workers]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


def findings_df(findings) -> pd.DataFrame:
    return pd.DataFrame([{
        "Severity": f.severity.value, "Blocking": "⛔ yes" if f.blocking else "no", "Source": f.source,
        "Category": f.category, "Rule": f.rule_id, "File": f.file or "", "Line": f.line,
        "Issue": f.description, "Evidence": f.evidence, "Recommendation": f.recommendation,
        "Verification": f.verification.value, "Also reported by": ", ".join(f.also_reported_by)}
        for f in findings])


def show_findings(findings, key: str):
    if not findings:
        st.info("No findings reported by the workers that ran.")
        return
    df = findings_df(findings)
    c1, c2, c3, c4 = st.columns(4)
    sev = c1.multiselect("Severity", [s.value for s in Severity], key=f"{key}_sev")
    src = c2.multiselect("Source", sorted(df.Source.unique()), key=f"{key}_src")
    cat = c3.multiselect("Category", sorted(df.Category.unique()), key=f"{key}_cat")
    blk = c4.selectbox("Blocking", ["all", "blocking only", "non-blocking only"], key=f"{key}_blk")
    if sev:
        df = df[df.Severity.isin(sev)]
    if src:
        df = df[df.Source.isin(src)]
    if cat:
        df = df[df.Category.isin(cat)]
    if blk != "all":
        df = df[df.Blocking.str.startswith("⛔") == (blk == "blocking only")]
    st.dataframe(df, hide_index=True, width="stretch")


def worker_findings(w: WorkerResult | None, label: str):
    if w is None:
        st.caption(f"{label}: not run yet.")
        return
    icon = STATUS_ICON.get(w.status.value, "")
    sim = " · **SIMULATED**" if w.simulated else ""
    st.markdown(f"**{label}** — {icon} `{w.status.value}`{sim} · {w.duration_ms} ms "
                f"{'· ' + w.tool_version if w.tool_version else ''}")
    if w.message:
        st.caption(w.message)
    for f in w.findings:
        loc = f"{f.file}:{f.line}" if f.line else (f.file or "-")
        st.markdown(f'<div class="card">{badge(f.severity.value)} &nbsp;<b>{html.escape(f.rule_id)}</b> '
                    f'<code>{html.escape(loc)}</code> <span class="muted">({html.escape(f.verification.value)})</span>'
                    f'<br>{html.escape(f.description)}'
                    + (f'<br><span class="muted">Evidence: {html.escape(f.evidence[:300])}</span>'
                       if f.evidence else "")
                    + f'<br><b>Fix:</b> {html.escape(f.recommendation)}</div>', unsafe_allow_html=True)


def decision_panel(rep: ReviewReport, duration: float | None):
    text, kind = DECISION_UI[rep.decision.value]
    getattr(st, kind)(f"### {text}\nDecision computed by the deterministic policy engine "
                      f"(`agent.policy.evaluate`), not by the LLM.")
    counts = {s.value: sum(1 for f in rep.findings if f.severity == s) for s in Severity}
    blocking = sum(1 for f in rep.findings if f.blocking)
    req_ok = all(w.status == WorkerStatus.COMPLETE for w in rep.workers)
    m = st.columns(8)
    for i, s in enumerate(["CRITICAL", "HIGH", "MEDIUM", "LOW"]):
        m[i].metric(s.title(), counts[s])
    m[4].metric("Total findings", len(rep.findings))
    m[5].metric("Blocking", blocking)
    m[6].metric("Suggestions", len(rep.findings) - blocking)
    m[7].metric("Duration", f"{duration:.1f}s" if duration else "-")
    completeness = "all workers COMPLETE" if req_ok else "one or more workers did not complete"
    st.markdown(f"**Review completeness:** {completeness}")
    if rep.blocking_reasons:
        st.markdown("**Blocking reasons**\n" + "\n".join(f"- {r}" for r in rep.blocking_reasons))
    if rep.incomplete_checks:
        st.markdown("**Incomplete checks**\n" + "\n".join(f"- {r}" for r in rep.incomplete_checks))
    st.info("🔒 A local PASS is **not** a GitHub approval or permission to merge. Merging requires the "
            "required GitHub checks **and an independent human approval**. This tool cannot approve or merge.")


def finding_key(f) -> tuple:
    return (f.source, f.rule_id, (f.description or "")[:80])


# ---------------------------------------------------------------- page
ss_init()
cred_labels = credential_labels()
gem_key = bool(cred_labels)
model = os.environ.get("GEMINI_MODEL", "") or "gemini-3.5-flash-lite"
policy = load_policy()

with st.sidebar:
    st.markdown("## 🛡️ AI Code Review")
    st.markdown(f"**Repository:** [{REPO}]({GH})  \n**Agent:** v{__version__}  \n"
                "**Mode:** local demonstration (127.0.0.1)")
    st.markdown("---\n**Gemini**")
    st.markdown(f"- API key: {'✅ configured (hidden)' if gem_key else '❌ not configured'}\n"
                f"- Model: `{model}`\n- `.env` ALLOW_EXTERNAL_LLM: `{os.environ.get('ALLOW_EXTERNAL_LLM', 'false')}`")
    allow_llm = st.checkbox("Authorise sending this **synthetic** demo code to Gemini (free tier) for "
                            "this session's runs", value=False,
                            help="Secret detection + redaction still apply. Free-tier content may be used by Google.")
    if st.button("Gemini connectivity test", width="stretch"):
        with st.spinner("Calling Gemini with 'Reply with OK only.'"):
            ok, msg = smoke_test()
        (st.success if ok else st.error)(msg)
    st.markdown("---\n**Analysis tools**")
    for name, ok in tools_status().items():
        st.markdown(f"{'🟢' if ok else '⚫'} {name}")

st.title("AI-Powered Code Review Framework")
st.caption("Automated PR review: deterministic static/security analysis + automated tests + one Gemini "
           "contextual reviewer, combined by a deterministic policy engine. GitHub is the production UI.")

tab_over, tab_play, tab_cmp, tab_tests, tab_ctx, tab_gh, tab_fail, tab_cases = st.tabs(
    ["🏗️ Overview", "🧪 Review playground", "🔁 Before / after", "🧾 Test suite", "🗺️ Repo context",
     "🐙 GitHub integration", "🧯 Failure handling", "📚 Demo cases"])

# ---------------------------------------------------------------- overview
with tab_over:
    a, b = st.columns([3, 2])
    with a:
        st.subheader("Architecture")
        st.markdown("""<div class="card flow">
Code input / GitHub PR<br>
&nbsp;&nbsp;↓<br>
<b>Central orchestrator</b> (Python, deterministic — no LLM)<br>
&nbsp;&nbsp;↓ &nbsp;secret scan + redaction gate before any LLM call<br>
┌ <b>1. Static analysis &amp; security worker</b> — Ruff · Bandit · Gitleaks · pip-audit &nbsp;<i>(no LLM)</i><br>
├ <b>2. Testing &amp; coverage worker</b> — pytest · pytest-cov &nbsp;<i>(no LLM)</i><br>
└ <b>3. Gemini contextual reviewer</b> — <b>the only LLM component</b><br>
&nbsp;&nbsp;↓<br>
Finding aggregation (common schema, dedup, provenance)<br>
&nbsp;&nbsp;↓<br>
<b>Policy engine</b> (YAML severity policy → PASS / FAIL / INCOMPLETE)<br>
&nbsp;&nbsp;↓<br>
Review report (Markdown + JSON) → GitHub comment + required status check → human approval
</div>""", unsafe_allow_html=True)
    with b:
        st.subheader("Default policy (config/review_policy.yml)")
        sp = policy.get("severity_policy", {})
        st.markdown("\n".join(f"- {badge(s)} → **{sp.get(s, 'advisory')}**" for s in SEV_COLOR),
                    unsafe_allow_html=True)
        st.markdown(f"- Required workers: `{', '.join(policy.get('required_workers', []))}`\n"
                    "- Any required worker not COMPLETE ⇒ **INCOMPLETE** (never a pass)\n"
                    "- AI findings are **unverified candidates**; HIGH/CRITICAL block pending fix or "
                    "human adjudication\n"
                    f"- Coverage threshold: {policy.get('testing', {}).get('coverage_threshold')}%")
    st.subheader("What each component checks")
    c1, c2, c3 = st.columns(3)
    c1.markdown('<div class="card"><b>1 · Static &amp; security</b><br>Coding standards, unused code, syntax '
                '(Ruff) · insecure patterns e.g. SQL injection, shell=True (Bandit) · hardcoded credentials '
                '(Gitleaks) · vulnerable dependencies (pip-audit, audit only)</div>', unsafe_allow_html=True)
    c2.markdown('<div class="card"><b>2 · Tests &amp; coverage</b><br>Runs the existing test suite in a '
                'credential-scrubbed subprocess · failed test names · coverage vs threshold · timeouts. '
                'In GitHub: separate secretless read-only job.</div>', unsafe_allow_html=True)
    c3.markdown('<div class="card"><b>3 · Gemini reviewer</b><br>Business logic, authorization, concurrency, '
                'error handling, edge cases, maintainability, duplication, impact on callers, missing tests. '
                'Gets the project context (invariants INV-n) and related files (callers, tests, imports) from '
                'main. No tools, no execution, JSON validated with Pydantic.</div>',
                unsafe_allow_html=True)

# ---------------------------------------------------------------- playground
with tab_play:
    ids = [c["id"] for c in cases()]
    st.selectbox("Demonstration case", ids, key="case_id", on_change=on_case_change,
                 format_func=lambda i: next(f"{c['id'][:2]} · {c['title']}" for c in cases() if c["id"] == i))
    c = current_case()
    g1, g2 = st.columns([3, 2])
    with g2:
        st.markdown('<div class="card"><b>Demonstration guidance (expected — not a result)</b><br>'
                    f'{html.escape(c["description"])}<br><br>'
                    f'<b>Target file:</b> <code>{html.escape(c["target"])}</code><br>'
                    f'<b>Expected checker:</b> {html.escape(c["checker"])}<br>'
                    f'<b>Expected category:</b> {html.escape(str(c["category"]))}<br>'
                    f'<b>Expected severity:</b> {html.escape(str(c["severity"]))}<br>'
                    f'<b>Expected policy outcome:</b> {html.escape(c["outcome"])}<br><br>'
                    f'<b>Introduce:</b> {html.escape(c["introduce"])}<br><b>Fix:</b> {html.escape(c["fix"])}'
                    + (f'<br><br>⚠️ <b>SIMULATED</b> Gemini failure: {html.escape(c["simulate_llm"])}'
                       if c.get("simulate_llm") else "") + '</div>', unsafe_allow_html=True)
        b1, b2, b3 = st.columns(3)
        b1.button("Load flawed code", on_click=set_code, args=("flawed",), width="stretch")
        b2.button("Load corrected code", on_click=set_code, args=("corrected",), width="stretch")
        b3.button("Reset code", on_click=set_code, args=("flawed",), width="stretch")
    with g1:
        st.text_area(f"Editable synthetic code — `{c['target']}` (analysed in a temp workspace; "
                     "project files are never modified)", key="editor", height=430)
        trusted = trusted_fixture(c["target"], st.session_state.editor)
        st.caption(("🟢 Trusted fixture: tests may execute in an isolated temp copy." if trusted else
                    "🟠 Edited code: static analysis + Gemini only; tests will NOT execute (no sandbox).")
                   + f" Allowed targets: {', '.join(sorted(ALLOWED_TARGETS))}")

    code, target, sim = st.session_state.editor, c["target"], c.get("simulate_llm")
    r1, r2, r3, r4 = st.columns(4)
    if r1.button("Run static analysis", width="stretch"):
        with st.spinner("Ruff · Bandit · Gitleaks · pip-audit ..."):
            for w in run_static_only(target, code):
                st.session_state.results[w.worker] = w
    if r2.button("Run automated tests", width="stretch"):
        with st.spinner("pytest + coverage in isolated temp workspace ..."):
            st.session_state.results["pytest"] = run_tests_only(target, code)
    if r3.button("Run Gemini review", width="stretch"):
        with st.spinner("Gemini contextual review ..."):
            st.session_state.results["gemini"] = run_llm_only(target, code, allow_llm, sim)
    if r4.button("▶ Run complete review", type="primary", width="stretch"):
        with st.spinner("Orchestrator: static → secret gate → Gemini → policy ..."):
            rep, dur = run_complete(target, code, allow_llm, sim)
        st.session_state.report, st.session_state.duration = rep, dur
        st.session_state.results = {w.worker: w for w in rep.workers}
        snap = {"report": rep, "duration": dur, "case": c["id"]}
        if trusted_fixture(target, code) and code.strip() == c["flawed"].strip() and c["flawed"] != c["corrected"]:
            st.session_state.before = snap
        elif code.strip() == c["corrected"].strip():
            st.session_state.after = snap

    res = st.session_state.results
    if res:
        st.subheader("Worker results (actual execution)")
        w1, w2, w3 = st.tabs(["1 · Static analysis & security", "2 · Automated testing", "3 · Gemini AI review"])
        with w1:
            for name, label in [("ruff", "Ruff"), ("bandit", "Bandit"), ("gitleaks", "Credential scan (Gitleaks)"),
                                ("pip-audit", "Dependency scan (pip-audit)")]:
                worker_findings(res.get(name), label)
        with w2:
            t = res.get("pytest")
            if t is None:
                st.caption("Tests: not run yet.")
            else:
                m = t.metrics or {}
                total, failed = m.get("tests", 0), m.get("failures", 0) + m.get("errors", 0)
                k = st.columns(5)
                k[0].metric("Total", total)
                k[1].metric("Passed", total - failed - m.get("skipped", 0) if total else 0)
                k[2].metric("Failed", failed)
                k[3].metric("Coverage", f"{m['coverage_percent']}%" if "coverage_percent" in m else "n/a")
                k[4].metric("Duration", f"{t.duration_ms} ms")
                worker_findings(t, "pytest / pytest-cov")
        with w3:
            g = res.get("gemini")
            if g is not None and g.metrics:
                gm = g.metrics
                q = st.columns(5)
                q[0].metric("Credentials configured", gm.get("credentials_configured", "-"))
                q[1].metric("Active credential", gm.get("active_credential", "-"))
                q[2].metric("Attempts / retries", f"{gm.get('attempts', '-')} / {gm.get('retries', 0)}")
                avail = gm.get("api_available")
                q[3].metric("API availability", "n/a" if avail is None else ("available" if avail else "unavailable"))
                q[4].metric("Review", g.status.value)
                if gm.get("credential_failures"):
                    st.caption("Rejected credentials: " + "; ".join(gm["credential_failures"]))
            worker_findings(g, f"Gemini ({model})")
            if g and g.findings:
                st.caption("Grouped by category: " + ", ".join(
                    f"{cat}: {sum(1 for f in g.findings if f.category == cat)}"
                    for cat in sorted({f.category for f in g.findings})))

    rep = st.session_state.report
    if rep:
        st.subheader("Unified review result")
        decision_panel(rep, st.session_state.duration)
        st.markdown("**Worker execution status**")
        worker_table(rep.workers)
        st.markdown("**Findings (normalised schema, deduplicated)**")
        show_findings(rep.findings, "play")
        d1, d2 = st.columns(2)
        d1.download_button("⬇ JSON review report", rep.model_dump_json(indent=2),
                           file_name=f"review_{rep.review_id}.json", mime="application/json",
                           width="stretch")
        d2.download_button("⬇ Markdown review report", to_markdown(rep),
                           file_name=f"review_{rep.review_id}.md", mime="text/markdown", width="stretch")
        with st.expander("Markdown report preview (exactly what GitHub receives)"):
            st.markdown(to_markdown(rep).replace(MARKER, ""))

# ---------------------------------------------------------------- before / after
with tab_cmp:
    st.markdown("Run **Load flawed code → Run complete review**, then **Load corrected code → Run complete "
                "review** in the playground. Both results are real executions stored in session state.")
    bfr, aft = st.session_state.before, st.session_state.after
    if not (bfr and aft):
        st.info(f"Before: {'✅ ' + bfr['case'] if bfr else '— not captured'} · "
                f"After: {'✅ ' + aft['case'] if aft else '— not captured'}")
    else:
        if bfr["case"] != aft["case"]:
            st.warning(f"Comparing different cases ({bfr['case']} vs {aft['case']}).")
        rb, ra = bfr["report"], aft["report"]
        x, y = st.columns(2)
        for col, label, snap in [(x, "Before correction", bfr), (y, "After correction", aft)]:
            r = snap["report"]
            t = next((w for w in r.workers if w.worker == "pytest"), None)
            m = (t.metrics if t else {}) or {}
            col.markdown(f"#### {label}\n**Policy outcome:** {DECISION_UI[r.decision.value][0]}  \n"
                         f"**Findings:** {len(r.findings)} ({sum(f.blocking for f in r.findings)} blocking)  \n"
                         f"**Tests:** {m.get('tests', 'n/a')} run, {m.get('failures', 'n/a')} failed, "
                         f"coverage {m.get('coverage_percent', 'n/a')}%")
        kb, ka = {finding_key(f): f for f in rb.findings}, {finding_key(f): f for f in ra.findings}
        st.markdown(f"**✅ Resolved:** {len(set(kb) - set(ka))} · **⏳ Remaining:** {len(set(kb) & set(ka))} · "
                    f"**🆕 New:** {len(set(ka) - set(kb))}")
        r1, r2, r3 = st.tabs(["Resolved", "Remaining", "New after correction"])
        with r1:
            show_findings([kb[k] for k in kb if k not in ka], "res")
        with r2:
            show_findings([ka[k] for k in ka if k in kb], "rem")
        with r3:
            show_findings([ka[k] for k in ka if k not in kb], "new")
        if ra.decision.value == "PASS":
            st.info("Automated checks pass — an independent human approval is still required before merge.")

# ---------------------------------------------------------------- github
with tab_gh:
    st.subheader("GitHub is the production interface")
    l1, l2, l3, l4 = st.columns(4)
    l1.link_button("Repository", GH, width="stretch")
    l2.link_button("Actions", f"{GH}/actions", width="stretch")
    l3.link_button("Pull requests", f"{GH}/pulls?q=is%3Apr", width="stretch")
    l4.link_button("Branch protection", f"{GH}/settings/branches", width="stretch")
    st.markdown("""<div class="card flow">
Developer writes code → commit &amp; push feature branch → create PR to <b>main</b><br>
→ <b>engineering-tests</b> (secretless, read-only runner) runs tests + coverage gate<br>
→ <b>engineering-review</b> (workflow_run, trusted main-branch code; PR files read as data) runs workers + Gemini<br>
→ findings published: one summary comment (updated in place) + inline comments + commit status on the head SHA<br>
→ quality gate evaluated by branch protection (required checks)<br>
→ developer corrects code and pushes → <b>automatic re-review</b> of the new head SHA<br>
→ <b>independent human approval</b> → authorised maintainer merges (the agent never approves or merges)
</div>""", unsafe_allow_html=True)
    st.markdown("**Fetch the latest bot review for a PR** (public read-only GitHub API, no token; "
                "anonymous requests are rate-limited to 60/hour)")
    p1, p2 = st.columns([1, 4])
    pr_no = p1.number_input("PR number", min_value=1, value=1, step=1)
    if p2.button("Fetch from GitHub"):
        try:
            api = f"https://api.github.com/repos/{REPO}"
            pr = requests.get(f"{api}/pulls/{int(pr_no)}", timeout=15).json()
            if "head" not in pr:
                st.error(f"GitHub API: {pr.get('message', 'unexpected response')}")
            else:
                sha = pr["head"]["sha"]
                stat = requests.get(f"{api}/commits/{sha}/status", timeout=15).json()
                st.markdown(f"**{html.escape(pr['title'])}** · state `{pr['state']}` · merged `{pr.get('merged')}` "
                            f"· head `{sha[:7]}` · [open PR]({pr['html_url']})")
                for s_ in stat.get("statuses", []):
                    st.markdown(f"- status **{s_['context']}**: `{s_['state']}` — {s_.get('description') or ''}")
                comments = requests.get(f"{api}/issues/{int(pr_no)}/comments", timeout=15).json()
                bot = [cm for cm in comments if isinstance(cm, dict) and MARKER in (cm.get("body") or "")]
                if bot:
                    with st.container(border=True):
                        st.markdown(bot[-1]["body"].replace(MARKER, ""))
                else:
                    st.info("No bot summary comment found on this PR.")
        except requests.RequestException as exc:
            st.error(f"GitHub unreachable: {type(exc).__name__}")

# ---------------------------------------------------------------- failure handling
with tab_fail:
    st.markdown("Each scenario runs the **real pipeline** on the correct baseline wallet with one injected "
                "fault. Injected faults are labelled **SIMULATED**; completed worker results are preserved; "
                "an incomplete mandatory review is never shown as successful.")
    base = next(cc for cc in cases() if cc["id"] == "12_corrected_baseline")
    scen = {
        "Gemini API unavailable (SIMULATED 503 outage, bounded retries)": dict(simulate="outage"),
        "Gemini quota exhausted (SIMULATED 429)": dict(simulate="rate_limit"),
        "Invalid structured LLM response (SIMULATED malformed JSON)": dict(simulate="invalid_json"),
        "Scanner unavailable (SIMULATED: Gitleaks binary missing)": dict(force="gitleaks"),
        "Test execution failure (SIMULATED runner crash)": dict(force="pytest"),
        "Gemini not authorised (REAL data-policy gate: checkbox off)": dict(no_llm=True),
    }
    choice = st.radio("Scenario", list(scen))
    if st.button("Run failure scenario", type="primary"):
        opt = scen[choice]
        with st.spinner("Running pipeline with injected fault ..."):
            rep_f, dur_f = run_complete(base["target"], base["flawed"],
                                        allow_llm=False if opt.get("no_llm") else (allow_llm or "simulate" in opt),
                                        simulate=opt.get("simulate"), force_unavailable=opt.get("force"))
        decision_panel(rep_f, dur_f)
        worker_table(rep_f.workers)
        st.markdown("**Recovery:** re-run the review (GitHub: *Re-run jobs* or push a commit). If an outage "
                    "persists, a designated maintainer performs a manual review and records SHA, reason, "
                    "evidence and expiry (docs/FAILURE_HANDLING.md). Deterministic security checks and tests "
                    "remain mandatory; there is no silent bypass.")

# ---------------------------------------------------------------- test suite
with tab_tests:
    st.markdown("The repository's own test suite for `demo_app` (trusted, unmodified code). The same per-file "
                "table appears on GitHub in every PR's **engineering-tests** job summary. To add tests for a new "
                "module `demo_app/<name>.py`, create `demo_app/tests/test_<name>.py`; it is picked up automatically.")
    mods = sorted(p.name for p in (ROOT / "demo_app").glob("*.py") if p.name != "__init__.py")
    tfiles = sorted(p.name for p in (ROOT / "demo_app" / "tests").glob("test_*.py"))
    st.dataframe(pd.DataFrame([{"module": f"demo_app/{m}",
                                "test file": f"demo_app/tests/test_{m}" if f"test_{m}" in tfiles else "❌ missing"}
                               for m in mods]), hide_index=True, width="stretch")
    if st.button("Run test suite", type="primary", key="run_suite"):
        with st.spinner("Running pytest with coverage ..."):
            st.session_state["suite"] = run_suite()
    suite = st.session_state.get("suite")
    if suite:
        m = suite.metrics
        failed = m.get("failures", 0) + m.get("errors", 0)
        k1, k2, k3 = st.columns(3)
        k1.metric("Tests passed", f"{m.get('tests', 0) - failed}/{m.get('tests', 0)}")
        k2.metric("Coverage", f"{m.get('coverage_percent', 0)}%", help=f"gate {m.get('coverage_threshold')}%")
        k3.metric("Status", suite.status.value)
        st.markdown("**Results by test file**")
        st.dataframe(pd.DataFrame([{k: r[k] for k in ("file", "tests", "passed", "failed", "skipped")}
                                   for r in m.get("per_file", [])]), hide_index=True, width="stretch")
        for r in m.get("per_file", []):
            for x in r["failures"]:
                st.error(f"{r['file']}::{x['test']} — {x['message'][:200]}")
        st.markdown("**Coverage by module**")
        st.dataframe(pd.DataFrame(m.get("coverage_by_file", [])), hide_index=True, width="stretch")

# ---------------------------------------------------------------- repo context
with tab_ctx:
    ctx_cfg = context_settings(policy)
    st.markdown(f"What Gemini knows about the system besides the diff. `{ctx_cfg['file']}` is read from the "
                "**protected main branch** in CI, so a PR cannot change the rules it is judged by. Its module map "
                "is generated from the code (`python scripts/update_context.py`); a PR that adds public API "
                "without describing it gets a LOW `context_drift` finding, and CI checks the file weekly.")
    cur, fresh = refreshed_context(ROOT, policy)
    if cur.replace("\r\n", "\n") == fresh.replace("\r\n", "\n"):
        st.success("Module map is up to date with the code.")
    else:
        st.warning("Module map is out of date: run `python scripts/update_context.py`.")
    rel_target = st.selectbox("Show related files sent to Gemini when this file changes", APP_MODULES)
    rel, rel_m = related_context({rel_target: (ROOT / rel_target).read_text(encoding="utf-8")}, policy)
    st.dataframe(pd.DataFrame([{"file": p, "relation": why, "sent as": "outline" if p in rel_m["related_outlined"]
                                else "full file", "chars": len(t)} for p, (why, t) in rel.items()]),
                 hide_index=True, width="stretch")
    with st.expander("Context file", expanded=False):
        st.markdown(cur)

# ---------------------------------------------------------------- catalog
with tab_cases:
    st.markdown("Fixtures live in `demo_cases/<id>/` as non-executable `.txt` files (excluded from scans/tests).")
    st.dataframe(pd.DataFrame([{k: cc[k] for k in ("id", "title", "target", "checker", "category",
                                                    "severity", "outcome")} for cc in cases()]),
                 hide_index=True, width="stretch")
    sel = st.selectbox("Show snippets", [cc["id"] for cc in cases()], key="cat_sel")
    cc = next(x for x in cases() if x["id"] == sel)
    s1, s2 = st.columns(2)
    s1.markdown("**Flawed**")
    s1.code(cc["flawed"], language="python" if cc["target"].endswith(".py") else "text")
    s2.markdown("**Corrected**")
    s2.code(cc["corrected"], language="python" if cc["target"].endswith(".py") else "text")

st.caption(f"Local demo interface · bound to 127.0.0.1 · API keys never displayed · {json.dumps(REPO)}")

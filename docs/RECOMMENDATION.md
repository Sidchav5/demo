# Assignment B — Recommendation (two-page brief)

## Page 1 — Problem, architecture, workflow
**Problem.** Manual PR review is slow and inconsistent; security and test gaps reach `main`. We need automatic,
explainable review on every PR with enforceable quality gates — without letting an AI approve code.

**Architecture.** A deterministic Python orchestrator on GitHub Actions coordinates three components:
1. **Static & security worker** (no LLM): Ruff, Bandit, Gitleaks, pip-audit.
2. **Testing & coverage worker** (no LLM): pytest + coverage gate in a secretless, read-only job.
3. **Gemini contextual reviewer** (only LLM): logic, authorization, concurrency, error handling, edge cases,
   maintainability, duplication, impact, missing tests — returns schema-validated JSON "AI candidates".
A deterministic **policy engine** (YAML) merges findings, deduplicates, applies severity rules and completeness.

**Workflow.** PR opened/updated → tests job → trusted reviewer (main-branch code; PR files as data) → secret gate →
Gemini → policy → one updated PR comment + inline comments + `engineering-review` status on the head SHA → branch
protection requires both checks and an independent human approval → maintainer merges. New commits re-trigger review.

**Static analysis vs AI reasoning.** Deterministic tools give reproducible, verifiable findings and own the gate for
known patterns; the LLM adds context (business rules, authorization intent, races) but is non-deterministic, so its
findings are candidates and never decide merge eligibility on their own.

**Severity.** CRITICAL (exploitable/secret/data loss) and HIGH (likely bug, auth, failing tests) block; MEDIUM is a
review recommendation; LOW a suggestion. Incomplete mandatory review blocks. PASS = no policy blockers, not bug-free.

## Page 2 — Governance, security, failures, build/buy, roadmap
**Merge governance.** Required checks `engineering-review` + `engineering-tests`; ≥1 independent approval; stale
approvals dismissed; no force-push/deletion/bypass; CODEOWNERS on reviewer code and policy. The agent posts only
COMMENT reviews and statuses — it cannot approve, merge or deploy. AI false positives: documented human adjudication.

**Data security.** LLM opt-in + repository allowlist; secret detected ⇒ no LLM call; redaction of all outbound text;
untrusted-data prompt framing; no LLM tools; schema validation; least-privilege tokens; pinned actions; localhost-only
dashboard. Free-tier Gemini only for synthetic code; production requires an approved enterprise provider.

**Failure handling.** Bounded retries (2) and timeouts; quota/outage/invalid output ⇒ INCOMPLETE; scanner missing ⇒
INCOMPLETE; stale results discarded by SHA; reviewer crash ⇒ status `error`; manual fallback recorded per SHA.

**Build vs buy.** Copilot code review, CodeRabbit, Qodo/PR-Agent and SonarQube each cover part of the need; none by
itself combines a fail-closed deterministic gate, an LLM data gate and a policy we control. Recommendation: keep the
thin orchestrator as the gate; pilot a commercial AI reviewer behind it before investing further (docs/BUILD_VS_BUY.md).

**Roadmap.** MVP (done) → pilot: enterprise LLM, GitHub App, audit store, exception workflow, JS/TS → production:
staged rollout, SLAs, monitoring, false-positive tracking (docs/IMPLEMENTATION_ROADMAP.md).

**Evidence.** Live PR #1 on Sidchav5/demo: FAIL (2 CRITICAL Gemini candidates, failing tests, Ruff) → corrected commit
→ automatic re-review PASS. 47 automated agent tests. Assignment A (SOP) is out of implementation scope except the
GitHub controls B needs (PR template, CODEOWNERS, branch protection guide).

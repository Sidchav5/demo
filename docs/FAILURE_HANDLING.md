# Failure handling (N04, N05, X05)

Principle: **a mandatory component that did not complete makes the review INCOMPLETE, which can never pass.**
Completed results are preserved and published with the failure reason and recovery steps.

| Scenario | Detection | Result | Verified |
|---|---|---|---|
| Gemini unavailable (5xx/timeout) | `TransientLLMError` | 2 retries, backoff 2 s/6 s → INCOMPLETE | SIMULATED (`--simulate-llm outage`, dashboard) + unit tests |
| Gemini quota (429) | code 429 | bounded retries → INCOMPLETE "quota/rate limit exhausted" | SIMULATED + unit test |
| Invalid structured response | Pydantic `ValidationError` | one repair attempt → INCOMPLETE | SIMULATED + unit test |
| Auth error (403/404) | non-transient API error | ERROR | **REAL**: `gemini-2.5-flash` → 404 during model selection |
| Gemini not authorised / no key | data gate | INCOMPLETE / UNAVAILABLE | **REAL**: first PR run (variable missing) → INCOMPLETE, check failed |
| Scanner unavailable | binary/module missing | UNAVAILABLE → INCOMPLETE | unit test + SIMULATED in dashboard |
| Scanner crashed | unexpected exit code / bad JSON | ERROR (never "0 findings") | unit test |
| Test timeout | subprocess timeout | ERROR | unit test (3 s timeout) |
| Secret in change | Gitleaks | Gemini skipped → INCOMPLETE + CRITICAL | **REAL** (case 03) |
| No changed Python files | empty input | workers COMPLETE with "no python files" | unit/logic |
| Oversized PR | >25 .py files or >2000 changed lines; prompt > 60k chars | INCOMPLETE, "split PR / manual review" | unit test (prompt size) |
| Truncated GitHub patch | patch missing | INCOMPLETE note | logic |
| Stale review (new commit) | `--expected-sha` + head re-check before publish; concurrency cancel | result discarded, old SHA marked error | unit tests |
| Reviewer crash | no `reports/.published` marker | workflow step sets status `error` | logic (workflow step) |
| Draft PR / missing check | required check absent | merge blocked by branch protection | GitHub behaviour |

## Gemini credential failover
Keys: `GEMINI_API_KEY` (Primary), `GEMINI_API_KEY_2` (Fallback 2), `GEMINI_API_KEY_3` (Fallback 3); empty or
duplicate values are ignored. Only labels are ever logged, reported or displayed.

| Error | Classification | Behaviour |
|---|---|---|
| 401/403, `API_KEY_INVALID`, "API key not valid/expired" | credential-specific | move to next credential (no delay); all rejected ⇒ INCOMPLETE |
| 429 `RESOURCE_EXHAUSTED` | shared quota | retry **same** credential, honour Retry-After / RetryInfo (≤ 30 s budget), max 2 retries ⇒ INCOMPLETE. **Never rotates** keys to evade project quota |
| 5xx, timeouts, connection errors | transient | retry same credential with backoff 2 s / 6 s, max 2 ⇒ INCOMPLETE |
| 400 invalid request, 404 unsupported model, other | permanent | stop immediately ⇒ ERROR, no retries, no fallback |
| invalid JSON / schema | output | one repair attempt ⇒ INCOMPLETE |
A valid response stops all further calls. Metrics recorded: `credentials_configured`, `active_credential`,
`attempts`, `retries`, `credential_failures` (labels + reason), `api_available`.
**Verified live (2026-12-07):** all 3 keys pass the smoke test; with a deliberately invalid primary the real API
returned `400 INVALID_ARGUMENT` → failover to Fallback 2 → COMPLETE (CRITICAL authorization finding, line 58).

## Recovery and manual fallback
1. Re-run: Actions → engineering-review → *Re-run jobs*, or *Run workflow* with the PR number, or push a commit.
2. Persistent outage: a designated maintainer/security reviewer performs a manual review and records in the PR:
   head SHA, reason, evidence, decision, expiry, approver. Tests and deterministic security checks remain mandatory.
3. No silent bypass: the `engineering-review` status stays failed/error; merging would require an audited admin
   bypass, which the recommended branch protection disables.

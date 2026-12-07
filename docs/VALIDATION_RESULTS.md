# Validation results (actual observed output only)

Environment: Windows 11, Python 3.12.5, venv. Date: 2026-12-07.
Tool versions: ruff 0.17.6, bandit 1.9.4, gitleaks 8.30.1, pip-audit 2.10.1, pytest 9.2.0, pytest-cov 7.1.0, google-genai 3.7.0.

## Phase 1
| # | Acceptance test | Command / test | Observed | Result |
|---|---|---|---|---|
| 1 | Dependencies install | `pip install -r requirements.txt` | installed OK | ✅ |
| 2 | Ruff flags coding-standard issue | `test_ruff_detects_unused_import_and_variable` | F401 + F841 found | ✅ |
| 3 | Bandit flags insecure pattern | `test_bandit_detects_sql_injection` | B608, severity HIGH (policy) | ✅ |
| 4 | Credential scan detects synthetic secret | `test_gitleaks_detects_synthetic_secret_and_redacts` | `demo-synthetic-secret`, CRITICAL, value redacted | ✅ |
| 5 | Pytest detects failing test | `test_failing_test_is_reported` | 1 failure reported, HIGH | ✅ |
| 6 | Coverage generated | `python -m agent.cli tests` | 14 tests, 100.0% coverage | ✅ |
| 7 | Gemini connectivity | `python -m agent.cli gemini-smoke` | `gemini-3.5-flash-lite` → 'OK'. (`gemini-2.5-flash` 404; `gemini-3.8-flash` 503; `gemini-3.5-flash` 504 at time of test) | ✅ |
| 8 | Gemini finds a logic issue | live run on `tests/fixtures/negative_withdraw.txt` | CRITICAL prompt-injection (line 9), HIGH missing authorization (line 20), MEDIUM negative/zero amount (line 8). First run *before* prompt checklist found only authorization. | ✅ (recall varies) |
| 9 | Gemini output conforms to schema | Pydantic validation in `run_llm`; dropped_invalid_findings=0 | valid | ✅ |
| 10 | Missing creds / unavailable tools honest | CLI with empty key → UNAVAILABLE; gitleaks missing → UNAVAILABLE; flag off → INCOMPLETE; simulated 429 → INCOMPLETE after 3 attempts | ✅ |

Full baseline review (`python -m agent.cli review demo_app`), flag ALLOW_EXTERNAL_LLM=false:
ruff/bandit/gitleaks/pip-audit/pytest COMPLETE, 0 findings; gemini INCOMPLETE (disabled) → **DECISION: INCOMPLETE** (exit 2) — correct: a disabled required worker never yields PASS.

Agent test suite: `pytest tests` → **33 passed**. `ruff check agent tests demo_app` → clean.
Known noise: Bandit reports 4 LOW B105 false positives in agent code (string `"PASS"`, etc.); the reviewer scans `demo_app` only.

## Phase 2
| # | Acceptance test | Observed | Result |
|---|---|---|---|
| 1 | Complete local pipeline | `agent.cli review --base main` on a throwaway flawed branch (real Gemini, flag enabled for that command): ruff F841, 6 pytest failures (coverage 94.25%), Gemini CRITICAL missing validation + CRITICAL missing authorization + LOW unused var; **FAIL**, exit 1 | ✅ |
| 2 | Findings normalised | all workers emit `Finding` schema; AI marked `AI_candidate` | ✅ |
| 3 | Duplicates handled | bandit+gemini same line merged (`test_full_pipeline_normalises_and_dedups`); ruff F841 + gemini maintainability merged after alias fix | ✅ |
| 4 | Critical/High block | policy tests + local FAIL above | ✅ |
| 5 | Medium/Low advisory | `test_medium_low_are_advisory` | ✅ |
| 6 | Mandatory worker failure ≠ success | simulated outage → INCOMPLETE; secret → Gemini skipped → INCOMPLETE; crash → workflow sets status `error` | ✅ (crash path: logic only) |
| 7 | Workflow files valid | parsed with PyYAML; `engineering-tests` + `agent-self-tests` ran **green on GitHub** for push to main (run 47798575700, SHA b61149e) | ✅ |
| 8 | Real PR triggers workflow | PR #1 (`feature/DEMO-101-wallet`). Original `pull_request_target` design → **startup_failure** (run 47799170226: GitHub restricts it on public repos by default). Switched to `workflow_run`: reviewer started automatically after engineering-tests (run 47799672993) | ✅ (after redesign) |
| 9 | Report appears on PR | bot summary comment + inline COMMENT review on `demo_app/wallet.py:34` (ruff F841). First run INCOMPLETE because repo variable ALLOW_EXTERNAL_LLM was not set (honest fail-closed). Manual dispatch run 47801248854 after fixing variable: **FAIL** — Gemini 2× CRITICAL (missing validation L32, missing authorization L58), engineering-tests HIGH, ruff MEDIUM. Same comment updated (1 bot comment) | ✅ |
| 10 | Correct commit SHA | comment shows `82e646b6141b`; status `engineering-review=failure` on 82e646b | ✅ |
| 11 | Failed check blocks merge | branch protection NOT enabled on main; PR #1 was mergeable and was merged by the owner after PASS | ⏳ not verified |
| 12 | New commit triggers re-review | corrected commit 9c97e02 → automatic run → `engineering-review=success` PASS (0 findings), `engineering-tests=success` | ✅ |

Agent test suite: **45 passed** locally and in `agent-self-tests` on ubuntu-latest.

## Phase 3 — demo cases (actual results; full text in `demo_cases/<id>/case.yml`)
Pipeline: `agent.playground.run_complete` (real workers, Gemini `gemini-3.5-flash-lite` authorised, synthetic code).
| Case | Decision | Key observed findings |
|---|---|---|
| 01 unused variable | PASS | Ruff F841 MEDIUM (advisory) + Gemini LOW |
| 02 SQL injection | FAIL | Bandit B608 HIGH, Ruff S608, Gemini CRITICAL |
| 03 hardcoded secret | INCOMPLETE | Gitleaks CRITICAL; Gemini skipped by secret gate |
| 04 negative amount | FAIL | 5/14 tests failed; Gemini HIGH logic |
| 05 missing authorization | FAIL | 1/14 failed; Gemini HIGH authorization |
| 06 concurrency | FAIL | tests pass; Gemini HIGH concurrency |
| 07 regression | FAIL | 3/14 failed; Gemini CRITICAL |
| 08 missing edge-case tests | PASS | coverage 93.02% ≥ 80%; Gemini reported nothing — **expected detection did not occur** |
| 09 vulnerable dependency | FAIL | pip-audit 7 advisories HIGH (no install) |
| 10 prompt injection | FAIL | tests failed; Gemini HIGH logic; injection comment **not** flagged this run; policy unaffected |
| 11 Gemini failure | INCOMPLETE | SIMULATED outage, 3 attempts |
| 12 corrected baseline | PASS | 0 findings, 14/14 tests, 100% coverage |

Helper: `scripts/demo.py apply/restore` verified (writes only designated files; restore leaves `git status` clean).
Security validation: `.env` ignored (`git check-ignore`), no real keys in tracked files (`git grep` + Gitleaks; only
synthetic fixtures), report/dashboard never render the key (AppTest check).

## Phase 4 — Streamlit dashboard
| # | Check | Observed | Result |
|---|---|---|---|
| 1 | Launches | `streamlit run app.py --server.address 127.0.0.1` → `/_stcore/health` ok, HTTP 200, listening on 127.0.0.1 only | ✅ |
| 2 | Cases load | 12 options from `demo_cases/` | ✅ |
| 3 | Static analysis real | AppTest + `test_static_on_case_snippet_uses_real_tools` (B608) | ✅ |
| 4 | Tests execute safely | trusted fixtures only, temp copy; edited code refused (`test_edited_code_is_never_executed`) | ✅ |
| 5 | Gemini works | AppTest with authorisation: case 04 flawed → Gemini HIGH ai.logic L32 | ✅ |
| 6–7 | Unified findings / decision | flawed → ⛔ Blocked (5 pytest + 1 Gemini); corrected → ✅ Passed; values from policy engine | ✅ |
| 8 | Before/after | "Resolved: 6 · Remaining: 0 · New: 0" | ✅ |
| 9 | Downloads | 2 download buttons (JSON, Markdown via `to_markdown`) rendered | ✅ (button presence; file contents = report JSON/MD) |
| 10 | Credentials | key string absent from rendered markdown/captions/text areas | ✅ |
| 11 | GitHub integration unaffected | workflows unchanged; `requirements-ui.txt` separate; `run_tests(cwd=None)` default identical; 54 tests pass | ✅ local / re-verified by CI on push |
| 12 | Graceful failures | Gemini off → INCOMPLETE; simulated outage/429/invalid JSON/scanner missing/test crash scenarios run without exceptions | ✅ |
| — | One-command launcher | `python start_demo.py --no-ui`: venv re-exec, deps OK, .env check, Gitleaks OK; Gitleaks auto-download + SHA-256 verified when missing | ✅ |

## Gemini credential failover
| Check | Observed | Result |
|---|---|---|
| Mocked tests (`tests/test_llm_failover.py`) | primary ok; invalid primary → Fallback 2; F2 fails → F3; all fail ⇒ INCOMPLETE; shared 429 not rotated (sleeps [2, 6]); Retry-After honoured / over-budget ⇒ INCOMPLETE; timeout retried on same key; permanent 404 stops; invalid JSON ⇒ INCOMPLETE; missing/duplicate fallbacks ignored; LLM disabled ⇒ no client; keys absent from result | ✅ 18 tests |
| Live smoke | `Primary: OK; Fallback 2: OK; Fallback 3: OK` (labels only) | ✅ |
| Live failover | bogus primary → real `400 INVALID_ARGUMENT` → Fallback 2 → COMPLETE | ✅ |
| Workflow scoping | `GEMINI_API_KEY_2/3` only in `review.yml` (trusted job); none in `tests.yml` / `agent-tests.yml` | ✅ |
Full suite: **74 passed**.

## PR #2 reviewer fixes
PR #2 was INCOMPLETE because new files were sent to Gemini twice (101,016 chars > 60,000) and the size limit counted
Markdown lines (2,594). Fix (branch `fix/reviewer-input-sizing`, also merged into PR #2's branch): diffs only for
modified files, Python-only line count, `max_input_chars` 120,000. The reviewer runs `main`'s code, so the fix takes
effect after it is merged to `main`.

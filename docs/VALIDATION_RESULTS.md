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

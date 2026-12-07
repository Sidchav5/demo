# skills.md — AI assistance and human verification log

## How AI was used
| Area | AI role (Claude Code, development only) | Human verification |
|---|---|---|
| Architecture | Drafted module split (3 workers + deterministic orchestrator/policy) from `Pland.md` | Reviewed against `FR_NFR.md` |
| Code | Wrote `agent/*`, `demo_app/*`, tests | All behaviour verified by running real tools / tests (see `docs/VALIDATION_RESULTS.md`) |
| Gemini prompt | Drafted system prompt + checklist | Verified on real API with synthetic code only |
| Docs | Drafted | Owner reviews before submission |

Runtime LLM: **Gemini** (`gemini-3.5-flash-lite`, free tier) is the only model the *product* uses.
Claude is the development assistant and is not part of the runtime.

## Engineering skills demonstrated
- Deterministic static analysis integration (Ruff, Bandit, Gitleaks, pip-audit) with honest tool status
  (COMPLETE / ERROR / UNAVAILABLE / INCOMPLETE).
- Test orchestration (pytest + pytest-cov, junit/coverage parsing, timeouts, credential-scrubbed env).
- Safe LLM integration: opt-in flag, repo allowlist, secret gate + redaction, untrusted-data prompt framing,
  Pydantic-validated JSON, file/line anchoring, bounded retries, one repair attempt, no tools/execution.
- Deterministic policy engine: severity → block/advisory, required-worker completeness, deduplication.

## Lessons recorded during build
- `gemini-2.5-flash` was listed by `models.list` but returned 404 for this key → model is verified by a live
  smoke test, never assumed.
- The first real Gemini run missed the negative-amount bug; adding a generic per-function review checklist
  made it detect it. LLM recall is not guaranteed → pytest remains the authoritative check for that case.
- Bandit crashed on Windows cp1252 consoles with non-ASCII output → child processes forced to UTF-8.

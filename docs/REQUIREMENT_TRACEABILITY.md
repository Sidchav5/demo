# Requirement traceability (living document)

Status legend: ✅ implemented & verified locally · 🟡 implemented, not externally verified · 🔜 planned (phase) · 📄 design/doc only

| ID | Requirement | Implementation | Evidence | Status |
|---|---|---|---|---|
| B01 | Trigger on PR opened/updated | `review.yml` (pull_request_target) + `tests.yml` (pull_request): opened/reopened/synchronize/ready_for_review | push-to-main run green; PR run: see VALIDATION_RESULTS | 🟡 pending PR verification |
| B02 | Analyze code changes | `diff.py` (git + PR patch parsing), `github_client.pull_files` (paginated), changed-line filtering | `test_added_lines_parser`, `test_unchanged_lines_are_filtered`, local `--base main` run | ✅ local / 🟡 PR |
| B03 | Standards / quality / maintainability | `static_worker.run_ruff`, Gemini maintainability category | `test_ruff_detects_unused_import_and_variable` | ✅ |
| B04 | Bugs / logic errors | `llm_worker.run_llm` | live Gemini run (VALIDATION_RESULTS §3) | ✅ |
| B05 | Security + hardcoded credentials | `run_bandit`, `run_gitleaks`, `redaction.py` | bandit B608 + gitleaks tests | ✅ |
| B06 | Performance / error handling / duplication | Gemini prompt categories | prompt; not guaranteed exhaustive | 🟡 |
| B07 | Dependency risks | `run_pip_audit` (no install, `--no-deps --disable-pip`) | baseline COMPLETE; vuln fixture Phase 3 | 🟡 |
| B08 | Impact on existing functionality | pytest regression + Gemini "impact" category | `test_failing_test_is_reported` | ✅ |
| B09 | Missing tests / coverage | `test_worker` coverage threshold + Gemini missing_tests | coverage 100% baseline | ✅ |
| B10 | Static vs AI distinction | `Finding.verification` deterministic / AI_candidate | report + tests | ✅ |
| B11 | Research Actions/APIs/tools | docs/ARCHITECTURE.md | — | 🔜 Phase 3 |
| B12 | Comments, summary, recommendations | `report.to_markdown`, `ci_review` upsert summary comment + inline COMMENT review | fake-GitHub tests | 🟡 pending PR verification |
| B13 | Re-review on new commits | `synchronize` trigger, per-PR concurrency cancel | — | 🟡 pending PR verification |
| B14 | Severity + blockers vs suggestions | `policy.evaluate`, `config/review_policy.yml` | `tests/test_policy_redaction.py` | ✅ |
| B15 | Mandatory checks + human approval; agent never merges | `engineering-review` status + `engineering-tests` check; review event is always COMMENT; no merge/approve API calls exist | docs/GITHUB_SETUP.md | 🟡 needs branch protection by owner |
| B16 | Tech stack recommendation | docs | — | 🔜 Phase 3 |
| B17 | Build vs buy | docs/BUILD_VS_BUY.md | — | 🔜 Phase 3 |
| B18 | Two-page recommendation | docs/RECOMMENDATION.md | — | 🔜 Phase 3 |
| X01 | Local CLI | `agent/cli.py` | commands in README | ✅ |
| X02 | Validated schema + dedup | `schemas.py`, `policy.deduplicate` | `test_dedup_preserves_provenance` | ✅ |
| X03 | Secret/data gate before Gemini | `run_llm` gate | `test_secret_blocks_outbound_call`, allowlist test | ✅ |
| X04 | Idempotent PR comment / stale SHA | marker-based `upsert_comment`; `--expected-sha`; head re-check before publish | `test_ci_discards_stale_result`, `test_ci_stale_event_sha_exits_quietly` | ✅ local |
| X05 | Retry/timeout/incomplete/manual fallback | `run_llm` retries, `SimulatedClient` | rate-limit / invalid JSON tests | ✅ (manual fallback doc: Phase 3) |
| X06 | Demo case catalog | `tests/fixtures/` (seed) | — | 🔜 Phase 3 |
| X07 | Configurable policy | `config/review_policy.yml` | policy tests | ✅ |
| X08 | Audit evidence | report: review_id, versions, durations, timestamps (SHA in Phase 2) | `reports/review.json` | 🟡 |
| X09 | Manual adjudication | documented process | — | 📄 Phase 3 |
| X10 | GitHub App / multi-language | roadmap | — | 📄 R |
| N01 | Confidentiality | gate + redaction + allowlist; `.env` ignored | tests | ✅ |
| N02/N03 | Least privilege / isolation | secretless read-only test job; reviewer checks out base SHA, PR files as data, path-traversal guard, trusted configs, forks refused | workflows, `test_path_traversal_rejected`, `test_ci_fork_pr_refused` | ✅ design / 🟡 live |
| N04 | No silent success | required worker non-COMPLETE ⇒ INCOMPLETE | policy tests | ✅ |
| N05 | Bounded retries/timeouts | 2 retries, backoff [2,6]s, 60s timeout | tests | ✅ |
| N08 | Correctness / LLM validation | Pydantic + file/line anchoring | `test_invented_file_and_line_are_rejected` | ✅ |
| N15 | Prompt injection resistance | untrusted framing, no tools, policy outside model | live run flagged injection; decision FAIL | ✅ (residual risk documented) |
| N16 | Testability | 33 agent tests | `pytest tests` | ✅ |

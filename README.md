# AI-Powered Code Review Agent (Assignment B)

Three review components + a deterministic Python orchestrator/policy engine. GitHub is the UI.
Final 2-page submission: **docs/Final_Submission_AI_Code_Review_Agent.pdf**.

| Component | LLM? | Tools |
|---|---|---|
| 1. Static analysis & security worker | No | Ruff, Bandit, Gitleaks, pip-audit |
| 2. Testing & coverage worker | No | pytest, pytest-cov |
| 3. Contextual AI reviewer | **Yes (only one)** | Gemini Developer API (`google-genai`) |
| Orchestrator + policy engine | No | Python, Pydantic, YAML policy |

The LLM never decides merge eligibility, has no tools and receives only gated, redacted, synthetic code.

## Quick start — one command
```powershell
python start_demo.py        # setup + health check + dashboard at http://127.0.0.1:8501   (or: start_demo.bat)
```
Demo guides in `docs/demo/`:
- **DEMO_PLAYBOOK.md:** start here. UI and GitHub together, step by step.
- **GITHUB_LIVE_DEMO.md:** create a new PR live.
- **DEMO.md:** the per-case edits.
- **DEMO_GUIDE.md:** the GitHub PR script.
- **UI_DEMO_GUIDE.md:** the Streamlit walkthrough.

Live repo: https://github.com/Sidchav5/demo

## Setup (manual, Windows PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env      # then edit .env: GEMINI_API_KEY=..., ALLOW_EXTERNAL_LLM=true
# Gitleaks: download from https://github.com/gitleaks/gitleaks/releases into .\tools\gitleaks.exe
```

## Local usage
```powershell
$env:PYTHONIOENCODING="utf-8"
.\.venv\Scripts\python.exe -m agent.cli gemini-smoke            # API connectivity
.\.venv\Scripts\python.exe -m agent.cli static demo_app          # component 1
.\.venv\Scripts\python.exe -m agent.cli tests                    # component 2
.\.venv\Scripts\python.exe -m agent.cli llm demo_app             # component 3
.\.venv\Scripts\python.exe -m agent.cli review demo_app --json reports\review.json --md reports\review.md
.\.venv\Scripts\python.exe -m agent.cli review demo_app --simulate-llm rate_limit   # injected failure
.\.venv\Scripts\python.exe -m pytest tests -q                   # agent test suite
```
Gemini credentials: `GEMINI_API_KEY` plus optional `GEMINI_API_KEY_2` / `GEMINI_API_KEY_3` (local `.env` and
GitHub repository secrets). Fallback happens only when a key is rejected; quota errors (429) are retried on the same
key and never rotated (docs/FAILURE_HANDLING.md). Keys are never printed: only labels (Primary, Fallback 2/3).

Exit codes for `review`: 0 PASS, 1 FAIL (blocking findings), 2 INCOMPLETE (a required worker did not complete).

## GitHub integration
`.github/workflows/tests.yml` (`engineering-tests`, secretless) → `.github/workflows/review.yml` (`engineering-review`,
workflow_run, trusted main-branch code) → PR summary comment + inline comments + commit status on the head SHA.
Every `engineering-tests` run writes a per-test-file results table and per-module coverage to its job summary.
Setup: `docs/GITHUB_SETUP.md`.

## Repository context (what Gemini knows besides the diff)
- **`config/review_context.md`** describes the system. It has two parts:
  - **Hand-written:** architecture, module interactions, business invariants `INV-1..8`, security and testing rules.
    It's in CODEOWNERS, so changes need owner approval.
  - **Auto-generated:** a module map of purpose, dependencies, callers and tests.
- **Prompt.** For each changed file the reviewer adds the context file plus **related unchanged files**:
  - Sources: callers, then tests, then imports.
  - Files are sent whole, or as signatures when large, within `context.max_related_chars`.
  - Files containing a possible secret are skipped.
  - All of it is read from the trusted main checkout, so a PR cannot rewrite the rules it is judged by.
- **Keeping it current:**
  - Run `python scripts/update_context.py` after changing public API.
  - A PR that adds public API without describing it gets a LOW `context_drift` finding.
  - `agent-self-tests` runs `--check` on every reviewer PR, on every push to main, and weekly.

## Adding a new module
1. Add `demo_app/<name>.py`, plus `demo_app/tests/test_<name>.py`. It is picked up by `engineering-tests` automatically.
2. Run `python scripts/update_context.py`. Describe any new business rule as an `INV-n` in `config/review_context.md`.
3. Optionally, add it to `APP_MODULES` in `agent/playground.py` to edit it in the dashboard.

## Production readiness
| Area | In place | Needed for production |
|---|---|---|
| Merge gate | Required checks + ruleset; deterministic policy; fail-closed INCOMPLETE | Approval by a second person (team setting) |
| AI review | Structured prompt with procedure, rubric and invariants; repo context; schema-validated output | Enterprise LLM contract; periodic evaluation on seeded defects |
| Security | Trusted/untrusted job split; secret gate; redaction; pinned actions; least-privilege tokens | GitHub App with webhook verification for org scale |
| Tests | Per-file results and coverage on every PR; 80% gate | Language tooling beyond Python (ESLint, npm audit, Semgrep) |
| Operations | Bounded retries; credential failover; stale-SHA protection | Audit store, monitoring of latency, cost and false positives |

## Repository structure
```
agent/            review engine: static_worker, test_worker, llm_worker, context (repo context), orchestrator,
                  policy, report, test_report, diff, github_client, ci_review (CI entry), cli, playground
config/           review_policy.yml (trusted policy), review_context.md (system context for the AI), gitleaks.toml
demo_app/         synthetic wallet service: wallet, accounts, transfers, ledger + tests/test_<module>.py
demo_cases/       15 cases: flawed.txt / corrected.txt / case.yml (expected + observed)
tests/            92 agent unit + integration tests (fixtures as .txt)
scripts/          demo.py (apply/restore snippets), pr_demo.py (live PR), update_context.py, test_report.py
app.py            Streamlit dashboard          start_demo.py / .bat  one-command launcher
docs/             Final_Submission_AI_Code_Review_Agent.pdf (2-page submission)
                  ARCHITECTURE, SECURITY, FAILURE_HANDLING, BUILD_VS_BUY, IMPLEMENTATION_ROADMAP,
                  RECOMMENDATION, REQUIREMENT_TRACEABILITY, VALIDATION_RESULTS, GITHUB_SETUP
docs/demo/        demo guides (playbook, live GitHub PR demo, per-case edits, dashboard walkthrough)
docs/spec/        requirements (REQUIREMENTS, FR_NFR), build PLAN, skills.md (AI-assistance log)
```

See `docs/REQUIREMENT_TRACEABILITY.md` and `docs/VALIDATION_RESULTS.md`.

# AI-Powered Code Review Agent (Assignment B)

Three review components + a deterministic Python orchestrator/policy engine. GitHub is the UI.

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
Demo guides: **DEMO_PLAYBOOK.md** (start here: UI + GitHub together, step by step) · **DEMO.md** (what to edit/add/delete per case) · **DEMO_GUIDE.md** (live GitHub PR + 5-min script) ·
**UI_DEMO_GUIDE.md** (Streamlit). Live repo: https://github.com/Sidchav5/demo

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
Setup: `docs/GITHUB_SETUP.md`.

## Repository structure
```
agent/            review engine: static_worker, test_worker, llm_worker, orchestrator, policy, report,
                  diff, github_client, ci_review (CI entry), cli (local), playground (dashboard adapter)
config/           review_policy.yml (trusted policy), gitleaks.toml
demo_app/         synthetic wallet + tests (the code under review)
demo_cases/       12 cases: flawed.txt / corrected.txt / case.yml (expected + observed)
tests/            54 agent unit + integration tests (fixtures as .txt)
scripts/demo.py   apply/restore demo snippets (never commits)
app.py            Streamlit dashboard          start_demo.py / .bat  one-command launcher
docs/             ARCHITECTURE, SECURITY, FAILURE_HANDLING, BUILD_VS_BUY, IMPLEMENTATION_ROADMAP,
                  RECOMMENDATION, REQUIREMENT_TRACEABILITY, VALIDATION_RESULTS, GITHUB_SETUP
```

See `docs/REQUIREMENT_TRACEABILITY.md` and `docs/VALIDATION_RESULTS.md`.

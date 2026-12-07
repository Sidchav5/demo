# AI-Powered Code Review Agent (Assignment B)

Three review components + a deterministic Python orchestrator/policy engine. GitHub is the UI.

| Component | LLM? | Tools |
|---|---|---|
| 1. Static analysis & security worker | No | Ruff, Bandit, Gitleaks, pip-audit |
| 2. Testing & coverage worker | No | pytest, pytest-cov |
| 3. Contextual AI reviewer | **Yes (only one)** | Gemini Developer API (`google-genai`) |
| Orchestrator + policy engine | No | Python, Pydantic, YAML policy |

The LLM never decides merge eligibility, has no tools and receives only gated, redacted, synthetic code.

## Setup (Windows PowerShell)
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
Exit codes for `review`: 0 PASS, 1 FAIL (blocking findings), 2 INCOMPLETE (a required worker did not complete).

See `docs/REQUIREMENT_TRACEABILITY.md` and `docs/VALIDATION_RESULTS.md`.

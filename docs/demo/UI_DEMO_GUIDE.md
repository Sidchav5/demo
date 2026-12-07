# UI_DEMO_GUIDE.md — Streamlit dashboard

> Combined UI + GitHub interview walkthrough: **DEMO_PLAYBOOK.md**

## Install & launch
```powershell
python start_demo.py                       # one command: setup + health check + dashboard
# manual equivalent:
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-ui.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```
Open http://127.0.0.1:8501. The dashboard is local-only; GitHub stays the production interface.

## What is real and what is guidance
- **Real**: every worker result, finding, metric, decision and report comes from `agent/` (orchestrator, workers,
  policy engine, report generator) via `agent/playground.py`.
- **Guidance**: the grey "expected" card per case (from `demo_cases/<id>/case.yml`). Never presented as a result.
- **Simulated**: failure scenarios and case 11 are labelled SIMULATED.

## Safety model
- Editable code is limited to designated synthetic targets and analysed in a temporary directory; project files are
  never modified; nothing is committed.
- Static analysis and Gemini work on edited code (as data). **Tests execute only for trusted fixtures** (the case's
  flawed/corrected snippet or the repo's file); edited code is never executed — the test worker reports INCOMPLETE.
- Gemini calls need the per-session authorisation checkbox; the secret gate and redaction still apply; the key is
  never displayed.

## Three-minute script
| Time | Action | Point to make |
|---|---|---|
| 0:00 | **Overview** tab | architecture; only Gemini uses an LLM; policy table |
| 0:30 | Sidebar | key configured (hidden), model, tool availability; tick *Authorise Gemini* |
| 0:45 | **Review playground** → case *04 Negative withdrawal amount* → *Run complete review* | ⛔ Blocked: pytest failures + Gemini AI candidate; decision from the policy engine |
| 1:30 | Worker tabs + findings filters | three workers, severities, sources, AI vs deterministic |
| 1:50 | *Load corrected code* → *Run complete review* → **Before / after** | resolved findings; ✅ PASS ≠ merge permission |
| 2:20 | **Failure handling** → *Gemini API unavailable (SIMULATED)* | INCOMPLETE, completed results preserved, recovery steps |
| 2:45 | **GitHub integration** → Fetch PR #1 | the same report as a real PR comment; links to Actions / branch protection |

## Switching to the real GitHub PR demo
Close the dashboard (Ctrl+C) or keep it open beside the browser, then follow **DEMO_GUIDE.md** (create branch →
apply snippets → push → PR). The *GitHub integration* tab's *Fetch from GitHub* shows the bot comment for any PR number.

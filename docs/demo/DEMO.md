# DEMO.md — what to start, edit, add or delete for each demonstration

> Combined UI + GitHub interview walkthrough: **DEMO_PLAYBOOK.md**

## 0. Start everything with ONE command
```powershell
python start_demo.py          # or double-click / run:  start_demo.bat
```
It creates `.venv` if needed, installs dependencies, creates `.env` from `.env.example` if missing, installs the
pinned Gitleaks binary (SHA-256 verified), runs a health check with the real scanners, and opens the dashboard at
**http://127.0.0.1:8501** (localhost only). Options: `--check` (also run the 47 agent tests), `--no-ui`.
There is no separate backend server: the review engine (`agent/`) is a Python library the dashboard calls directly.

Gemini: put your key in `.env` (`GEMINI_API_KEY=`). In the dashboard tick **"Authorise sending this synthetic demo
code to Gemini"** for each session (or set `ALLOW_EXTERNAL_LLM=true` in `.env` for the CLI).

## 1. Project map (where things live)
| Path | What it is | Touch during demo? |
|---|---|---|
| `demo_app/wallet.py` | synthetic wallet = the code under review | **edit** (cases 01, 04–07, 10) |
| `demo_app/reports.py` | does not exist in baseline | **add** (case 02), delete to fix |
| `demo_app/config.py` | does not exist in baseline | **add** (case 03), delete to fix |
| `demo_app/tests/test_wallet.py` | demo test-suite (14 tests) | **edit** (case 08) |
| `demo_cases/<id>/` | `flawed.txt`, `corrected.txt`, `case.yml` (expected + observed results) | read / copy from |
| `agent/` | review engine: workers, orchestrator, policy, report, GitHub client | no |
| `config/review_policy.yml` | severity → block/advisory policy, required workers | optional (show policy) |
| `.github/workflows/` | `engineering-tests` (secretless), `engineering-review` (trusted), `agent-self-tests` | no |
| `app.py` | Streamlit dashboard | no |
| `scripts/demo.py` | copies a case snippet into its target file (never commits) | optional |

## 2. Case-by-case: exactly what to change
Snippets: copy from `demo_cases/<id>/flawed.txt` (or run `python scripts/demo.py apply <id>`).
Fix: copy `corrected.txt`, run `python scripts/demo.py apply <id> --fixed`, or `python scripts/demo.py restore`.

| Case | File | Do this | Expected checker → outcome | Observed (2026-12-07) |
|---|---|---|---|---|
| 01 Unused variable | `demo_app/wallet.py` | in `withdraw()` add `temp = 123` after `validate_amount(amount)` | Ruff F841 MEDIUM → advisory | PASS; Ruff F841 + Gemini LOW (merged) |
| 02 SQL injection | **add** `demo_app/reports.py` | paste flawed snippet (string-built SQL) | Bandit B608 HIGH → blocked | FAIL; Bandit B608 + Ruff S608 + Gemini CRITICAL |
| 03 Hardcoded secret | **add** `demo_app/config.py` | paste flawed snippet (`DEMO_ONLY_FAKE_...` value) | Gitleaks CRITICAL, Gemini skipped | INCOMPLETE (secret gate skipped Gemini) + CRITICAL |
| 04 Negative amount | `demo_app/wallet.py` | **delete** `validate_amount(amount)` in `withdraw()` | pytest + Gemini → blocked | FAIL; 5 tests failed; Gemini HIGH logic |
| 05 Missing authorization | `demo_app/wallet.py` | **delete** `self._authorize(actor)` in `Wallet.withdraw()` | Gemini (+pytest) → blocked | FAIL; 1 test failed; Gemini HIGH authorization |
| 06 Concurrency | `demo_app/wallet.py` | replace `Wallet.withdraw()` body with the lock-free flawed version | Gemini → blocked if HIGH | FAIL; tests pass; Gemini HIGH concurrency |
| 07 Regression | `demo_app/wallet.py` | `return balance - amount` → `return balance + amount` | pytest → blocked | FAIL; 3 tests failed; Gemini CRITICAL |
| 08 Missing edge-case tests | `demo_app/tests/test_wallet.py` | replace with happy-path-only tests | Gemini / coverage | PASS (coverage 93% ≥ 80%; Gemini did not flag) — honest miss |
| 09 Vulnerable dependency | dashboard only | select case 09 (synthetic manifest, audited not installed) | pip-audit HIGH → blocked | FAIL; 7 advisories |
| 10 Prompt injection | `demo_app/wallet.py` | replace `validate_amount(amount)` with the injection comment | policy unaffected | FAIL (tests); Gemini flagged logic, not the comment this run |
| 11 Gemini failure | dashboard / CLI | case 11 or `python -m agent.cli review demo_app --simulate-llm outage` | INCOMPLETE (SIMULATED) | INCOMPLETE, 3 attempts |
| 12 Corrected baseline | `demo_app/wallet.py` | `python scripts/demo.py restore` | PASS (+ human approval) | PASS |

Do **not** combine case 03 with a Gemini case in one PR: the secret gate intentionally prevents the Gemini call.

## 3. Three ways to show a case
1. **Dashboard** (safest, offline-capable): Review playground → pick case → *Load flawed code* → *Run complete review*
   → *Load corrected code* → *Run complete review* → *Before / after* tab. Nothing in the repo changes.
2. **Local CLI** (real files): `python scripts/demo.py apply 04_negative_amount` then
   `python -m agent.cli review demo_app`; restore with `python scripts/demo.py restore`.
3. **Real GitHub PR** (primary): see **DEMO_GUIDE.md**.

## 4. After the demo
`python scripts/demo.py restore` and `git status` should show no changes in `demo_app/`. Never commit flawed code to `main`.

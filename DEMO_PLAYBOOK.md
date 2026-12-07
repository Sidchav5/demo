# DEMO_PLAYBOOK.md — one guide for the Streamlit UI + GitHub live demo

Use this file on interview day. Detail per case: `DEMO.md`. GitHub-only flow: `DEMO_GUIDE.md`. UI-only: `UI_DEMO_GUIDE.md`.

---

## Part 0 — One-time preparation (do this the day before)

| ✔ | Item | How to check / do it |
|---|---|---|
| ☐ | Reviewer fix merged to `main` | PR from `fix/reviewer-input-sizing` merged (https://github.com/Sidchav5/demo/pulls) |
| ☐ | Dashboard PR merged | PR #2 `feature/DEMO-103-demo-dashboard` merged after its review passes |
| ☐ | Local copy up to date | `git switch main` then `git pull` |
| ☐ | Local Gemini keys | `.env` has `GEMINI_API_KEY` (+ optional `_2`, `_3`) |
| ☐ | GitHub secrets | Settings → Secrets and variables → Actions → **Secrets**: `GEMINI_API_KEY`, `GEMINI_API_KEY_2`, `GEMINI_API_KEY_3` |
| ☐ | GitHub variables | same page → **Variables**: `ALLOW_EXTERNAL_LLM=true`, `GEMINI_MODEL=gemini-3.5-flash-lite` |
| ☐ | Branch protection on `main` | Settings → Branches → rule for `main`: require PR + 1 approval, dismiss stale approvals, required checks **`engineering-review`** + **`engineering-tests`**, block force-push/deletion, no bypass (`docs/GITHUB_SETUP.md` §3) |
| ☐ | Dry run | do Part 2 once end-to-end, then clean up (Part 4) |

> Without branch protection, the merge button is **not** blocked: step 9 of the demo would fail. Do not skip it.

---

## Part 1 — Start the Streamlit UI (step by step)

1. Open the project in VS Code / Antigravity: `D:\Attributics_Code_Review\AI_Code_Review_Spec`.
2. Open a terminal: **Terminal → New Terminal** (PowerShell).
3. Run **one command**:
   ```powershell
   python start_demo.py
   ```
   (or `.\start_demo.bat`; add `--check` to also run the 74 automated tests first)
4. Wait for these lines (≈10–20 s):
   ```
   ==> Dependencies OK
   ==> .env present (Gemini key configured; value not shown)
   ==> Gitleaks OK
   ==> Health check: static analysis on demo_app (real tools)
   == ruff: COMPLETE ... == bandit: COMPLETE ... == gitleaks: COMPLETE ... == pip-audit: COMPLETE ...
   ==> Launching dashboard on http://127.0.0.1:8501
   ```
5. The browser opens automatically. If not, open **http://127.0.0.1:8501**.
6. In the **left sidebar**:
   - check *API credentials: ✅ 3 configured (Primary, Fallback 2, Fallback 3; values hidden)*
   - tick **"Authorise sending this synthetic demo code to Gemini"**
   - click **Gemini connectivity test** → expect `Primary: OK; Fallback 2: OK; Fallback 3: OK`
7. Keep this terminal open. Stop the UI later with **Ctrl+C**.

Open a **second terminal** (Terminal → Split Terminal) for the git commands in Part 2.

Troubleshooting
- *Port 8501 in use*: close the other Streamlit window, or run
  `.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8502`.
- *"Gemini: not configured"*: add the key to `.env`, restart with `python start_demo.py`.
- *Gitleaks UNAVAILABLE*: re-run `python start_demo.py` (it downloads a checksum-verified copy).

---

## Part 2 — Combined demo (≈10 minutes)

**Screen layout:** browser window 1 = Streamlit (127.0.0.1:8501); browser window 2 = https://github.com/Sidchav5/demo;
VS Code terminal at the bottom. Switch between them as marked **[UI]**, **[GIT]**, **[GITHUB]**.

### Step 1 — Explain the architecture (1 min) [UI]
- Tab **🏗️ Overview**.
- Say: *"Three components: static & security analysis and automated tests are deterministic; the Gemini reviewer
  is the only LLM. A deterministic orchestrator and YAML policy engine decide the outcome — never the LLM.
  GitHub is the production interface; this dashboard is a local demonstration of the same engine."*
- Point at the policy box: CRITICAL/HIGH block, MEDIUM/LOW advise, incomplete review never passes.

### Step 2 — Show a flaw being caught locally (1.5 min) [UI]
1. Tab **🧪 Review playground** → case **04 · Negative withdrawal amount**.
2. Point at the grey *guidance* card (expected result — not an actual result) and the editor (`demo_app/wallet.py`,
   `validate_amount(amount)` is missing in `withdraw()`).
3. Click **▶ Run complete review** (≈10 s).
4. Show: **⛔ Blocked**, severity metrics, the three worker tabs (Static · Testing: 5 failed tests · Gemini: AI
   candidate), the findings table (filter *Source = gemini*), *Blocking reasons*.
- Say: *"Tests prove the bug deterministically; Gemini explains it. AI findings are labelled unverified candidates."*

### Step 3 — Raise the same kind of change as a real Pull Request (1.5 min) [GIT] → [GITHUB]
In the second terminal:
```powershell
git switch main
git pull
git switch -c feature/DEMO-104-live-review
python scripts/demo.py apply 04_negative_amount     # removes amount validation in demo_app/wallet.py
python scripts/demo.py apply 02_sql_injection       # adds demo_app/reports.py with string-built SQL
git status                                          # shows: M demo_app/wallet.py, ?? demo_app/reports.py
git add demo_app
git commit -m "feat(wallet): DEMO-104 add balance report and simplify withdraw"
git push -u origin feature/DEMO-104-live-review
```
Open the link printed by `git push` → base **main** → **Create pull request** (not draft).
Open the **Actions** tab: `engineering-tests` is running; `engineering-review` starts when it finishes (≈1–2 min).
- Say: *"Tests run in a secretless read-only job. The reviewer runs trusted code from main and reads the PR files as
  data — PR code never runs with secrets."*

### Step 4 — While GitHub works: failure handling and the secret gate (1.5 min) [UI]
1. Tab **🧯 Failure handling** → *Gemini API unavailable (SIMULATED 503 outage)* → **Run failure scenario**:
   **⚠️ Incomplete review**, completed results preserved, recovery steps.
2. Tab **🧪 Review playground** → case **03 · Synthetic hardcoded credential** → **▶ Run complete review**:
   Gitleaks CRITICAL, Gemini *skipped by the secret gate* → Incomplete.
- Say: *"Any failed mandatory component is fail-closed. Secrets never reach the LLM. Keys fail over Primary →
  Fallback 2 → 3 only when a key is rejected; quota errors are never bypassed by rotating keys."*

### Step 5 — Read the real review on the PR (1.5 min) [GITHUB]
1. PR → **Conversation**: bot comment **❌ Engineering Review: FAIL** — reviewed commit SHA, worker table,
   Bandit B608 (SQL injection), `engineering-tests` HIGH, Gemini AI candidates, suggested fixes.
2. **Files changed**: inline comments on the exact lines.
3. Merge box: **checks failing → merging is blocked**.
- Say: *"Same engine and report as the dashboard, bound to the head SHA, one comment updated in place."*

### Step 6 — Fix locally and compare before/after (1 min) [UI]
1. Playground → case **04** → **Load corrected code** → **▶ Run complete review** → **✅ Passed automated review**.
2. Tab **🔁 Before / after**: resolved findings, tests before/after, outcome FAIL → PASS.
- Say: *"PASS means no policy blockers — not permission to merge."*

### Step 7 — Push the fix to the same PR (1 min) [GIT] → [GITHUB]
```powershell
python scripts/demo.py restore                        # wallet.py restored, reports.py removed
python scripts/demo.py apply 02_sql_injection --fixed # keep the feature with a parameterised query
git add -A demo_app
git commit -m "fix(wallet): DEMO-104 parameterise query and restore validation"
git push
```
Actions re-run automatically on the new commit (≈1–2 min).

### Step 8 — Show the re-review from the dashboard (30 s) [UI]
Tab **🐙 GitHub integration** → PR number = your PR → **Fetch from GitHub** → status + bot comment
(anonymous API: max 60 requests/hour — if rate-limited, show the PR page instead).
Show the lifecycle diagram on the same tab.

### Step 9 — Governance (1 min) [GITHUB]
1. PR → bot comment updated: **✅ PASS** with the **new** commit SHA; checks `engineering-tests` ✅, `engineering-review` ✅.
2. Merge box: **Review required** — an independent human approval is still needed (the author cannot self-approve;
   the bot only posts comments, it cannot approve or merge).
3. **Do not merge.**
- Close with: *"Automation is necessary, not sufficient: deterministic gates + AI suggestions + human approval."*

---

## Part 3 — Fallbacks during the interview

| Problem | What to do |
|---|---|
| No internet | Dashboard only: static analysis + tests work offline; Gemini shows INCOMPLETE — explain fail-closed |
| Gemini quota (429) | Show it as the real failure-handling path (INCOMPLETE); continue with deterministic results |
| Actions slow | Do Step 4 / Step 6 in the UI while waiting |
| `engineering-review` INCOMPLETE "external LLM disabled" | repo **variable** `ALLOW_EXTERNAL_LLM=true` missing (Variables tab, not Secrets) |
| Review didn't start | Actions → engineering-review → **Run workflow** → enter PR number |
| Fetch from GitHub rate-limited | open the PR page in the browser instead |

---

## Part 4 — Clean up after the demo
```powershell
python scripts/demo.py restore
git switch main
git branch -D feature/DEMO-104-live-review
git push origin --delete feature/DEMO-104-live-review   # optional: deletes the remote demo branch
```
On GitHub: **Close** the demo PR (do not merge). In the UI terminal: **Ctrl+C**.

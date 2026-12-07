# DEMO PLAYBOOK — Streamlit dashboard + live GitHub Pull Request, step by step

Everything you need for the demo is in this one file. Follow it top to bottom.

**Where each instruction happens**

| Label | Meaning |
|---|---|
| 🖥️ **Terminal 1** | VS Code terminal that runs the dashboard (stays busy the whole time) |
| ⌨️ **Terminal 2** | second VS Code terminal for git and helper commands |
| 🌐 **Dashboard** | browser tab http://127.0.0.1:8501 |
| 🐙 **GitHub** | browser tab https://github.com/Sidchav5/demo |

Project folder: `D:\Attributics_Code_Review\AI_Code_Review_Spec`

---

# PART A — ONE-TIME PREPARATION (the day before)

Do these in this exact order. **A6 (branch protection) must be last**: after it, nothing can be merged into `main`
without another person's approval.

### A1. Merge the reviewer fix  🐙 GitHub
1. Open https://github.com/Sidchav5/demo/compare/main...fix/reviewer-input-sizing
2. Click **Create pull request** → **Create pull request**.
3. Wait about 2 minutes until the checks finish (bottom of the PR page). The bot posts an "Engineering Review" comment.
4. Click **Merge pull request** → **Confirm merge**.

### A2. Re-review and merge PR #2 (dashboard, demo cases, helper)  🐙 GitHub
1. Open https://github.com/Sidchav5/demo/actions → left side **engineering-review** → **Run workflow** →
   "Pull request number" = `2` → **Run workflow**.
2. Wait about 2 minutes, open https://github.com/Sidchav5/demo/pull/2 and check that the bot comment shows
   **✅ PASS** (or only advisory findings).
3. Click **Merge pull request** → **Confirm merge**.

### A3. Update your local copy  ⌨️ Terminal 2
Open a terminal in VS Code: **Terminal → New Terminal**, then:
```powershell
cd D:\Attributics_Code_Review\AI_Code_Review_Spec
git switch main
git pull
git status
```
Expected: `Your branch is up to date with 'origin/main'` and `nothing to commit, working tree clean`.

### A4. Gemini keys on your PC  (VS Code editor)
Open the file `.env` in the project folder and make sure these lines have values (never commit this file):
```
GEMINI_API_KEY=<your key 1>
GEMINI_API_KEY_2=<your key 2>      (optional)
GEMINI_API_KEY_3=<your key 3>      (optional)
GEMINI_MODEL=gemini-3.5-flash-lite
GITHUB_REPOSITORY=Sidchav5/demo
ALLOW_EXTERNAL_LLM=false
```
(`ALLOW_EXTERNAL_LLM` can stay `false`: in the dashboard you authorise Gemini with a checkbox.)

### A5. Gemini keys on GitHub  🐙 GitHub
https://github.com/Sidchav5/demo/settings/secrets/actions
1. Tab **Secrets** → **New repository secret**, three times:
   `GEMINI_API_KEY`, `GEMINI_API_KEY_2`, `GEMINI_API_KEY_3` (paste the key values).
2. Tab **Variables** → **New repository variable**, twice:
   `ALLOW_EXTERNAL_LLM` = `true`, and `GEMINI_MODEL` = `gemini-3.5-flash-lite`.

### A6. Protect `main` (do this LAST)  🐙 GitHub
https://github.com/Sidchav5/demo/settings/branches → **Add classic branch protection rule**
- Branch name pattern: `main`
- ☑ **Require a pull request before merging**
  - ☑ Require approvals → **1**
  - ☑ Dismiss stale pull request approvals when new commits are pushed
- ☑ **Require status checks to pass before merging**
  - search and add **`engineering-review`** and **`engineering-tests`**
  - ☑ Require branches to be up to date before merging
- ☑ **Do not allow bypassing the above settings**
- Leave "Allow force pushes" and "Allow deletions" **unchecked**
- Click **Create**.

### A7. Practice once
Do Part B and Part C completely, then clean up with Part E.

---

# PART B — START THE DASHBOARD (interview day, 2 minutes before)

### B1. Start everything  🖥️ Terminal 1
In VS Code: **Terminal → New Terminal**, then:
```powershell
cd D:\Attributics_Code_Review\AI_Code_Review_Spec
git switch main
git pull
python start_demo.py
```
Wait 10–20 seconds. You should see:
```
==> Dependencies OK
==> .env present (Gemini key configured; value not shown)
==> Gitleaks OK
==> Health check: static analysis on demo_app (real tools)
== ruff: COMPLETE (0 findings ...)
== bandit: COMPLETE (0 findings ...)
== gitleaks: COMPLETE (0 findings ...)
== pip-audit: COMPLETE (0 findings ...)
==> Launching dashboard on http://127.0.0.1:8501  (Ctrl+C to stop)
```
**Do not type anything else in Terminal 1.** It must stay running during the demo.

### B2. Check the dashboard  🌐 Dashboard
The browser opens by itself. If not, open **http://127.0.0.1:8501**. In the **left sidebar**:
1. "API credentials: ✅ 3 configured (Primary, Fallback 2, Fallback 3; values hidden)".
2. Tick ☑ **Authorise sending this synthetic demo code to Gemini**.
3. Click **Gemini connectivity test** and expect `Primary: OK; Fallback 2: OK; Fallback 3: OK`.
4. Analysis tools: all 🟢.

### B3. Prepare the second terminal  ⌨️ Terminal 2
In VS Code click the **split terminal** icon (or **Terminal → Split Terminal**), then:
```powershell
cd D:\Attributics_Code_Review\AI_Code_Review_Spec
$py = ".\.venv\Scripts\python.exe"
& $py scripts/demo.py list
git status
```
Expected: a list of 12 demo cases, and `nothing to commit, working tree clean`.
(`$py` is the project's Python; it stays defined for as long as this terminal is open.)

### B4. Arrange the screen
Two browser windows side by side: **Dashboard** and **GitHub** (https://github.com/Sidchav5/demo).
VS Code with both terminals visible underneath.

---

# PART C — THE DEMO (about 10 minutes)

## Step 1 — Explain the system (1 min)  🌐 Dashboard
Click tab **🏗️ Overview**.
> **Say:** "The framework has three review components. The static and security worker (Ruff, Bandit, Gitleaks,
> pip-audit) and the testing worker (pytest and coverage) are deterministic. The Gemini reviewer is the only LLM.
> A deterministic orchestrator and a YAML policy engine decide the result, never the LLM. GitHub is the production
> interface; this dashboard runs the same engine locally."

Point at the policy box: CRITICAL/HIGH → block, MEDIUM/LOW → advisory, an incomplete review never passes.

## Step 2 — Catch a bug in the dashboard (1.5 min)  🌐 Dashboard
1. Click tab **🧪 Review playground**.
2. In **Demonstration case**, choose **04 · Negative withdrawal amount**.
3. Show the grey card on the right. **Say:** "This is the expected result, shown as guidance only. Everything
   below comes from real execution."
4. Show the code editor: in `withdraw()` the line `validate_amount(amount)` is missing, so a negative amount would
   *increase* the balance.
5. Click **▶ Run complete review** and wait about 10 seconds.
6. Show:
   - the banner **⛔ Blocked**, and the counts Critical / High / Medium / Low;
   - **Worker results → 2 · Automated testing**: 5 failed tests;
   - **3 · Gemini AI review**: an AI finding (logic, HIGH), with the active credential and number of attempts;
   - the **Findings** table: set the filter *Source = gemini*, then clear it;
   - **Blocking reasons**.
> **Say:** "Tests prove the bug deterministically; Gemini explains it. AI findings are labelled as unverified
> candidates, and the policy engine, not the model, decides."

## Step 3 — Make the same mistake in a real Pull Request (1.5 min)  ⌨️ Terminal 2 → 🐙 GitHub
Type in **Terminal 2**:
```powershell
git switch main
git pull
git switch -c feature/DEMO-104-live-review
& $py scripts/demo.py apply 04_negative_amount
& $py scripts/demo.py apply 02_sql_injection
git status
```
Expected output:
```
wrote flawed snippet of 04_negative_amount to demo_app/wallet.py  (nothing committed)
wrote flawed snippet of 02_sql_injection to demo_app/reports.py  (nothing committed)
        modified:   demo_app/wallet.py
        demo_app/reports.py      (under "Untracked files")
```
<details><summary>What the helper changed (to edit by hand instead, do exactly this)</summary>

**`demo_app/wallet.py`**: in function `withdraw` delete the line `    validate_amount(amount)`, so it reads:
```python
def withdraw(balance: int, amount: int) -> int:
    """Return the new balance after withdrawing amount (amount must be a positive int)."""
    if amount > balance:
        raise WalletError("insufficient funds")
    return balance - amount
```
**New file `demo_app/reports.py`:**
```python
"""Synthetic wallet reporting helpers (demo only)."""

import sqlite3


def get_balance(conn: sqlite3.Connection, user_id: str):
    query = "SELECT balance FROM wallets WHERE user_id = '" + user_id + "'"
    return conn.execute(query).fetchone()
```
</details>

Optionally open `demo_app/wallet.py` in the editor to show the change. Then commit and push from **Terminal 2**:
```powershell
git add demo_app
git commit -m "feat(wallet): DEMO-104 add balance report and simplify withdraw"
git push -u origin feature/DEMO-104-live-review
```
In **🐙 GitHub**:
1. Click the yellow banner **Compare & pull request**, or open the link that `git push` printed.
2. Check: base = **main**, compare = **feature/DEMO-104-live-review**.
3. Click **Create pull request**. Do not choose draft.
4. Open the **Actions** tab: **engineering-tests** is running. When it finishes, **engineering-review** starts
   automatically. Together they take about 1–2 minutes.
> **Say:** "The tests of the PR code run in a job with no secrets and read-only access. The reviewer runs trusted code
> from main and only reads the PR files as data, so PR code never runs next to the API keys."

## Step 4 — While GitHub is working: failures and secrets (1.5 min)  🌐 Dashboard
1. Click tab **🧯 Failure handling** → choose **Gemini API unavailable (SIMULATED 503 outage, bounded retries)** →
   click **Run failure scenario**.
   Show **⚠️ Incomplete review (cannot pass)**: the other workers' results are kept, Gemini is marked SIMULATED,
   and recovery steps are shown.
2. Click tab **🧪 Review playground** → case **03 · Synthetic hardcoded credential** → **▶ Run complete review**.
   Show: Gitleaks **CRITICAL**, Gemini *skipped: Gitleaks detected a possible secret* → **Incomplete**.
> **Say:** "If any mandatory part fails, the review fails closed. Code containing a secret is never sent to the LLM.
> API keys fail over from Primary to Fallback 2 and 3 only when a key is rejected. Quota errors are retried but
> never bypassed by switching keys."

## Step 5 — Read the real review on GitHub (1.5 min)  🐙 GitHub
Open your pull request (tab **Pull requests** → *DEMO-104 ...*).
1. **Conversation** tab: the bot comment **❌ Engineering Review: FAIL**. Show:
   - **Reviewed commit**: the commit SHA;
   - the worker status table (ruff, bandit, gitleaks, pip-audit, engineering-tests, gemini);
   - Findings: **Bandit B608** (SQL injection, HIGH), **engineering-tests** (HIGH, failed tests, link to the log),
     **Gemini** 🤖 AI candidates, each with a suggested fix.
2. **Files changed** tab: the bot's inline comments on the exact lines.
3. Scroll to the merge box at the bottom: checks failing and **merging is blocked**.
> **Say:** "It's the same engine and report as the dashboard, tied to this exact commit. The bot updates a single
> comment instead of posting new ones."

## Step 6 — Fix it in the dashboard and compare (1 min)  🌐 Dashboard
1. Tab **🧪 Review playground** → case **04 · Negative withdrawal amount** → **Load flawed code** →
   **▶ Run complete review** (this stores the "before" result).
2. Click **Load corrected code** → **▶ Run complete review**: **✅ Passed automated review**.
3. Click tab **🔁 Before / after**: resolved findings, tests before and after, outcome Blocked → Passed.
> **Say:** "PASS means no policy blockers. It is not permission to merge."

## Step 7 — Push the fix to the same PR (1 min)  ⌨️ Terminal 2 → 🐙 GitHub
In **Terminal 2**:
```powershell
& $py scripts/demo.py restore
& $py scripts/demo.py apply 02_sql_injection --fixed
git status
git add -A demo_app
git commit -m "fix(wallet): DEMO-104 parameterise query and restore validation"
git push
```
Expected: `restored demo files to the committed version`, then `wrote corrected snippet of 02_sql_injection`.
`git status` shows only `demo_app/reports.py` as a new file (wallet.py is back to the original).

<details><summary>What this did (to fix by hand instead)</summary>

**`demo_app/wallet.py`**: put back `    validate_amount(amount)` as the first line inside `withdraw()`.
**`demo_app/reports.py`**: use a parameterised query:
```python
"""Synthetic wallet reporting helpers (demo only)."""

import sqlite3


def get_balance(conn: sqlite3.Connection, user_id: str):
    query = "SELECT balance FROM wallets WHERE user_id = ?"
    return conn.execute(query, (user_id,)).fetchone()
```
</details>

In **🐙 GitHub**: open the PR's **Checks** / **Actions**. Both workflows run again on the new commit (about 1–2 minutes).

## Step 8 — Look at the re-review from the dashboard (30 s)  🌐 Dashboard
1. Click tab **🐙 GitHub integration**.
2. Enter your PR number in **PR number** (shown in the PR title on GitHub, e.g. `#4`) → click **Fetch from GitHub**.
3. Show the commit status and the bot's summary, now for the new commit. Show the lifecycle diagram on the same tab.
   (This uses GitHub's public API without a token, limited to 60 requests per hour. If it says *rate limit
   exceeded*, show the PR page instead.)

## Step 9 — Human approval is still required (1 min)  🐙 GitHub
1. In the PR, the bot comment now shows **✅ Engineering Review: PASS** with the **new** commit SHA.
2. Checks: **engineering-tests ✅** and **engineering-review ✅**.
3. The merge box still says **Review required**: an independent person must approve. The author cannot approve their
   own PR, and the bot can only comment; it cannot approve or merge.
4. **Do not merge.**
> **Close with:** "Automation is necessary but not sufficient: deterministic gates, AI suggestions, and a human
> approval before anything reaches main."

---

# PART D — IF SOMETHING GOES WRONG

| Problem | What to do |
|---|---|
| No internet | Use only the dashboard. Static analysis and tests work offline; Gemini shows INCOMPLETE, which demonstrates fail-closed handling |
| Gemini quota exceeded (429) | Show it as real failure handling (INCOMPLETE) and continue with the deterministic results |
| GitHub Actions are slow | Do Step 4 and Step 6 in the dashboard while waiting |
| Bot says "external LLM disabled" | Repository **variable** `ALLOW_EXTERNAL_LLM=true` is missing (Variables tab, not Secrets) |
| engineering-review didn't start | 🐙 Actions → **engineering-review** → **Run workflow** → enter the PR number |
| "Fetch from GitHub" rate-limited | Open the PR page in the browser instead |
| Dashboard port already in use | 🖥️ Terminal 1: `.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8502`, then open http://127.0.0.1:8502 |
| Dashboard says Gemini not configured | Add the key to `.env`, press Ctrl+C in Terminal 1, run `python start_demo.py` again |
| `git push` asks to sign in | Sign in to GitHub in the window that opens (Git Credential Manager) |
| You typed in Terminal 1 by mistake | Press Ctrl+C, then `python start_demo.py` again |

---

# PART E — CLEAN UP AFTER THE DEMO

🐙 **GitHub**: open the demo PR → **Close pull request** (do **not** merge).

⌨️ **Terminal 2**:
```powershell
& $py scripts/demo.py restore
git switch main
git branch -D feature/DEMO-104-live-review
git push origin --delete feature/DEMO-104-live-review
git status
```
Expected: `nothing to commit, working tree clean`.

🖥️ **Terminal 1**: press **Ctrl+C** to stop the dashboard.

---

# QUICK REFERENCE

| What | Command / link |
|---|---|
| Start the dashboard | 🖥️ `python start_demo.py` → http://127.0.0.1:8501 |
| List demo cases | ⌨️ `& $py scripts/demo.py list` |
| Apply a flawed snippet | ⌨️ `& $py scripts/demo.py apply <case-id>` |
| Apply the corrected snippet | ⌨️ `& $py scripts/demo.py apply <case-id> --fixed` |
| Undo all demo changes | ⌨️ `& $py scripts/demo.py restore` |
| Review from the command line | ⌨️ `& $py -m agent.cli review demo_app` |
| Run all automated tests | ⌨️ `& $py -m pytest tests -q` |
| Repository / Actions / PRs | https://github.com/Sidchav5/demo · /actions · /pulls |
| Secrets & variables | https://github.com/Sidchav5/demo/settings/secrets/actions |
| Branch protection | https://github.com/Sidchav5/demo/settings/branches |

**Demo case IDs:** `01_unused_variable`, `02_sql_injection`, `03_hardcoded_secret`, `04_negative_amount`,
`05_missing_authorization`, `06_concurrency`, `07_regression`, `08_missing_edge_case_tests`,
`09_vulnerable_dependency` (dashboard only), `10_prompt_injection`, `11_gemini_failure` (dashboard only),
`12_corrected_baseline`.

# DEMO PLAYBOOK — do this, in this order

**You need:** VS Code + **ONE terminal** + **ONE browser** (two tabs).
Nothing to prepare. Total time: about 5 minutes.

---

## STEP 1 — Start the dashboard (Terminal)

In VS Code open a terminal (**Terminal → New Terminal**) and paste:

```powershell
cd D:\Attributics_Code_Review\AI_Code_Review_Spec
git switch feature/DEMO-200-industry-ready
python start_demo.py
```
(The `git switch` line makes sure you're on the branch that has the dashboard. If it says "Already on", that's fine.
Once this branch is merged, use `git switch main` instead.)

Wait about 15 seconds until you see:
```
==> Launching dashboard on http://127.0.0.1:8501
```
The browser opens by itself. If not, open **http://127.0.0.1:8501**.

⚠️ **Leave this terminal alone.** Don't type in it and don't close it. It is running the dashboard.

---

## STEP 2 — Open two browser tabs

| Tab | Address |
|---|---|
| Tab 1: Dashboard | http://127.0.0.1:8501 |
| Tab 2: GitHub | https://github.com/Sidchav5/demo/pull/1 |

In **Tab 1**, in the left sidebar, tick ☑ **Authorise sending this synthetic demo code to Gemini**.

---

## STEP 3 — The demo (everything happens in the browser)

### ① Overview — 1 min   (Tab 1 → tab "🏗️ Overview")
> **Say:** "Three review components. The static/security checks (Ruff, Bandit, Gitleaks, pip-audit) and the
> automated tests are deterministic. Gemini is the only AI part. A rules engine decides the result, never the AI.
> GitHub is the real interface; this dashboard runs the same engine locally."

### ② Find a bug — 1 min   (Tab 1 → tab "🧪 Review playground")
1. **Demonstration case** → choose **04 · Negative withdrawal amount**.
2. Click **▶ Run complete review** and wait about 10 seconds.
3. Show the red **⛔ Blocked** banner.
4. Click the worker tabs: **2 · Automated testing** (failed tests) and **3 · Gemini AI review** (AI finding).
> **Say:** "The tests prove the bug, and Gemini explains it. AI findings are marked unverified; the rules engine decides."

### ③ Fix the bug — 1 min   (same tab)
1. Click **Load corrected code**.
2. Click **▶ Run complete review** → green **✅ Passed automated review**.
3. Click the tab **🔁 Before / after** at the top and show the resolved findings.
> **Say:** "PASS means no blockers. It is not permission to merge."

### ④ Failure handling — 30 s   (Tab 1 → tab "🧯 Failure handling")
1. Choose **Gemini API unavailable (SIMULATED 503 outage, bounded retries)**.
2. Click **Run failure scenario** → **⚠️ Incomplete review**.
> **Say:** "If any part fails, the review fails safe. It never passes by accident."

### ⑤ Real GitHub proof — 1 min   (Tab 2: https://github.com/Sidchav5/demo/pull/1)
1. **Conversation** tab: scroll to the **github-actions bot** comment, the same report as the dashboard, posted
   automatically on the pull request.
2. **Commits** tab: the first commit has a red ✗ (review FAIL); the fix commit has a green ✓ (automatic re-review PASS).
3. Open https://github.com/Sidchav5/demo/actions: the workflows **engineering-tests** and **engineering-review**
   ran automatically.
4. *(Optional, live)* Create a brand-new PR in front of the audience by following **GITHUB_LIVE_DEMO.md**.
   Use a second terminal and keep the dashboard running.

### ⑥ Close — 30 s
> **Say:** "Automation is necessary but not enough. A human must approve before merging. The bot can only comment;
> it can never approve or merge."

---

## STEP 4 — Finish

In the terminal press **Ctrl + C** to stop the dashboard. That's all.

---

## If something goes wrong

| Problem | Do this |
|---|---|
| Browser didn't open | open http://127.0.0.1:8501 yourself |
| "port 8501 is already in use" | a dashboard is already running: just open http://127.0.0.1:8501 |
| Gemini shows INCOMPLETE / no internet | say: "Gemini is unavailable, so the review fails safe," and continue: tests and static checks still work |
| You typed in the terminal by mistake | press Ctrl + C, then run `python start_demo.py` again |
| A page looks stuck | refresh the browser tab (F5) |

## Don't do during the demo
- Don't run git commands while the dashboard is running (switching branches removes the dashboard files).
- Don't use the dashboard's "Fetch from GitHub" button (GitHub's free API limit may be used up). Show the PR page instead.
- Don't merge anything on GitHub.

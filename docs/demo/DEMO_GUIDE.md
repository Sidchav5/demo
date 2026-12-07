# DEMO_GUIDE.md — live GitHub Pull Request demonstration (Sidchav5/demo)

> Combined UI + GitHub interview walkthrough: **DEMO_PLAYBOOK.md**

File-level details per case: **DEMO.md**. Streamlit walkthrough: **UI_DEMO_GUIDE.md**.

## Prerequisites (one-time, already verified on 2026-12-07 unless noted)
- Repo secret `GEMINI_API_KEY`; repo variables `ALLOW_EXTERNAL_LLM=true`, `GEMINI_MODEL=gemini-3.5-flash-lite` ✅
- Workflows on `main` ✅ (`engineering-tests`, `engineering-review`, `agent-self-tests`)
- **Branch protection on `main`** ⏳ *not yet configured* — do it before the interview (docs/GITHUB_SETUP.md §3):
  require PR + 1 approval, dismiss stale approvals, required checks `engineering-review` + `engineering-tests`,
  block force-push/deletion, no bypass. Without it, the merge button is NOT blocked (PR #1 was merged this way).

## Steps (PowerShell in VS Code / Antigravity, from the project folder)
```powershell
# 1. Branch from the protected base
git switch main; git pull
git switch -c feature/DEMO-102-wallet-risk

# 2-3. Introduce flaws (copy snippets from demo_cases or use the helper) and save
python scripts/demo.py apply 04_negative_amount      # wallet.py: amount validation removed
python scripts/demo.py apply 02_sql_injection        # adds demo_app/reports.py
#    optional extra in wallet.py: add `temp = 123` inside withdraw() (case 01, Ruff)

# 4-6. Stage, commit, push
git add demo_app
git commit -m "feat(wallet): DEMO-102 add balance report and simplify withdraw"
git push -u origin feature/DEMO-102-wallet-risk
```
7. Open the link printed by `git push` (or https://github.com/Sidchav5/demo/pulls → *New pull request*), base `main`,
   title `DEMO-102 ...`, **Create pull request** (not draft).
8. **Actions tab**: `engineering-tests` starts immediately; when it completes, `engineering-review` starts
   (workflow_run). ~1–2 minutes total.
9–12. **PR → Conversation**: bot comment *Engineering Review: FAIL* with worker table, severity counts and findings:
   Bandit B608 (security), Gemini AI candidates (logic), `engineering-tests` HIGH (failing tests, link to log).
   **Files changed** tab: inline comments on the exact lines.
13. Read the unified report: reviewed commit SHA, blocking reasons, "AI findings are unverified candidates".
14. Scroll to the merge box: checks failing → **merge blocked** (requires branch protection).
```powershell
# 15-16. Correct the code and push to the SAME branch
python scripts/demo.py restore                       # wallet.py restored, reports.py deleted
python scripts/demo.py apply 02_sql_injection --fixed  # keep the feature, but parameterised
git add -A demo_app
git commit -m "fix(wallet): DEMO-102 parameterise query and restore validation"
git push
```
17–18. Workflows re-run on the new head SHA; the **same** bot comment is updated (new SHA, new result).
19. Checks green: `engineering-tests` ✅, `engineering-review` ✅ PASS.
20. Merge box still says **Review required**: an independent human must approve (the author cannot self-approve;
   the bot only posts COMMENT reviews). Do **not** merge the demo PR.

## If something goes wrong
- `engineering-review` shows INCOMPLETE "external LLM disabled": the repo *variable* ALLOW_EXTERNAL_LLM is missing.
- Gemini 429/503: review is INCOMPLETE (fail closed). Re-run: Actions → engineering-review → *Re-run jobs*,
  or Actions → engineering-review → *Run workflow* with the PR number.
- No network: use the dashboard (deterministic workers) and say so.

## Five-minute interview script
| Time | Show | Say |
|---|---|---|
| 0:00 | README architecture | "3 components: 2 deterministic workers + 1 Gemini reviewer; a deterministic orchestrator and policy engine decide. GitHub is the UI." |
| 0:45 | `config/review_policy.yml` | "Critical/High block, Medium/Low advise, any incomplete required worker blocks. The LLM never decides." |
| 1:15 | Push flawed branch, open PR | "Triggered on opened/synchronize; tests run in a secretless read-only job; the reviewer runs trusted main code and reads PR files as data." |
| 2:15 | Bot comment + inline comments | "Each finding has source, severity, file/line, evidence and fix; AI findings are labelled unverified candidates; one comment updated in place, tied to the head SHA." |
| 3:15 | Merge box blocked → push fix | "Required checks + branch protection enforce the gate; new commit → automatic re-review." |
| 4:15 | Green checks, approval pending | "Passing automation is necessary, not sufficient: independent human approval; the agent can't approve or merge." |
| 4:40 | docs/SECURITY.md | "Secret gate before Gemini, redaction, prompt-injection containment, least privilege; residual risks documented." |

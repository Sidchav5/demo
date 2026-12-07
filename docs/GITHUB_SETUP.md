# GitHub setup for Sidchav5/demo

## Four kinds of configuration (do not mix them up)
| Kind | Where | Used by | Contains here |
|---|---|---|---|
| Local `.env` | your machine only (git-ignored) | `python -m agent.cli ...` | `GEMINI_API_KEY`, `GEMINI_MODEL`, `ALLOW_EXTERNAL_LLM`, `GITHUB_REPOSITORY` |
| Actions **secret** | Settings → Secrets and variables → Actions → *Secrets* | only the trusted `engineering-review` job | `GEMINI_API_KEY` (encrypted, masked in logs) |
| Actions **variable** | same page → *Variables* | `engineering-review` job | `ALLOW_EXTERNAL_LLM=true`, `GEMINI_MODEL=gemini-3.5-flash-lite` (not secret, visible) |
| `GITHUB_TOKEN` | generated automatically per workflow run | both workflows, scoped by `permissions:` | nothing to configure; expires when the job ends. No PAT needed. |

`engineering-tests` (runs PR code) gets **no secrets** and `contents: read` only.
`engineering-review` is triggered by `workflow_run` when `engineering-tests` completes for a PR (or manually via
*Actions → engineering-review → Run workflow* with a PR number). It gets the Gemini secret and `pull-requests: write`
+ `statuses: write`, but runs the **default-branch** code only and reads PR files through the API as data.
`pull_request_target` was the original design but GitHub restricts it on public repos by default; we chose not to
loosen that policy (observed: run 47799170226 `startup_failure`).

## 1. Secret and variables
Settings → Secrets and variables → Actions:
1. *Secrets* → **New repository secret** → `GEMINI_API_KEY` (and optionally `GEMINI_API_KEY_2`, `GEMINI_API_KEY_3`
   for credential failover). Only the trusted `engineering-review` job receives them.
2. *Variables* → **New repository variable** → `ALLOW_EXTERNAL_LLM` = `true`.
3. *Variables* → **New repository variable** → `GEMINI_MODEL` = `gemini-3.5-flash-lite`.

Without (1)/(2) the review still runs but reports Gemini as UNAVAILABLE/INCOMPLETE and the check fails (by design).

## 2. Actions settings
Settings → Actions → General:
- *Actions permissions*: allow actions (at least `actions/*`).
- *Workflow permissions*: **Read repository contents** (default read-only). Jobs request their own extra scopes.
- *Fork pull request workflows*: keep "Require approval for first-time contributors".

## 3. Branch protection for `main` (after the first PR run, so the checks appear in the list)
Settings → Branches → **Add branch ruleset** (or classic "Add rule") → target `main`:
- [x] Restrict deletions; [x] Block force pushes
- [x] Require a pull request before merging
  - Required approvals: **1**
  - [x] Dismiss stale pull request approvals when new commits are pushed
  - [x] Require approval of the most recent reviewable push
  - [x] Require review from Code Owners (optional; CODEOWNERS covers `.github/`, `agent/`, `config/`)
- [x] Require status checks to pass → add **`engineering-review`** and **`engineering-tests`**
  - [x] Require branches to be up to date before merging
- Bypass list: **empty** (do not add yourself/admins) — classic rule: [x] *Do not allow bypassing the above settings*.

Feature branches stay unprotected, so developers can push unfinished work.
Note: the PR author cannot approve their own PR — a second collaborator (Settings → Collaborators) is needed
to demonstrate the approval; otherwise the demo shows "Review required" with checks green.

## 4. Human adjudication of AI false positives (MVP: documented, not automated)
AI findings are *candidates*. If a maintainer judges a blocking AI finding to be a false positive:
1. Comment on the PR: finding ID, commit SHA, reason, evidence, expiry, reviewer name.
2. A maintainer other than the author approves the PR **and** records the exception in the PR comment.
3. Because `engineering-review` is a required check, merging still needs the issue fixed **or** an admin with
   audited bypass — which this setup deliberately disables. Production roadmap: a signed, SHA-bound exception
   file in a protected branch read by the policy engine (X09).

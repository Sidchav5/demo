# GitHub live demo: break the code, push, get a new PR, fix it

Use this while the Streamlit dashboard keeps running. Every round gives you a **new PR** on
`github.com/Sidchav5/demo`. The bot then posts **FAIL**. You fix the code, push again, and it re-reviews to **PASS**.

> **Two terminals.**
> - **Terminal 1** runs `python start_demo.py`. Don't touch it.
> - **Terminal 2** is for everything below.
>
> Never run `git switch` or `git checkout` in Terminal 1's folder, because the dashboard would stop working.
> Never click **Merge** on a demo PR.

---

## Option A: one command (fastest, nothing to edit)

Run in Terminal 2:

```powershell
cd D:\Attributics_Code_Review\AI_Code_Review_Spec
.\.venv\Scripts\python.exe scripts\pr_demo.py new 04_negative_amount
```

1. The browser opens GitHub's "Open a pull request" page with the title already filled in. Click **Create pull request**.
2. Wait about 2 minutes. You will see:
   - `engineering-tests` run first, then the `engineering-review` status turn red.
   - A bot comment: **Decision: FAIL**, with findings and inline comments.
3. The terminal printed a `fix` command. Copy it and run it, for example:
   ```powershell
   .\.venv\Scripts\python.exe scripts\pr_demo.py fix demo/04-negative-amount-101530 04_negative_amount
   ```
4. Wait about 2 minutes. The same PR re-reviews and the comment updates to **Decision: PASS**.

For the next round, run `new` again with any case below. Each run gives a new branch and a new PR.

| Case id | File | What's wrong | Bot result |
|---|---|---|---|
| `04_negative_amount` | wallet.py | `withdraw` no longer validates the amount, so a negative amount adds money | FAIL (tests + Gemini) |
| `05_missing_authorization` | wallet.py | `Wallet.withdraw` lost its owner check | FAIL (tests + Gemini CRITICAL `[INV-3]`) |
| `07_regression` | wallet.py | `withdraw` returns `balance + amount` | FAIL (tests) |
| `13_transfer_no_refund` | transfers.py | a failed credit no longer refunds the source | FAIL (refund test + Gemini `[INV-5]`) |
| `14_withdraw_breaks_callers` | wallet.py | `Wallet.withdraw` stops returning the balance, which breaks `transfers.py` | FAIL (transfer tests + Gemini **impact**, naming the broken caller) |
| `15_transfer_skips_authorization` | transfers.py | transfer debits on behalf of the owner, not the actor | FAIL (test + Gemini CRITICAL `[INV-3]`) |
| `02_sql_injection` | reports.py (new) | builds SQL with an f-string | FAIL (Ruff/Bandit) |
| `01_unused_variable` | wallet.py | unused local variable | PASS, with a MEDIUM advisory |
| `03_hardcoded_secret` | config.py (new) | fake API token | Gitleaks CRITICAL, and Gemini is **skipped** (the secret never leaves) |

Every PR also shows a **per-file test table** in the `engineering-tests` job summary (PR → Checks → engineering-tests → Summary).

---

## Option B: edit the code yourself (looks more "real")

### One-time setup (Terminal 2)

This creates a second folder for demo edits. The dashboard folder stays untouched.

```powershell
cd D:\Attributics_Code_Review\AI_Code_Review_Spec
git fetch origin
git worktree add -b demo/round-1 ..\demo-pr origin/main
cd ..\demo-pr
code demo_app\wallet.py
```

### 1. Make the wrong change

Pick one change in `D:\Attributics_Code_Review\demo-pr\demo_app\wallet.py` and save the file.

| Bug | What to change |
|---|---|
| **Negative amount** | In `def withdraw(balance, amount)`, delete the line `    validate_amount(amount)` |
| **Missing authorization** | In `class Wallet` → `def withdraw(self, actor, amount)`, delete the line `        self._authorize(actor)` |
| **Regression** | In `def withdraw(balance, amount)`, change `return balance - amount` to `return balance + amount` |
| **Breaks another module** | In `class Wallet` → `def withdraw(...)`, delete the last line `            return self.balance`. Tests in `test_transfers.py` fail, and Gemini names `transfers.py` as the broken caller |
| **Transfer without authorization** (file `demo_app/transfers.py`) | Change `src.withdraw(actor, amount)` to `src.withdraw(src.owner, amount)` |
| **Transfer loses money** (file `demo_app/transfers.py`) | Delete the `try:` / `except Exception:` refund block, keeping only `dst_balance = dst.deposit(dst.owner, amount)` |

### 2. Push and create the PR

```powershell
git add demo_app\wallet.py
git commit -m "demo: withdraw change"
git push -u origin demo/round-1
```

Git prints a link: `https://github.com/Sidchav5/demo/pull/new/demo/round-1`.
1. Open it and click **Create pull request**.
2. Wait about 2 minutes. You get **FAIL**, a red `engineering-review` status, and inline comments on the line you broke.

### 3. Fix it and push again

Undo your change (put the line back, or change `+` back to `-`), save, then:

```powershell
git commit -am "fix: restore withdraw logic"
git push
```

Wait about 2 minutes. The same PR re-reviews automatically and shows **PASS**.

### Next round (new PR again)

Still in `..\demo-pr`, run:

```powershell
git switch -c demo/round-2 origin/main
```

Then repeat steps 1–3, using `demo/round-2` in the push command (then `round-3`, and so on).

### Cleanup after the demo (optional)

```powershell
cd D:\Attributics_Code_Review\AI_Code_Review_Spec
git worktree remove ..\demo-pr
```

---

## What to say while it runs

- **Tests run in a job with no secrets.** The reviewer job never executes PR code. It reads the files as data.
- **Who sees what:**
  - Gemini sees only redacted code.
  - If a secret is found, Gemini is skipped.
  - AI findings are marked `AI_candidate`.
- **The bot never approves or merges.** It posts a status and a comment, and a human decides.
- **New pushes are reviewed automatically.** Each push gets a fresh review, the summary comment updates in place, and a stale result is never posted on a newer commit.

## If something looks stuck

- **No bot comment after 4 minutes.** Open the PR's **Checks** tab, or the repo's **Actions** tab, and look at `engineering-review`.
- **The bot shows `INCOMPLETE`.** A tool or Gemini was unavailable (quota/network). That's the fail-closed path, so show it as a feature.
- **`pr_demo.py fix` says `only demo/ branches can be updated`.** Copy the exact branch name the `new` command printed.

# Review context: synthetic wallet service

This file is given to the AI reviewer on every pull request, and serves as onboarding for human reviewers.
- The reviewer always reads the copy on the **protected `main` branch**, so a PR cannot change the rules it is judged by.
- Change the hand-written sections through a normal PR. A code owner must approve.
- Regenerate the module map with `python scripts/update_context.py`. The review reports a LOW finding
  (`context_drift`) when a PR adds public API that is not described here.

## 1. What the system does
A small in-memory wallet service used only to demonstrate the review framework (no real money, users or credentials).
It has four layers:
- **Wallet rules:** `wallet.py`
- **Account registry:** `accounts.py`
- **Transfers between owners:** `transfers.py`
- **Append-only audit ledger:** `ledger.py`

Amounts are **integer minor units** (paise/cents). There are no floats anywhere in money code.

## 2. How the modules work together
- **Opening an account:** `AccountRegistry.open(owner, initial_deposit)` creates the `Wallet`. It deposits the opening
  amount through `Wallet.deposit`, then records a `deposit` entry in the `Ledger`.
- **Transfer:** `transfers.transfer(registry, ledger, actor, source, target, amount)` works in this order:
  1. Validates the amount (`wallet.validate_amount`) and the transfer rules.
  2. Resolves **both** wallets before any money moves.
  3. Debits the source with `Wallet.withdraw(actor, …)`, which checks that the actor is the source owner and holds
     the source wallet's lock.
  4. Credits the target as a system credit.
  5. If the credit fails, refunds the source.
  6. Records `transfer_out` and `transfer_in` ledger entries using the balances returned by the wallet calls.
- `wallet.py` is the single source of truth for amount validation, authorization and locking. Other modules call it.
  They must never re-implement these rules or change `Wallet.balance` directly.

## 3. Business invariants (a change that breaks one is at least HIGH)
- **INV-1** A wallet balance is never negative.
- **INV-2** Amounts are positive `int`. `bool`, floats, strings, zero and negatives are rejected (`validate_amount`).
- **INV-3** Every `Wallet` method that changes money calls `self._authorize(actor)` first. Only the owner may move
  their money out.
- **INV-4** Every balance read-check-write happens inside that wallet's `_lock`.
- **INV-5** Money is conserved. A transfer either moves the full amount or leaves both balances unchanged, with a
  refund on failure.
- **INV-6** Every balance change made by the service layer (account opening, transfers) is recorded in the ledger.
  Ledger entries are append-only and immutable.
- **INV-7** A transfer must not exceed `MAX_TRANSFER` and must not target the source wallet.
- **INV-8** Only `transfers.py` may credit another owner's wallet (the system credit `dst.deposit(dst.owner, …)`).

## 4. Security rules
- No secrets, tokens or passwords in code. Configuration comes from the environment.
- No SQL or shell built from strings. No `eval`, `exec` or `pickle` on untrusted data. No `subprocess` with `shell=True`.
- Do not log owner names together with amounts. Error messages must not leak another owner's balance.

## 5. Testing rules
- Every module `demo_app/<name>.py` has `demo_app/tests/test_<name>.py`.
- A new or changed public function needs tests for:
  - the happy path;
  - invalid input (INV-2);
  - unauthorized actor (INV-3);
  - the boundary case (e.g. withdrawing the exact balance);
  - and, for money movement, conservation (INV-5).
- Coverage of `demo_app` must stay at or above 80 % (enforced by `engineering-tests`).

## 6. Module map
<!-- AUTO-GENERATED:MODULE-MAP:START (scripts/update_context.py) -->
| Module | Purpose | Depends on | Used by | Tests |
|---|---|---|---|---|
| `demo_app/accounts.py` | Account registry: the only place wallets are created and looked up (one wallet per owner). | ledger, wallet | transfers | test_accounts.py, test_transfers.py |
| `demo_app/ledger.py` | Append-only transaction ledger: the audit trail for every balance change made by the service layer. | — | accounts, transfers | test_accounts.py, test_ledger.py, test_transfers.py |
| `demo_app/transfers.py` | Money transfers between wallets. | accounts, ledger, wallet | — | test_transfers.py |
| `demo_app/wallet.py` | Synthetic wallet used only to demonstrate the AI code review framework. | — | accounts, transfers | test_accounts.py, test_transfers.py, test_wallet.py |

**`demo_app/accounts.py`** public API:
- `class AccountNotFound` — Raised when no wallet exists for the requested owner.
- `class AccountRegistry` — Creates wallets, records opening deposits in the ledger and resolves owners to wallets. Methods: `open(owner, initial_deposit), get(owner), owners()`

**`demo_app/ledger.py`** public API:
- `class LedgerError` — Raised when an entry would break a ledger invariant.
- `class Entry` — One immutable ledger line.
- `class Ledger` — Thread-safe, append-only list of entries. Entries can never be edited or removed. Methods: `record(owner, kind, amount, balance_after), entries(owner), last_balance(owner)`

**`demo_app/transfers.py`** public API:
- `class TransferError` — Raised when a transfer request breaks a transfer rule.
- `transfer(registry, ledger, actor, source, target, amount)` — Move amount from source to target on behalf of actor; return the source's new balance.

**`demo_app/wallet.py`** public API:
- `class WalletError` — Raised for invalid amounts or insufficient funds.
- `class AuthorizationError` — Raised when an actor tries to operate on a wallet they do not own.
- `validate_amount(amount)` — Return amount if it is a strictly positive int (bool rejected).
- `deposit(balance, amount)` — Return the new balance after depositing amount.
- `withdraw(balance, amount)` — Return the new balance after withdrawing amount (amount must be a positive int).
- `class Wallet` — A single-owner wallet with authorization and thread-safe updates. Methods: `deposit(actor, amount), withdraw(actor, amount)`
<!-- AUTO-GENERATED:MODULE-MAP:END -->

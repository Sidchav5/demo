"""Money transfers between wallets.

Synthetic demo code. Depends on accounts (owner lookup), wallet (amount rules, authorization, locking)
and ledger (audit trail). Flow: validate -> resolve both wallets -> debit source (authorized, locked)
-> credit target -> on credit failure refund the source -> record both ledger entries.
"""

from __future__ import annotations

from demo_app.accounts import AccountRegistry
from demo_app.ledger import Ledger
from demo_app.wallet import WalletError, validate_amount

MAX_TRANSFER = 5_000_000  # per-transfer limit in minor units (50,000.00)


class TransferError(WalletError):
    """Raised when a transfer request breaks a transfer rule."""


def transfer(registry: AccountRegistry, ledger: Ledger, actor: str, source: str, target: str,
             amount: int) -> int:
    """Move amount from source to target on behalf of actor; return the source's new balance."""
    validate_amount(amount)
    if amount > MAX_TRANSFER:
        raise TransferError("transfer limit exceeded")
    if source == target:
        raise TransferError("cannot transfer to the same wallet")
    src = registry.get(source)          # resolve BOTH wallets before any money moves
    dst = registry.get(target)
    src_balance = src.withdraw(actor, amount)      # authorizes actor as the source owner
    try:
        dst_balance = dst.deposit(dst.owner, amount)   # system credit on behalf of the recipient
    except Exception:
        src.deposit(src.owner, amount)               # compensate: money is never lost
        raise
    ledger.record(source, "transfer_out", amount, src_balance)
    ledger.record(target, "transfer_in", amount, dst_balance)
    return src_balance

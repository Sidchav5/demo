"""Append-only transaction ledger: the audit trail for every balance change made by the service layer.

Synthetic demo code. Amounts are integer minor units (paise/cents).
"""

from __future__ import annotations

import threading
from dataclasses import dataclass

KINDS = frozenset({"deposit", "withdraw", "transfer_out", "transfer_in"})


class LedgerError(ValueError):
    """Raised when an entry would break a ledger invariant."""


@dataclass(frozen=True)
class Entry:
    """One immutable ledger line."""

    seq: int
    owner: str
    kind: str
    amount: int
    balance_after: int


class Ledger:
    """Thread-safe, append-only list of entries. Entries can never be edited or removed."""

    def __init__(self) -> None:
        self._entries: list[Entry] = []
        self._lock = threading.Lock()

    def record(self, owner: str, kind: str, amount: int, balance_after: int) -> Entry:
        """Append an entry and return it. Rejects unknown kinds, invalid amounts and negative balances."""
        if kind not in KINDS:
            raise LedgerError(f"unknown entry kind: {kind}")
        if type(amount) is not int or amount <= 0:
            raise LedgerError("amount must be a positive int")
        if type(balance_after) is not int or balance_after < 0:
            raise LedgerError("balance can never be negative")
        with self._lock:
            entry = Entry(len(self._entries) + 1, owner, kind, amount, balance_after)
            self._entries.append(entry)
            return entry

    def entries(self, owner: str | None = None) -> tuple[Entry, ...]:
        """Return a read-only snapshot, optionally for one owner."""
        with self._lock:
            return tuple(e for e in self._entries if owner is None or e.owner == owner)

    def last_balance(self, owner: str) -> int | None:
        """Balance after the owner's most recent entry, or None if the owner has no entries."""
        owned = self.entries(owner)
        return owned[-1].balance_after if owned else None

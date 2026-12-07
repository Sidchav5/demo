"""Synthetic wallet used only to demonstrate the AI code review framework.

No real money, users or credentials. Amounts are integer minor units (e.g. paise/cents).
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field


class WalletError(ValueError):
    """Raised for invalid amounts or insufficient funds."""


class AuthorizationError(PermissionError):
    """Raised when an actor tries to operate on a wallet they do not own."""


def validate_amount(amount: int) -> int:
    """Return amount if it is a strictly positive int (bool rejected)."""
    if type(amount) is not int or amount <= 0:
        raise WalletError("invalid amount")
    return amount


def deposit(balance: int, amount: int) -> int:
    """Return the new balance after depositing amount."""
    return balance + validate_amount(amount)


def withdraw(balance: int, amount: int) -> int:
    """Return the new balance after withdrawing amount (amount must be a positive int)."""
    validate_amount(amount)
    if amount > balance:
        raise WalletError("insufficient funds")
    return balance - amount


@dataclass
class Wallet:
    """A single-owner wallet with authorization and thread-safe updates."""

    owner: str
    balance: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False, compare=False)

    def _authorize(self, actor: str) -> None:
        if actor != self.owner:
            raise AuthorizationError("actor is not the wallet owner")

    def deposit(self, actor: str, amount: int) -> int:
        self._authorize(actor)
        with self._lock:
            self.balance = deposit(self.balance, amount)
            return self.balance

    def withdraw(self, actor: str, amount: int) -> int:
        self._authorize(actor)
        with self._lock:
            self.balance = withdraw(self.balance, amount)
            return self.balance

    
    def can_withdraw(self, amount: int) -> bool:
        """Return True if amount is a valid positive int covered by the balance (read-only check)."""
        try:
            validate_amount(amount)
        except WalletError:
            return False
        return amount <= self.balance

    def transfer(self, actor: str, target: "Wallet", amount: int) -> int:
        """Move amount from this wallet to the target wallet and return the new balance."""
        self.balance = withdraw(self.balance, amount)
        target.balance += amount
        return self.balance
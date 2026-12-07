"""Account registry: the only place wallets are created and looked up (one wallet per owner).

Synthetic demo code. Depends on wallet (Wallet rules) and ledger (audit trail).
"""

from __future__ import annotations

import threading

from demo_app.ledger import Ledger
from demo_app.wallet import Wallet, WalletError


class AccountNotFound(KeyError):
    """Raised when no wallet exists for the requested owner."""


class AccountRegistry:
    """Creates wallets, records opening deposits in the ledger and resolves owners to wallets."""

    def __init__(self, ledger: Ledger) -> None:
        self.ledger = ledger
        self._wallets: dict[str, Wallet] = {}
        self._lock = threading.Lock()

    def open(self, owner: str, initial_deposit: int = 0) -> Wallet:
        """Open a wallet for a new owner, optionally with an opening deposit (recorded in the ledger)."""
        if not isinstance(owner, str) or not owner.strip():
            raise WalletError("owner must be a non-empty string")
        with self._lock:
            if owner in self._wallets:
                raise WalletError(f"wallet already exists for {owner}")
            wallet = Wallet(owner=owner)
            self._wallets[owner] = wallet
        if initial_deposit:
            balance = wallet.deposit(owner, initial_deposit)
            self.ledger.record(owner, "deposit", initial_deposit, balance)
        return wallet

    def get(self, owner: str) -> Wallet:
        """Return the owner's wallet or raise AccountNotFound."""
        with self._lock:
            try:
                return self._wallets[owner]
            except KeyError:
                raise AccountNotFound(owner) from None

    def owners(self) -> list[str]:
        """All owners, sorted."""
        with self._lock:
            return sorted(self._wallets)

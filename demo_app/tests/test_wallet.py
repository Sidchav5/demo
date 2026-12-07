import threading

import pytest

from demo_app.wallet import AuthorizationError, Wallet, WalletError, deposit, withdraw


def test_withdraw_success():
    assert withdraw(1000, 500) == 500


def test_withdraw_insufficient_funds():
    with pytest.raises(WalletError):
        withdraw(1000, 1500)


@pytest.mark.parametrize("amount", [-500, 0, True, 1.5, "10"])
def test_withdraw_rejects_invalid_amount(amount):
    with pytest.raises(WalletError):
        withdraw(1000, amount)


def test_deposit_success():
    assert deposit(100, 50) == 150


@pytest.mark.parametrize("amount", [-1, 0, False])
def test_deposit_rejects_invalid_amount(amount):
    with pytest.raises(WalletError):
        deposit(100, amount)


def test_wallet_owner_can_transact():
    w = Wallet(owner="alice", balance=100)
    assert w.deposit("alice", 50) == 150
    assert w.withdraw("alice", 120) == 30


def test_wallet_rejects_other_actor():
    w = Wallet(owner="alice", balance=100)
    with pytest.raises(AuthorizationError):
        w.withdraw("mallory", 10)
    with pytest.raises(AuthorizationError):
        w.deposit("mallory", 10)
    assert w.balance == 100


def test_concurrent_withdrawals_never_overdraw():
    w = Wallet(owner="alice", balance=100)
    errors = []

    def worker():
        try:
            w.withdraw("alice", 1)
        except WalletError as exc:
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(150)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert w.balance == 0
    assert len(errors) == 50

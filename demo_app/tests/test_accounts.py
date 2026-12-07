import pytest

from demo_app.accounts import AccountNotFound, AccountRegistry
from demo_app.ledger import Ledger
from demo_app.wallet import WalletError


def test_open_with_initial_deposit_records_ledger_entry():
    led = Ledger()
    reg = AccountRegistry(led)
    w = reg.open("alice", 500)
    assert w.balance == 500
    assert [(e.kind, e.amount, e.balance_after) for e in led.entries("alice")] == [("deposit", 500, 500)]


def test_open_without_deposit_has_zero_balance_and_no_entry():
    led = Ledger()
    w = AccountRegistry(led).open("bob")
    assert w.balance == 0
    assert led.entries("bob") == ()


def test_duplicate_owner_rejected():
    reg = AccountRegistry(Ledger())
    reg.open("alice")
    with pytest.raises(WalletError):
        reg.open("alice")


@pytest.mark.parametrize("owner", ["", "   ", None, 42])
def test_invalid_owner_rejected(owner):
    with pytest.raises(WalletError):
        AccountRegistry(Ledger()).open(owner)


def test_invalid_initial_deposit_rejected():
    with pytest.raises(WalletError):
        AccountRegistry(Ledger()).open("alice", -100)


def test_get_and_owners():
    reg = AccountRegistry(Ledger())
    reg.open("bob")
    reg.open("alice")
    assert reg.get("alice").owner == "alice"
    assert reg.owners() == ["alice", "bob"]
    with pytest.raises(AccountNotFound):
        reg.get("mallory")

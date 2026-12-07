import pytest

from demo_app.accounts import AccountNotFound, AccountRegistry
from demo_app.ledger import Ledger
from demo_app.transfers import MAX_TRANSFER, TransferError, transfer
from demo_app.wallet import AuthorizationError, WalletError


@pytest.fixture
def bank():
    led = Ledger()
    reg = AccountRegistry(led)
    reg.open("alice", 1000)
    reg.open("bob", 100)
    return reg, led


def balances(reg):
    return reg.get("alice").balance, reg.get("bob").balance


def test_transfer_moves_money_and_records_both_sides(bank):
    reg, led = bank
    assert transfer(reg, led, "alice", "alice", "bob", 300) == 700
    assert balances(reg) == (700, 400)
    assert [(e.owner, e.kind, e.balance_after) for e in led.entries()[-2:]] == [
        ("alice", "transfer_out", 700), ("bob", "transfer_in", 400)]


def test_transfer_of_entire_balance_is_allowed(bank):
    reg, led = bank
    transfer(reg, led, "alice", "alice", "bob", 1000)
    assert balances(reg) == (0, 1100)


def test_only_source_owner_can_transfer(bank):
    reg, led = bank
    with pytest.raises(AuthorizationError):
        transfer(reg, led, "mallory", "alice", "bob", 100)
    with pytest.raises(AuthorizationError):
        transfer(reg, led, "bob", "alice", "bob", 100)      # recipient cannot pull money
    assert balances(reg) == (1000, 100)


@pytest.mark.parametrize("amount", [0, -50, True, 2.5])
def test_invalid_amount_rejected(bank, amount):
    reg, led = bank
    with pytest.raises(WalletError):
        transfer(reg, led, "alice", "alice", "bob", amount)
    assert balances(reg) == (1000, 100)


def test_insufficient_funds_leaves_balances_unchanged(bank):
    reg, led = bank
    with pytest.raises(WalletError):
        transfer(reg, led, "alice", "alice", "bob", 1001)
    assert balances(reg) == (1000, 100)


def test_limit_and_same_wallet_rules(bank):
    reg, led = bank
    with pytest.raises(TransferError):
        transfer(reg, led, "alice", "alice", "bob", MAX_TRANSFER + 1)
    with pytest.raises(TransferError):
        transfer(reg, led, "alice", "alice", "alice", 10)
    assert balances(reg) == (1000, 100)


def test_unknown_target_does_not_debit_source(bank):
    reg, led = bank
    with pytest.raises(AccountNotFound):
        transfer(reg, led, "alice", "alice", "nobody", 100)
    assert reg.get("alice").balance == 1000


def test_failed_credit_refunds_source(bank, monkeypatch):
    reg, led = bank
    entries_before = len(led.entries())

    def broken_deposit(actor, amount):
        raise RuntimeError("credit failed")

    monkeypatch.setattr(reg.get("bob"), "deposit", broken_deposit)
    with pytest.raises(RuntimeError):
        transfer(reg, led, "alice", "alice", "bob", 200)
    assert balances(reg) == (1000, 100)                 # total money conserved
    assert len(led.entries()) == entries_before         # nothing recorded for a failed transfer


def test_total_money_is_conserved(bank):
    reg, led = bank
    for amount in (10, 250, 5):
        transfer(reg, led, "alice", "alice", "bob", amount)
    transfer(reg, led, "bob", "bob", "alice", 60)
    assert sum(balances(reg)) == 1100

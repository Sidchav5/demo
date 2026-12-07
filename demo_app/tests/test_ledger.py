import threading

import pytest

from demo_app.ledger import Ledger, LedgerError


def test_record_assigns_increasing_sequence():
    led = Ledger()
    first = led.record("alice", "deposit", 100, 100)
    second = led.record("alice", "withdraw", 40, 60)
    assert (first.seq, second.seq) == (1, 2)
    assert led.last_balance("alice") == 60


@pytest.mark.parametrize("kind", ["refund", "", "DEPOSIT"])
def test_record_rejects_unknown_kind(kind):
    with pytest.raises(LedgerError):
        Ledger().record("alice", kind, 10, 10)


@pytest.mark.parametrize("amount", [0, -5, True, 1.5])
def test_record_rejects_invalid_amount(amount):
    with pytest.raises(LedgerError):
        Ledger().record("alice", "deposit", amount, 10)


def test_record_rejects_negative_balance():
    with pytest.raises(LedgerError):
        Ledger().record("alice", "withdraw", 10, -1)


def test_entries_are_filtered_and_read_only():
    led = Ledger()
    led.record("alice", "deposit", 100, 100)
    led.record("bob", "deposit", 50, 50)
    assert [e.owner for e in led.entries("bob")] == ["bob"]
    assert isinstance(led.entries(), tuple)
    with pytest.raises(AttributeError):
        led.entries()[0].amount = 1          # frozen entries cannot be edited
    assert led.last_balance("carol") is None


def test_concurrent_records_get_unique_sequence_numbers():
    led = Ledger()
    threads = [threading.Thread(target=led.record, args=("alice", "deposit", 1, 1)) for _ in range(100)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(e.seq for e in led.entries()) == list(range(1, 101))

"""Repository-context engine: module map, related files, prompt budget, drift check."""

from pathlib import Path

from agent.config import ROOT
from agent.context import (context_drift, load_project_context, parse_module, refreshed_context,
                           related_context, render_module_map, scan_package)
from agent.llm_worker import build_prompt, run_llm

WALLET = (ROOT / "demo_app" / "wallet.py").read_text(encoding="utf-8")


class CaptureClient:
    def __init__(self):
        self.prompt = ""

    def generate(self, prompt):
        self.prompt = prompt
        return '{"summary": "ok", "findings": []}'


def test_committed_context_file_is_up_to_date(policy):
    current, fresh = refreshed_context(ROOT, policy)
    assert current.replace("\r\n", "\n") == fresh.replace("\r\n", "\n"), \
        "run `python scripts/update_context.py` and commit config/review_context.md"


def test_parse_module_lists_public_api_and_local_imports():
    info = parse_module("demo_app/transfers.py",
                        (ROOT / "demo_app/transfers.py").read_text(encoding="utf-8"), "demo_app")
    assert {"transfer", "TransferError"} <= info.names
    assert {"demo_app.accounts", "demo_app.ledger", "demo_app.wallet"} <= info.imports
    assert parse_module("x.py", "def broken(:\n", "demo_app") is None


def test_module_map_shows_dependencies_and_tests():
    rendered = render_module_map(scan_package(ROOT, "demo_app"))
    row = next(line for line in rendered.splitlines() if line.startswith("| `demo_app/wallet.py`"))
    assert "accounts, transfers" in row and "test_wallet.py" in row


def test_related_context_ranks_callers_then_tests(policy):
    related, metrics = related_context({"demo_app/wallet.py": WALLET}, policy)
    paths = list(related)
    assert paths.index("demo_app/accounts.py") < paths.index("demo_app/tests/test_wallet.py")
    assert "demo_app/wallet.py" not in related              # the changed file itself is not repeated
    assert related["demo_app/transfers.py"][0].startswith("calls demo_app.wallet")
    assert metrics["related_chars"] <= policy["context"]["max_related_chars"]


def test_related_context_uses_outlines_when_budget_is_small(policy):
    related, metrics = related_context({"demo_app/wallet.py": WALLET}, policy, budget=900)
    assert metrics["related_chars"] <= 900
    assert metrics["related_outlined"] or metrics["related_skipped"]
    for _, text in related.values():
        assert text.startswith("# outline of") or len(text) <= 900


def test_related_files_with_secrets_are_skipped(policy, tmp_path):
    pkg = tmp_path / "demo_app"
    pkg.mkdir()
    (pkg / "core.py").write_text('"""Core."""\ndef f():\n    return 1\n', encoding="utf-8")
    token = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"
    (pkg / "caller.py").write_text(f'from demo_app.core import f\nTOKEN = "{token}"\n', encoding="utf-8")
    related, metrics = related_context({"demo_app/core.py": "def f():\n    return 2\n"}, policy, tmp_path)
    assert "demo_app/caller.py" not in related
    assert "demo_app/caller.py" in metrics["related_skipped"]


def test_prompt_contains_context_sections_in_trust_order(policy):
    client = CaptureClient()
    ctx = load_project_context(policy)
    related, _ = related_context({"demo_app/wallet.py": WALLET}, policy)
    w = run_llm({"demo_app/wallet.py": WALLET}, policy, pr_title="t", client=client,
                project_context=ctx, related=related)
    p = client.prompt
    assert w.status.value == "COMPLETE"
    assert "INV-3" in p and "<related_code file=\"demo_app/transfers.py\"" in p
    assert p.index("<project_context") < p.index("<related_code") < p.index("<untrusted_pr_metadata>") \
        < p.index("<untrusted_code")
    assert w.metrics["related_files_sent"] and w.metrics["context_chars"] > 0


def test_context_never_pushes_prompt_over_the_limit(policy):
    small = {**policy, "llm": {**policy["llm"], "max_input_chars": 6000}}
    client = CaptureClient()
    related = {f"demo_app/m{i}.py": ("calls x", "x = 1\n" * 300) for i in range(5)}
    w = run_llm({"demo_app/wallet.py": WALLET}, small, client=client,
                project_context="RULE\n" * 5000, related=related)
    assert w.status.value == "COMPLETE"
    assert len(client.prompt) <= 6000 + 200          # +200: the JSON-repair suffix is never added here
    assert w.metrics["related_files_dropped_for_size"]


def test_oversized_pr_itself_is_still_incomplete(policy):
    small = {**policy, "llm": {**policy["llm"], "max_input_chars": 500}}
    w = run_llm({"demo_app/wallet.py": WALLET}, small, client=CaptureClient(), project_context="x")
    assert w.status.value == "INCOMPLETE" and "too large" in w.message


def test_drift_flags_new_public_api_only(policy):
    changed = WALLET + "\n\ndef apply_fee(balance: int) -> int:\n    return balance - 1\n"
    w = context_drift({"demo_app/wallet.py": changed}, policy)
    assert len(w.findings) == 1
    f = w.findings[0]
    assert "apply_fee" in f.description and f.severity.value == "LOW"
    assert "deposit" not in f.description                   # existing API is not reported
    assert not context_drift({"demo_app/wallet.py": WALLET}, policy).findings


def test_drift_detects_new_method_even_if_name_exists_elsewhere(policy):
    changed = WALLET + ("\n    def transfer(self, actor: str, target: str, amount: int) -> int:\n"
                        "        return 0\n")
    w = context_drift({"demo_app/wallet.py": changed}, policy)
    assert w.findings and "Wallet.transfer" in w.findings[0].description


def test_drift_accepts_context_updated_in_same_pr(policy):
    changed = WALLET + "\n\ndef apply_fee(balance: int) -> int:\n    return balance - 1\n"
    pr_ctx = load_project_context(policy).replace(
        "**`demo_app/wallet.py`** public API:\n", "**`demo_app/wallet.py`** public API:\n- `apply_fee(balance)`\n")
    assert not context_drift({"demo_app/wallet.py": changed}, policy, pr_context=pr_ctx).findings


def test_build_prompt_without_context_is_backward_compatible():
    p = build_prompt({"a.py": "x = 1\n"}, "t", "b")
    assert "<project_context" not in p and "<related_code" not in p and "<untrusted_code file=\"a.py\"" in p


def test_context_disabled_in_policy(policy, tmp_path):
    off = {**policy, "context": {**policy["context"], "enabled": False}}
    assert load_project_context(off) == ""
    assert Path(ROOT / off["context"]["file"]).exists()

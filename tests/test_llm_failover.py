"""Credential failover for the Gemini worker (mocked; no network, no real keys)."""

import json

import pytest

from agent import llm_worker
from agent.llm_worker import (CredentialError, LLMUnavailable, TransientLLMError, classify_api_error,
                              configured_credentials, run_llm)
from agent.schemas import WorkerStatus

CODE = {"demo_app/wallet.py": "def withdraw(b, a):\n    return b - a\n"}
VALID = json.dumps({"summary": "ok", "findings": []})


class Fake:
    def __init__(self, *responses):
        self.responses, self.calls = list(responses), 0

    def generate(self, prompt):
        self.calls += 1
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def go(policy, *clients, sleeps=None):
    rec = sleeps if sleeps is not None else []
    return run_llm(CODE, policy, clients=list(clients), sleep=rec.append)


def bad_key():
    return CredentialError("Gemini API 400 INVALID_ARGUMENT: credential rejected")


def test_primary_succeeds_and_no_further_calls(policy):
    p, f2 = Fake(VALID), Fake(VALID)
    r = go(policy, ("Primary", p), ("Fallback 2", f2))
    assert r.status == WorkerStatus.COMPLETE and r.metrics["active_credential"] == "Primary"
    assert (p.calls, f2.calls) == (1, 0) and r.metrics["credentials_configured"] == 2


def test_invalid_primary_falls_back(policy):
    r = go(policy, ("Primary", Fake(bad_key())), ("Fallback 2", Fake(VALID)))
    assert r.status == WorkerStatus.COMPLETE and r.metrics["active_credential"] == "Fallback 2"
    assert r.metrics["credential_failures"][0].startswith("Primary")


def test_second_fails_third_succeeds(policy):
    r = go(policy, ("Primary", Fake(bad_key())), ("Fallback 2", Fake(bad_key())), ("Fallback 3", Fake(VALID)))
    assert r.status == WorkerStatus.COMPLETE and r.metrics["active_credential"] == "Fallback 3"
    assert r.metrics["attempts"] == 3


def test_all_credentials_fail_is_incomplete(policy):
    r = go(policy, ("Primary", Fake(bad_key())), ("Fallback 2", Fake(bad_key())), ("Fallback 3", Fake(bad_key())))
    assert r.status == WorkerStatus.INCOMPLETE and "all 3 configured credential(s)" in r.message


def test_shared_quota_does_not_rotate(policy):
    q = TransientLLMError("Gemini API 429: RESOURCE_EXHAUSTED", 429)
    p, f2 = Fake(q, q, q, q), Fake(VALID)
    sleeps = []
    r = go(policy, ("Primary", p), ("Fallback 2", f2), sleeps=sleeps)
    assert r.status == WorkerStatus.INCOMPLETE and "not rotated" in r.message
    assert f2.calls == 0 and p.calls == 3 and sleeps == [2, 6]


def test_retry_after_is_honoured_and_bounded(policy):
    r = go(policy, ("Primary", Fake(TransientLLMError("429", 429, retry_after=5), VALID)), sleeps=(s := []))
    assert r.status == WorkerStatus.COMPLETE and s == [5]
    r = go(policy, ("Primary", Fake(TransientLLMError("429", 429, retry_after=120))))
    assert r.status == WorkerStatus.INCOMPLETE and "budget" in r.message


def test_transient_timeout_then_success_same_key(policy):
    p, f2 = Fake(TransientLLMError("network error: ReadTimeout"), VALID), Fake(VALID)
    r = go(policy, ("Primary", p), ("Fallback 2", f2))
    assert r.status == WorkerStatus.COMPLETE and f2.calls == 0 and r.metrics["retries"] == 1


def test_permanent_error_stops_without_fallback(policy):
    f2 = Fake(VALID)
    r = go(policy, ("Primary", Fake(LLMUnavailable("Gemini API error 404: NOT_FOUND"))), ("Fallback 2", f2))
    assert r.status == WorkerStatus.ERROR and f2.calls == 0


def test_invalid_structured_response(policy):
    r = go(policy, ("Primary", Fake("nope", '{"x":')), ("Fallback 2", Fake(VALID)))
    assert r.status == WorkerStatus.INCOMPLETE and "invalid structured output" in r.message


def test_missing_optional_fallbacks_and_dedup(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k-primary")
    monkeypatch.setenv("GEMINI_API_KEY_2", "")
    monkeypatch.setenv("GEMINI_API_KEY_3", "k-primary")          # duplicate of primary -> ignored
    assert [lb for lb, _ in configured_credentials()] == ["Primary"]
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY_2", "k2")
    monkeypatch.setenv("GEMINI_API_KEY_3", "")
    assert [lb for lb, _ in configured_credentials()] == ["Fallback 2"]


def test_external_llm_disabled_makes_no_client(monkeypatch, policy):
    monkeypatch.setenv("ALLOW_EXTERNAL_LLM", "false")
    monkeypatch.setattr(llm_worker, "GeminiClient", lambda *a: pytest.fail("client must not be created"))
    assert run_llm(CODE, policy).status == WorkerStatus.INCOMPLETE


def test_keys_never_in_result(monkeypatch, policy):
    monkeypatch.setenv("ALLOW_EXTERNAL_LLM", "true")
    monkeypatch.setenv("GITHUB_REPOSITORY", "Sidchav5/demo")
    monkeypatch.setenv("GEMINI_API_KEY", "SECRETKEYVALUE-1")
    monkeypatch.setenv("GEMINI_API_KEY_2", "SECRETKEYVALUE-2")

    class Rejecting:
        def __init__(self, key, s):
            pass

        def generate(self, prompt):
            raise CredentialError("Gemini API 403 PERMISSION_DENIED: credential rejected")
    monkeypatch.setattr(llm_worker, "GeminiClient", Rejecting)
    r = run_llm(CODE, policy)
    assert r.status == WorkerStatus.INCOMPLETE and "SECRETKEYVALUE" not in r.model_dump_json()


@pytest.mark.parametrize("code,status,msg,kind", [
    (400, "INVALID_ARGUMENT", "API key not valid. Please pass a valid API key.", "credential"),
    (403, "PERMISSION_DENIED", "", "credential"), (429, "RESOURCE_EXHAUSTED", "", "transient"),
    (503, "UNAVAILABLE", "", "transient"), (404, "NOT_FOUND", "model not found", "permanent"),
    (400, "INVALID_ARGUMENT", "Request contains an invalid argument.", "permanent")])
def test_error_classification(code, status, msg, kind):
    assert classify_api_error(code, status, msg) == kind

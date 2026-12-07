"""Integration tests: orchestrator + CI entry point with fake GitHub / fake LLM (no network)."""

import json
from pathlib import Path

import pytest

from agent import ci_review
from agent.diff import ChangedFile, added_lines
from agent.orchestrator import ReviewInput, review

FIX = Path(__file__).parent / "fixtures"
PATCH = "@@ -1,3 +1,4 @@\n line1\n-old\n+new2\n+new3\n line4\n"


class FakeLLM:
    def __init__(self, findings=()):
        self.findings, self.calls = list(findings), 0

    def generate(self, prompt):
        self.calls += 1
        return json.dumps({"summary": "s", "findings": self.findings})


def test_added_lines_parser():
    assert added_lines(PATCH) == {2, 3}
    assert added_lines("") == set()


def mk_input(name, path="demo_app/wallet.py", status="added"):
    text = (FIX / f"{name}.txt").read_text()
    return ReviewInput(repo="Sidchav5/demo", pr_number=7, head_sha="h" * 40, base_sha="b" * 40,
                       files=[ChangedFile(path=path, status=status,
                                          added_lines=set(range(1, len(text.splitlines()) + 1)))],
                       contents={path: text})


def test_full_pipeline_normalises_and_dedups(policy):
    llm = FakeLLM([{"file": "demo_app/wallet.py", "line": 5, "category": "security", "severity": "HIGH",
                    "title": "SQL injection", "explanation": "string concat", "evidence": "query =",
                    "recommendation": "use params", "confidence": "high"}])
    r = review(mk_input("sql_injection"), policy, llm_client=llm)
    assert llm.calls == 1
    sql = [f for f in r.findings if f.line == 5 and f.category == "security"]
    assert len(sql) == 1 and sql[0].source == "bandit" and "gemini" in sql[0].also_reported_by
    assert r.decision.value == "FAIL" and r.head_sha == "h" * 40


def test_secret_blocks_gemini_and_fails(policy):
    llm = FakeLLM()
    r = review(mk_input("hardcoded_secret"), policy, llm_client=llm)
    assert llm.calls == 0
    g = next(w for w in r.workers if w.worker == "gemini")
    assert g.status.value == "INCOMPLETE" and "Gitleaks" in g.message
    assert r.decision.value == "INCOMPLETE"
    assert "DEMO_ONLY_FAKE" not in r.model_dump_json()


def test_mandatory_llm_failure_never_passes(policy):
    r = review(mk_input("unused_import"), policy, simulate_llm="outage")
    assert r.decision.value == "INCOMPLETE"


def test_unchanged_lines_are_filtered(policy):
    inp = mk_input("unused_import", status="modified")
    inp.files[0].added_lines = {5}                # only `temp = 123` changed
    r = review(inp, policy, llm_client=FakeLLM())
    rules = {f.rule_id for f in r.findings if f.source == "ruff"}
    assert rules == {"F841"}                      # F401 on line 1 is pre-existing


def test_clean_change_passes(policy):
    text = Path("demo_app/wallet.py").read_text()
    inp = ReviewInput(repo="Sidchav5/demo", files=[ChangedFile("demo_app/wallet.py", "added")],
                      contents={"demo_app/wallet.py": text})
    r = review(inp, policy, llm_client=FakeLLM())
    assert r.decision.value == "PASS", r.incomplete_checks + r.blocking_reasons


def test_path_traversal_rejected(policy):
    inp = ReviewInput(repo="r", files=[ChangedFile("../evil.py", "added")], contents={"../evil.py": "x=1\n"})
    r = review(inp, policy, llm_client=FakeLLM())
    assert r.decision.value == "INCOMPLETE"


# ---------------- CI entry point with fake GitHub ----------------
class FakeGH:
    def __init__(self, repo, heads, fork=False, text="x = 1\n", tests="success"):
        self.repo, self.heads, self.fork, self.text, self.tests = repo, list(heads), fork, text, tests
        self.statuses, self.comments, self.reviews = [], [], []

    def pull(self, n):
        h = self.heads.pop(0) if len(self.heads) > 1 else self.heads[0]
        head_repo = {"full_name": "someone/fork" if self.fork else self.repo}
        return {"number": n, "title": "t", "body": "", "head": {"sha": h, "repo": head_repo},
                "base": {"sha": "b" * 40, "repo": {"full_name": self.repo}}}

    def pull_files(self, n):
        return [ChangedFile("demo_app/wallet.py", "modified", "@@ -1 +1 @@\n+x = 1", {1})]

    def file_content(self, path, ref):
        return self.text if path.endswith(".py") else None

    def set_status(self, sha, state, desc, ctx="engineering-review", url=None):
        self.statuses.append((sha, state, desc))

    def upsert_comment(self, n, marker, body):
        self.comments.append(body)
        return "created"

    def inline_review(self, n, sha, comments):
        self.reviews.append(comments)

    def check_runs(self, sha, name):
        return [{"status": "completed", "conclusion": self.tests, "html_url": "u", "started_at": "1"}]


@pytest.fixture
def ci(monkeypatch, tmp_path):
    monkeypatch.setenv("GITHUB_REPOSITORY", "Sidchav5/demo")
    monkeypatch.setenv("ALLOW_EXTERNAL_LLM", "false")

    def go(fake, *extra):
        monkeypatch.setattr(ci_review, "GitHubClient", lambda repo: fake)
        return ci_review.main(["--pr", "7", "--out", str(tmp_path), *extra])
    return go


def test_ci_publishes_on_head_sha_and_blocks_incomplete(ci):
    fake = FakeGH("Sidchav5/demo", ["a" * 40])
    rc = ci(fake)
    assert rc == 1
    assert fake.statuses[0][1] == "pending" and fake.statuses[-1][:2] == ("a" * 40, "failure")
    assert "a" * 12 in fake.comments[0] and "INCOMPLETE" in fake.comments[0]


def test_ci_discards_stale_result(ci):
    fake = FakeGH("Sidchav5/demo", ["a" * 40, "c" * 40])
    ci(fake)
    assert fake.comments == []
    assert all(s[1] != "success" for s in fake.statuses)
    assert fake.statuses[-1][1] == "error"


def test_ci_stale_event_sha_exits_quietly(ci):
    fake = FakeGH("Sidchav5/demo", ["a" * 40])
    assert ci(fake, "--expected-sha", "d" * 40) == 0 and fake.statuses == []


def test_ci_fork_pr_refused(ci):
    fake = FakeGH("Sidchav5/demo", ["a" * 40], fork=True)
    assert ci(fake) == 2 and fake.statuses[-1][1] == "error"


def test_ci_failed_tests_block(ci, monkeypatch):
    monkeypatch.setenv("ALLOW_EXTERNAL_LLM", "false")
    fake = FakeGH("Sidchav5/demo", ["a" * 40], tests="failure")
    ci(fake)
    assert "engineering-tests" in fake.comments[0] and fake.statuses[-1][1] == "failure"


def test_ci_pass_when_everything_completes(ci, monkeypatch):
    from agent import orchestrator
    real = orchestrator.run_llm
    monkeypatch.setattr(orchestrator, "run_llm", lambda *a, **k: real(*a, **{**k, "client": FakeLLM()}))
    fake = FakeGH("Sidchav5/demo", ["a" * 40], tests="success")
    assert ci(fake) == 0 and fake.statuses[-1][1] == "success"


def test_added_file_diff_not_duplicated_in_llm_prompt(policy):
    class Capture(FakeLLM):
        def generate(self, prompt):
            self.prompt = prompt
            return super().generate(prompt)
    text = "def f(x):\n    return x\n"
    patch = "@@ -0,0 +1,2 @@\n+def f(x):\n+    return x"
    llm = Capture()
    inp = ReviewInput(repo="Sidchav5/demo", files=[ChangedFile("demo_app/new.py", "added", patch, {1, 2})],
                      contents={"demo_app/new.py": text})
    review(inp, policy, llm_client=llm)
    assert 'kind="unified_diff"' not in llm.prompt and 'kind="full_file_numbered"' in llm.prompt


def test_docs_lines_do_not_count_towards_oversize(monkeypatch, policy):
    files = [ChangedFile("docs/big.md", "added", "", set(range(1, 5000))),
             ChangedFile("demo_app/wallet.py", "modified", "@@ -1 +1 @@\n+x = 1", {1})]

    class G(FakeGH):
        def pull_files(self, n):
            return files
    gh = G("Sidchav5/demo", ["a" * 40])
    inp = ci_review.build_input(gh, gh.pull(7), policy)
    assert not any("oversized" in n for n in inp.extra_incomplete)

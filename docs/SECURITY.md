# Security model

## Trust boundaries
| Zone | Runs | Gets | Never gets |
|---|---|---|---|
| `engineering-tests` job | **untrusted** PR code (tests) | `contents: read`, no persisted credentials | secrets, write token |
| `engineering-review` job | **trusted** main-branch reviewer | `GEMINI_API_KEY`, `pull-requests: write`, `statuses: write` | PR code execution, PR configs, PR dependencies |
| Gemini | text in, JSON out | redacted synthetic code | tools, shell, GitHub access, merge rights |
| Local dashboard | 127.0.0.1 only | `.env` (key never displayed) | network exposure; execution of edited code |

## Controls (N01–N03, N15)
- Reviewer checks out the default branch only; PR files are downloaded through the REST API and written to a temp
  directory as data (path-traversal guard). Scanners use trusted configs (`--config` from main). No `shell=True`;
  fixed argument arrays; credentials scrubbed from child-process environments.
- Fork PRs: refused (status `error`, manual review), no Gemini call.
- Data gate before Gemini: opt-in flag (`ALLOW_EXTERNAL_LLM`), repository allowlist, Gitleaks result and regex
  detection — any detected secret or failed scan ⇒ no outbound call. Everything sent (title, body, diff, files) is redacted.
- LLM output: Pydantic schema; files must be among the reviewed files; out-of-range lines nulled; one repair attempt;
  findings are `AI_candidate`; the decision is computed by `agent/policy.py`, never by the model.
- Report output escapes HTML/markdown tables and neutralises `@mentions`.
- Least privilege: top-level `permissions: {}`; per-job scopes; actions pinned to commit SHAs; Gitleaks checksum-pinned.
- The agent only creates COMMENT reviews and commit statuses: no approve/merge/deploy API calls exist in the code.
- `.env` git-ignored; `.env.example` placeholders only; no real keys in tracked files (verified with `git grep` and Gitleaks).

## Prompt injection — containment, not elimination
Code and PR text are wrapped as `<untrusted_code>` / `<untrusted_pr_metadata>` and the system prompt tells the model to
report embedded instructions as findings. Even if the model is manipulated (e.g. returns no findings), it cannot:
grant itself permissions (no tools), change the policy (YAML on protected main), override deterministic workers or
tests, or approve/merge. Observed: one run flagged the injection comment as CRITICAL; another run (case 10) did not
mention it, but the decision was still FAIL from tests. **Residual risk:** a manipulated model can *miss* issues
(false negatives); deterministic checks and human review remain mandatory.

## Human adjudication of AI false positives (X09)
MVP: documented process in docs/GITHUB_SETUP.md §4 (PR comment with finding ID, SHA, reason, evidence, expiry,
reviewer; independent approver). No automated override exists. Roadmap: signed SHA-bound exception file read by the policy engine.

## Known limitations
- Free-tier Gemini may use submitted content: only synthetic demo code is allowed; redaction is not a confidentiality guarantee.
- Regex/Gitleaks secret detection can miss novel formats.
- Branch protection must be configured by the owner (not yet enabled on Sidchav5/demo at time of writing).
- `workflow_run` review reads the tests job's conclusion only (treated as untrusted data; no artifacts are consumed).

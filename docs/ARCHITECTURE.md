# Architecture

```mermaid
flowchart TD
  PR[PR opened / reopened / synchronize / ready] --> T[engineering-tests<br/>secretless, contents:read<br/>pytest + coverage gate]
  T -- workflow_run completed --> O[engineering-review<br/>trusted main-branch code]
  O --> F[Fetch PR metadata + changed files via REST<br/>bound to head SHA, paginated]
  F --> S[1 Static & security worker<br/>Ruff · Bandit · Gitleaks · pip-audit<br/>concurrent, trusted configs]
  S --> G{Secret gate<br/>Gitleaks + redaction}
  G -- secret / scan failed --> X[Gemini skipped -> INCOMPLETE]
  G -- clean --> L[3 Gemini contextual reviewer<br/>sanitised diff + files, JSON schema]
  T -. check result .-> P
  S --> P[Deterministic policy engine<br/>normalise · filter to changed lines · dedup · severity policy]
  L --> P
  X --> P
  P --> R[Markdown + JSON report]
  R --> C[Summary comment upsert + inline COMMENT review + commit status engineering-review]
  C --> B[Branch protection: required checks + independent approval]
  B --> M[Authorised maintainer merges]
```

## Components (B10: static checks vs AI reasoning)
| Component | Module | LLM | Responsibility | Output verification |
|---|---|---|---|---|
| Orchestrator | `agent/orchestrator.py`, `agent/ci_review.py` | no | inputs, temp workspace, ordering, secret gate, stale-SHA, publishing | deterministic |
| 1 Static & security | `agent/static_worker.py` | no | standards, unused code, syntax, insecure patterns, secrets, dependency CVEs | `deterministic` |
| 2 Tests & coverage | `agent/test_worker.py` + `engineering-tests` job | no | regressions, failed tests, coverage threshold, timeouts | `deterministic` |
| 3 Contextual reviewer | `agent/llm_worker.py` | **Gemini** | logic, authorization, concurrency, error handling, edge cases, maintainability, duplication, impact, missing tests | `AI_candidate` |
| Policy engine | `agent/policy.py` + `config/review_policy.yml` | no | dedup, severity → block/advisory, completeness ⇒ PASS/FAIL/INCOMPLETE | deterministic |
| Repository context | `agent/context.py` + `config/review_context.md` | no | project rules, module map, related unchanged files (callers, tests, imports), context-drift check | deterministic |
| Report | `agent/report.py`, `agent/test_report.py` | no | Markdown (escaped) + JSON; per-test-file results | — |
| Local CLI / dashboard | `agent/cli.py`, `app.py`, `agent/playground.py` | — | local demonstration | — |

## Repository context for the AI reviewer
The Gemini prompt is assembled in trust order:

| Block | Source | Trust |
|---|---|---|
| `<project_context>` | `config/review_context.md` | Reviewed reference from main |
| `<related_code>` | Unchanged callers, tests and imports | Read-only reference from main |
| `<untrusted_pr_metadata>` | PR title and description | Untrusted data |
| `<untrusted_code>` | Diff and full numbered changed files | Untrusted data |

How it is kept safe and in size:
- **Size:** the PR itself is never truncated. Optional context is trimmed to fit `llm.max_input_chars`: related files are dropped first, then the context is shortened.
- **Secrets:** context passes the same secret detection and redaction as the PR code. Related files containing a possible secret are skipped.
- **Freshness:** the module map is generated from the AST (`scripts/update_context.py`).
  - New public API that is not described gets a LOW `context_drift` advisory.
  - If the PR updates the context file itself, that version is used for the drift check only; the prompt keeps main's version.
- **Findings:** Gemini cites violated invariants as `[INV-n]` in its findings.

## Technology choices (B16)
| Need | Choice | Why | Trade-off |
|---|---|---|---|
| Runtime / trigger | GitHub Actions (`pull_request` + `workflow_run`) | no server to host; built-in `GITHUB_TOKEN`; logs | `pull_request_target` restricted on public repos by default → `workflow_run` adds ~30 s; production: GitHub App/webhook |
| Language | Python 3.12 | best tooling for the analysed language; Pydantic | MVP reviews Python only |
| Lint / bugs | Ruff | fast, broad rule set, JSON output | style ≠ logic |
| Security patterns | Bandit | Python security rules, JSON output | false positives possible |
| Secrets | Gitleaks (pinned, checksum-verified) | mature, custom rules, redact mode | regex-based |
| Dependencies | pip-audit `--no-deps --disable-pip` | audits pinned manifests without installing | needs network to PyPI/OSV |
| Tests | pytest + pytest-cov | standard, junit + JSON coverage | executes code → isolated job |
| LLM | Gemini Developer API (`gemini-3.5-flash-lite`, free tier) | free-tier model verified by live smoke test; JSON schema mode | free tier may use content; synthetic code only |
| Schemas | Pydantic | strict validation of LLM output and findings | — |
| Policy | YAML in protected branch | reviewable, no code change to tune | must be protected (CODEOWNERS) |

## Data model
`Finding`: id, source, rule_id, category, severity, file, line, description, evidence (redacted), recommendation,
confidence, verification (`deterministic`/`AI_candidate`), blocking, also_reported_by.
`WorkerResult`: worker, status (COMPLETE/INCOMPLETE/ERROR/UNAVAILABLE), findings, message, duration, tool version,
simulated flag, metrics. `ReviewReport`: review id, repo, PR, base/head SHA, changed files, workers, findings,
decision, blocking reasons, incomplete checks, human approval required, timestamp, agent version.

## Why workflow_run instead of pull_request_target
Observed 2026-12-07: run 47799170226 ended in `startup_failure` — GitHub restricts `pull_request_target` on public
repositories unless the owner changes an Actions policy. We kept that default. `workflow_run` executes the workflow
definition and checkout of the **default branch**, so PR authors cannot change the privileged code; the PR is
identified from `workflow_run.pull_requests[0]` and validated (`--expected-sha`, base repo, fork refusal).

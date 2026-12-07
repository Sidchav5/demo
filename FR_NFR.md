# Functional and non-functional requirements

Source: Engineering Assignment: GitHub Development SOP & AI-Powered Code Review Framework, pp. 2–7. Assignment B requirements below preserve the selected scope; A is retained only as reference; implementation status is planned, not completed. M = MVP implementation target; D = design/documentation required; R = later implementation roadmap. All Assignment B topics must be covered even if not coded. Assignment A rows are reference only, not implementation requirements; the original brief requests both in the final two-page submission. Additional requirements are explicitly marked X.

## Assignment A — GitHub SOP
| ID | Requirement | Acceptance / evidence | Scope |
|---|---|---|---|
| A01 | Production, feature and bugfix branches; justify optional develop/staging | branching diagram and origin/target rules | D |
| A02 | Branch creation, merge timing, release management, hotfix and closure/deletion | SOP includes normal and urgent paths, back-merge and cleanup | D |
| A03 | Mandatory commit/push frequency, message standard, unfinished work, task/Jira IDs | daily active-work push, meaningful commits, draft PR, ticket examples | D |
| A04 | Prevent local-only work; delayed commit/noncompliance monitoring and measurable accountability | active branch age and review SLA, exceptions, weekly report design | D/R |
| A05 | PR creation, mandatory description/supporting information, documentation | PR template includes ticket, scope, test evidence, risk, rollback | M |
| A06 | Reviewer responsibilities, testing, approval and merge restrictions | independent reviewer, required checks, CODEOWNERS, maintainer permissions | M/D |
| A07 | Production governance: mandatory approvals, automated tests, review completion | protected main/develop setup and release checklist | M/D |
| A08 | Release tagging/version management, deployment permissions, rollback and audit | versioned artifact, authorized release, previous known-good rollback, migration caveat and audit | D/R |

## Assignment B — AI-powered code review
| ID | Requirement | Acceptance / evidence | Scope |
|---|---|---|---|
| B01 | Automatically trigger on PR raised and updated | opened/reopened/synchronize events; real PR evidence or documented blocker | M |
| B02 | Analyze code changes | fetch exact SHA diff, relevant context and changed files | M |
| B03 | Coding standards, quality, maintainability | Ruff findings plus contextual Gemini suggestions | M |
| B04 | Potential bugs and logical errors | synthetic negative withdrawal case; evidence and fix | M |
| B05 | Security vulnerabilities and hardcoded credentials/API keys/sensitive data | Bandit/Gitleaks fixtures; no actual secret; redacted report | M |
| B06 | Performance, error handling, duplicate/redundant code | LLM review categories and examples; not guaranteed exhaustive | M |
| B07 | Dependency/package risks | pip-audit on supported manifests, explicit incomplete if unavailable | M |
| B08 | Impact on existing functionality | existing tests plus contextual review | M |
| B09 | Missing tests and inadequate coverage | pytest/coverage and LLM suggestions; distinguish measured from inferred | M |
| B10 | Distinguish conventional static checks from AI reasoning | worker responsibility matrix and finding source | M/D |
| B11 | Research Actions/webhooks, PR APIs, LLM, static/security tools, automated testing, PR comments/status, branch protection | architecture and rationale; Actions MVP, webhook roadmap | M/D |
| B12 | Generate comments, summary and recommendations | bot summary with severity, evidence, location and fix; inline optional | M |
| B13 | Developer resolves issues; automatic re-review | same PR new commit triggers new head review | M |
| B14 | Classify critical/high/medium/low; define blockers vs suggestions | deterministic policy and tests; AI candidates distinguished | M |
| B15 | Mandatory checks and human approval before merge; agent never approves/merges | required checks, independent approval and blocked/eligible demo | M |
| B16 | Recommend technology stack and justify | Python, GitHub Actions, Gemini and conventional tools with tradeoffs | D |
| B17 | Research existing commercial/open-source agents and build vs buy | evidence-based comparison with official links and decision | D |
| B18 | Two-page recommendation with SOP, branch visual, developer rules, agent architecture/workflow, tools and phased roadmap | final two-page document covers both assignments | D |

## Additional proposed functionality (not changes to original requirements)
| ID | Requirement | Acceptance | Scope |
|---|---|---|---|
| X01 | Local CLI mode | run review on explicit git base/head without GitHub | M |
| X02 | Common validated finding schema and deduplication | invalid output rejected; source preserved | M |
| X03 | Secret/data gate before Gemini | detected secret or nonallowlisted repo prevents outbound call | M |
| X04 | Idempotent PR reporting and stale SHA handling | update bot comment; never mark new head with old result | M |
| X05 | Retry, timeout, incomplete state and manual fallback | simulated 429/invalid response produces nonpass; manual exception documented | M/D |
| X06 | Demo fixture catalog and corrected examples | separate static/security/logic/test/outage cases, observed results recorded | M |
| X07 | Configurable review policy | trusted YAML maps rules to blockers, no PR-controlled override | M |
| X08 | Audit evidence | report includes SHA, tool version, timestamps, duration, status and provenance | M |
| X09 | Approved manual adjudication of AI candidates | SHA-bound reason, reviewer, expiry, audit; no automatic override in MVP | D/R |
| X10 | Reusable workflow/GitHub App and multi-language support | production roadmap, no false claim of current support | R |

## Non-functional requirements (proposed measurable targets)
| ID | Quality attribute | Requirement / acceptance |
|---|---|---|
| N01 | Confidentiality | synthetic allowlisted code only for free Gemini; scan/redact all outbound context; no raw credentials in logs/comments/artifacts |
| N02 | Least privilege | test job read-only and secretless; trusted reviewer minimal write scopes; no merge/deploy permissions in agent logic |
| N03 | Isolation | never execute untrusted PR code/config/dependencies in privileged reviewer; ephemeral secretless test runner; no shared untrusted caches |
| N04 | Reliability | any missing mandatory worker, tool error, truncated required input or invalid LLM output is incomplete/nonpass; no silent success |
| N05 | Resilience | at most two transient retries, bounded backoff and explicit timeout; publish available results and recovery instructions |
| N06 | Performance | target under 3 minutes for small PR (≤5 Python files, ≤500 changed lines); measure actual; 5-minute review timeout, separate test timeout; oversized PR incomplete or explicit manual route |
| N07 | Cost | free-tier-only demo, bounded context and request count (target one call per small PR plus retries); no paid fallback |
| N08 | Correctness | validate schema, file/line evidence and severity; deterministic policy independent of LLM; no claim of complete bug detection |
| N09 | Consistency | results bound to exact head SHA; stale runs canceled/discarded; rerun on update; required checks unique |
| N10 | Maintainability | modular workers, typed schema, trusted configuration, pinned tested dependencies, README and unit tests |
| N11 | Observability | per-worker state/duration, sanitized errors, run link, SHA and tool provenance; no sensitive logs |
| N12 | Usability | actionable PR summary, severity, file/line where valid, suggested fix and next steps; no duplicate comment spam |
| N13 | Human governance | independent approval, authorized maintainer merge, no agent approval; documented exception process and audit |
| N14 | Portability | Python 3.11+ local Windows and GitHub-hosted Linux; no external DB/server for MVP |
| N15 | Prompt injection resistance | code/PR text treated as data; no LLM tools or execution; validate output and enforce policy outside model |
| N16 | Testability | fixture tests for parsing, redaction, policy, malformed response, missing key, quota, stale SHA and dedup; actual PR test when access permits |
| N17 | Transparency | distinguish simulated and real results, AI candidates and verified failures; report unimplemented requirements and known limitations |

## Definition of done
- Clean baseline and agent tests run; record actual output.
- At least one real failing PR and corrected re-review if credentials/settings permit; show merge restriction and independent approval pending or actual collaborator approval.
- Secret fixture blocks outbound Gemini; outage fixture yields incomplete; no real secrets used.
- Final two-page recommendation covers all A/B topics; implementation status matrix and research references in supporting docs.
- If free API or GitHub permissions unavailable, document blocker and show local deterministic evidence plus explicitly labeled mock; do not claim live integration succeeded.

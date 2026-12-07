# Implementation roadmap

| Phase | Scope | Exit criteria |
|---|---|---|
| **1 — MVP (done)** | synthetic repo; 3 components; deterministic policy; Actions integration; dashboard; demo cases | live PR FAIL → fix → re-review PASS (achieved PR #1) |
| **2 — Pilot (4–8 weeks)** | approved enterprise LLM contract; GitHub App with webhook signature verification and isolated workers (replaces workflow_run); audit store (immutable JSON reports); multi-repo reusable workflow; SHA-bound signed exception workflow (X09); JS/TS support (ESLint, npm audit, Semgrep); SARIF upload to code scanning | 2–3 pilot teams; false-positive rate < agreed target; p95 review < 3 min |
| **3 — Production** | staged rollout by repo criticality; SLAs and on-call; monitoring (latency, failures, quota, cost); developer feedback loop on findings; periodic prompt/model evaluation with seeded defects; governance reporting | org-wide required check on protected branches; documented exception metrics |

Risks: LLM recall/variance (mitigated by deterministic gates and human approval); vendor data policy; cost growth
(bounded context, one call per PR + ≤2 retries); reviewer as a privileged target (trusted-code-only design, pinned actions).

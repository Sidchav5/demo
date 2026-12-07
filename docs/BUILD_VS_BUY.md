# Build vs buy (B17)

Checked 2026-12-07 against official/primary sources where available. **Prices are not quoted** — they change
frequently; confirm on the vendor pages before a decision.

| Option | Model | Strengths | Gaps for our requirements | Source |
|---|---|---|---|---|
| GitHub Copilot code review | SaaS, part of Copilot plans | native PR reviews; automatic review configurable per user/repo/org (Pro, Pro+, Max, Business, Enterprise); Copilot reviews don't count toward required approvals by default | LLM review only (no deterministic gate of its own); tied to Copilot licensing; code goes to GitHub's AI service | [docs](https://docs.github.com/en/copilot/concepts/agents/code-review), [automatic review](https://docs.github.com/en/copilot/how-tos/use-copilot-agents/request-a-code-review/configure-automatic-review) |
| CodeRabbit | SaaS (GitHub App) | mature PR summaries/inline review; official docs list a free open-source tier | external SaaS data handling; plan features/limits must be confirmed; policy gate customisation limited to vendor features | [plans](https://docs.coderabbit.ai/management/plans), [pricing](https://www.coderabbit.ai/pricing) |
| Qodo (Qodo Merge) / PR-Agent | commercial SaaS / open source | PR-Agent supports CLI, GitHub Actions, Docker, webhooks, self-hosting with your own LLM key; maintainers announced a move to community ownership and Apache-2.0 | needs our own policy gate and deterministic tools; licence change should be verified in the repo LICENSE | [blog](https://www.qodo.ai/blog/qodo-is-handing-pr-agent-over-to-the-community/), [repo](https://github.com/The-PR-Agent/pr-agent) |
| SonarQube | self-hosted (Community Build free) / commercial editions; SonarQube Cloud | strong deterministic rules, quality gates, security hotspots | official PR analysis/decoration starts at Developer Edition; no LLM contextual reasoning | [editions](https://www.sonarsource.com/blog/sonarqube-compare-editions/), [PR analysis](https://docs.sonarsource.com/sonarqube-server/10.1/analyzing-source-code/pull-request-analysis) |
| **Our framework** | thin custom orchestration on Actions | deterministic + AI separation; trusted YAML policy; fail-closed completeness; secret gate before LLM; provider-agnostic; free for demo | we maintain it; Python only; no GitHub App yet; LLM recall limited by model choice | this repo |

## Recommendation
- **Prototype / interview:** build the thin orchestrator (done) — it demonstrates governance controls the products do
  not combine out of the box (fail-closed completeness, deterministic policy owning the decision, LLM data gate).
- **Enterprise:** pilot before building more. Run a 4-week pilot comparing (a) our orchestrator + approved enterprise
  LLM, (b) Copilot code review, (c) CodeRabbit or Qodo, with SonarQube (Developer Edition or Cloud) as the deterministic
  baseline. Measure true/false positive rate on seeded defects, review latency, developer acceptance, data-handling
  approval and cost per active developer. Keep our policy engine as the merge gate regardless of the AI vendor.

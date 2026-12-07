# Setup, credentials and free-tier requirements

## Required accounts and APIs
| Item | Cost for demo | Purpose |
|---|---|---|
| Google AI Studio / Gemini Developer API | eligible free models within quota | contextual review |
| GitHub account and public synthetic repo | GitHub Free | PRs, Actions, branch protection |
| GitHub REST API / GITHUB_TOKEN | built-in workflow token, rate limits apply | read PRs, post reports/status |
| Python, Git, Ruff, Bandit, Gitleaks, pytest, pip-audit | open-source tools | deterministic checks |
| Claude in Antigravity | existing user access; separate from runtime | development only |

No database, cloud hosting, Jira API, OpenAI key, Claude runtime key or paid scanner required. GitHub Actions usage limits and plan restrictions apply; public standard hosted runners are generally free. Do not enable paid services automatically.

## 1. Gemini API key
1. Visit https://aistudio.google.com/apikey and sign in with Google.
2. Create/select a dedicated demo project and API key. Keep billing disabled for a free-only demo where supported.
3. Check https://ai.google.dev/gemini-api/docs/pricing and https://ai.google.dev/gemini-api/docs/models for an available free-tier Flash/Flash-Lite model. Set its exact ID in GEMINI_MODEL; do not assume a legacy model still works.
4. Check quotas at https://ai.google.dev/gemini-api/docs/rate-limits and AI Studio. Run a tiny real smoke test before coding the integration. If 403/404/429, inspect eligibility/model/quota; do not silently switch to paid.
5. Store key locally in ignored .env or environment variable, never paste into Claude prompt, source, screenshots or logs.
6. In GitHub repo Settings → Secrets and variables → Actions → New repository secret, name GEMINI_API_KEY. Add repository variable GEMINI_MODEL. Use only in trusted review job.

Google's free tier may use submitted content to improve products. Only synthetic/public demo code explicitly approved for transmission is allowed. Redaction cannot guarantee confidentiality. Production requires company-approved provider, contract and data policy; do not send private source, personal data or real credentials to free tier.

## 2. GitHub setup
Create a disposable public repository containing only synthetic code. Enable Actions. Push trusted baseline workflows to main and develop before testing. For GitHub Free, public repositories support protected branches; private repository protection may require paid plan. Verify repository settings and permissions.

GITHUB_TOKEN is automatically provided to Actions; no manual API key needed. Set least privilege per job: tests contents:read; trusted reviewer contents:read, pull-requests:write, statuses:write. If using pull_request_target, verify repository event policy explicitly permits it; never execute PR code in that job. If blocked, use trusted manual workflow_dispatch on main or production GitHub App roadmap. Do not enable privileged execution of untrusted code. See https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target.

For local GitHub operations use GitHub CLI (`gh auth login`) or normal Git credentials. Optional local API integration can use a short-lived fine-grained PAT restricted to demo repo, contents read, PR write and commit statuses write; avoid broad classic tokens. Store as local environment variable, revoke after demo. Never put a PAT in remote URL. Local CLI review can run without GitHub token using git refs.

Branch protection: Settings → Branches or Rulesets; require PR, independent approval, dismiss stale approvals, required `engineering-review` and `engineering-tests` checks after they appear, no direct pushes/force pushes/deletion or bypass where available. Invite a trusted second collaborator for independent approval. Solo demo can show checks passing and approval pending. See https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches.

## 3. Local environment (Windows PowerShell)
```powershell
python --version
git --version
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install google-genai pydantic requests pyyaml python-dotenv ruff bandit pytest pytest-cov pip-audit
```
If activation is restricted, use `.venv\Scripts\python.exe` directly. Install Gitleaks from https://github.com/gitleaks/gitleaks/releases or supported package manager; verify `gitleaks version`. GitHub CLI optional: https://cli.github.com/. Pin tested dependency versions after successful setup. Use trusted versions/configurations and do not install dependencies proposed by untrusted PRs in privileged jobs.

`.env.example` (placeholders only):
```dotenv
GEMINI_API_KEY=
GEMINI_MODEL=
ALLOW_LLM=false
ALLOWED_REPOSITORY=OWNER/SYNTHETIC-DEMO
```
Set ALLOW_LLM=true only after verifying synthetic repository and consent. .gitignore must exclude .env, .venv, caches and sensitive reports. Never print environment variables. If a key leaks, revoke/rotate immediately; deleting the latest file does not remove Git history.

Smoke test (set environment variables securely first):
```python
import os
from google import genai
client = genai.Client(api_key=os.environ['GEMINI_API_KEY'])
response = client.models.generate_content(model=os.environ['GEMINI_MODEL'], contents='Reply with OK only.')
print(response.text)
```
SDK docs: https://ai.google.dev/gemini-api/docs/quickstart and https://ai.google.dev/gemini-api/docs/api-key. Confirm actual success; no live API credentials were supplied or tested when this specification was written.

## 4. Preflight checklist
- Python/Git installed, scanners executable, clean baseline tests pass.
- Gemini model and free quota verified; synthetic data only.
- Repository owner permissions, Actions enabled, secrets and variables configured.
- Trusted workflow installed; test job secretless; reviewer never executes PR code.
- Required statuses attached to exact PR head; branch protection verified.
- Second reviewer available or explicitly show approval pending.
- No real secrets, no production deployment, no paid fallback.

## 5. Research references
Official starting points: https://docs.github.com/en/rest/pulls ; https://docs.github.com/en/rest/commits/statuses ; https://docs.github.com/en/actions ; https://docs.astral.sh/ruff/ ; https://bandit.readthedocs.io/ ; https://github.com/pypa/pip-audit ; https://docs.pytest.org/ ; https://github.com/gitleaks/gitleaks . Build/buy research: https://www.coderabbit.ai/ ; https://docs.github.com/en/copilot ; https://github.com/qodo-ai/pr-agent ; https://www.sonarsource.com/products/sonarqube/ . Verify current capabilities and licensing before final recommendation. Free-tier and protection documentation checked 7 Dec 2026; exact account quotas and model availability remain unverified.

"""Component 1: Static analysis & security worker (no LLM).

Ruff (standards/bugs), Bandit (insecure patterns), Gitleaks (credentials), pip-audit (dependencies).
Every tool reports one of COMPLETE / ERROR / UNAVAILABLE; a failed scan is never "no findings".
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from agent.config import ROOT
from agent.redaction import redact
from agent.schemas import Finding, Severity, WorkerResult, WorkerStatus
from agent.tools import find_binary, py_cmd, python_module_available, run


# Paths are reported relative to SCAN_ROOT (ROOT locally; a temp dir holding PR files in CI).
SCAN_ROOT = [ROOT]


def _rel(path: str) -> str:
    for base in (SCAN_ROOT[0], ROOT):
        try:
            return Path(path).resolve().relative_to(Path(base).resolve()).as_posix()
        except ValueError:
            continue
    return Path(path).as_posix()


def _rule_severity(policy: dict, tool: str, rule: str, fallback: str) -> Severity:
    rules = policy.get("rule_severity", {}).get(tool, {})
    if rule in rules:
        return Severity(rules[rule])
    # longest matching prefix
    for prefix in sorted((k for k in rules if k != "default"), key=len, reverse=True):
        if rule.startswith(prefix):
            return Severity(rules[prefix])
    return Severity(rules.get("default", fallback))


def _version(cmd: list[str]) -> str:
    p = run(cmd + ["--version"], timeout=30)
    return (p.stdout or p.stderr).strip().splitlines()[0] if p.returncode == 0 else ""


# ---------------- Ruff ----------------
def run_ruff(paths: list[str], policy: dict) -> WorkerResult:
    if not python_module_available("ruff"):
        return WorkerResult(worker="ruff", status=WorkerStatus.UNAVAILABLE, message="ruff not installed")
    if not paths:
        return WorkerResult(worker="ruff", status=WorkerStatus.COMPLETE, message="no python files")
    p = run(py_cmd("ruff") + ["check", "--output-format", "json", "--no-cache", "--force-exclude",
                               "--config", str(ROOT / "pyproject.toml"),  # trusted config only
                               *paths], timeout=120)
    if p.returncode not in (0, 1):
        return WorkerResult(worker="ruff", status=WorkerStatus.ERROR, duration_ms=p.duration_ms,
                            message=f"ruff exited {p.returncode}: {redact(p.stderr)[:300]}")
    try:
        items = json.loads(p.stdout or "[]")
    except json.JSONDecodeError:
        return WorkerResult(worker="ruff", status=WorkerStatus.ERROR, message="unparseable ruff output")
    findings = []
    for it in items:
        code = it.get("code") or "E999"
        fix = (it.get("fix") or {}).get("message") or ""
        findings.append(Finding(
            source="ruff", rule_id=code, category="coding_standard" if not code.startswith("S")
            else "security", severity=_rule_severity(policy, "ruff", code, "LOW"),
            file=_rel(it["filename"]), line=(it.get("location") or {}).get("row"),
            description=it.get("message", ""), recommendation=fix or f"Fix ruff rule {code} "
            f"(see https://docs.astral.sh/ruff/rules/).",
        ))
    return WorkerResult(worker="ruff", status=WorkerStatus.COMPLETE, findings=findings,
                        duration_ms=p.duration_ms, tool_version=_version(py_cmd("ruff")))


# ---------------- Bandit ----------------
def run_bandit(paths: list[str], policy: dict) -> WorkerResult:
    if not python_module_available("bandit"):
        return WorkerResult(worker="bandit", status=WorkerStatus.UNAVAILABLE, message="bandit not installed")
    if not paths:
        return WorkerResult(worker="bandit", status=WorkerStatus.COMPLETE, message="no python files")
    targets = [x for x in paths if "tests" not in Path(x).parts]  # assert usage in tests is fine
    if not targets:
        return WorkerResult(worker="bandit", status=WorkerStatus.COMPLETE, message="only test files")
    p = run(py_cmd("bandit") + ["-f", "json", "-q", *targets], timeout=120)
    try:
        data = json.loads(p.stdout or "{}")
    except json.JSONDecodeError:
        return WorkerResult(worker="bandit", status=WorkerStatus.ERROR, duration_ms=p.duration_ms,
                            message=f"bandit exited {p.returncode}: {redact(p.stderr)[:300]}")
    if p.returncode not in (0, 1) or data.get("errors"):
        return WorkerResult(worker="bandit", status=WorkerStatus.ERROR, duration_ms=p.duration_ms,
                            message=f"bandit errors: {redact(str(data.get('errors')))[:300]}")
    findings = []
    for r in data.get("results", []):
        rule = r.get("test_id", "")
        findings.append(Finding(
            source="bandit", rule_id=rule, category="security",
            severity=_rule_severity(policy, "bandit", rule, r.get("issue_severity", "LOW").upper()),
            file=_rel(r["filename"]), line=r.get("line_number"), description=r.get("issue_text", ""),
            evidence=redact(r.get("code", "")).strip()[:400], confidence=r.get("issue_confidence", "").lower(),
            recommendation=f"See {r.get('more_info', 'Bandit docs')}",
        ))
    return WorkerResult(worker="bandit", status=WorkerStatus.COMPLETE, findings=findings,
                        duration_ms=p.duration_ms, tool_version=_version(py_cmd("bandit")))


# ---------------- Gitleaks ----------------
def run_gitleaks(paths: list[str], policy: dict) -> WorkerResult:
    exe = find_binary("gitleaks")
    if not exe:
        return WorkerResult(worker="gitleaks", status=WorkerStatus.UNAVAILABLE,
                            message="gitleaks binary not found (install it or set GITLEAKS_PATH)")
    findings, total_ms = [], 0
    cfg = str(ROOT / "config" / "gitleaks.toml")
    with tempfile.TemporaryDirectory() as td:
        for i, target in enumerate(paths):
            report = Path(td) / f"r{i}.json"
            p = run([exe, "dir", target, "--config", cfg, "--report-format", "json",
                     "--report-path", str(report), "--redact", "--no-banner", "--exit-code", "1",
                     "--log-level", "error"], timeout=120)
            total_ms += p.duration_ms
            if p.returncode not in (0, 1) or not report.exists():
                return WorkerResult(worker="gitleaks", status=WorkerStatus.ERROR, duration_ms=total_ms,
                                    message=f"gitleaks exited {p.returncode}: {redact(p.stderr)[:300]}")
            for leak in json.loads(report.read_text(encoding="utf-8") or "[]"):
                rule = leak.get("RuleID", "")
                findings.append(Finding(
                    source="gitleaks", rule_id=rule, category="hardcoded_secret",
                    severity=_rule_severity(policy, "gitleaks", rule, "CRITICAL"),
                    file=_rel(leak.get("File", target)), line=leak.get("StartLine"),
                    description=f"Potential hardcoded credential: {leak.get('Description', rule)}",
                    evidence="[REDACTED]",
                    recommendation="Remove the secret from code, rotate it, and load it from a secret "
                                   "store / environment variable.",
                ))
    return WorkerResult(worker="gitleaks", status=WorkerStatus.COMPLETE, findings=findings,
                        duration_ms=total_ms, tool_version=_version([exe]) or "gitleaks")


# ---------------- pip-audit ----------------
def run_pip_audit(manifests: list[str], policy: dict) -> WorkerResult:
    if not python_module_available("pip_audit"):
        return WorkerResult(worker="pip-audit", status=WorkerStatus.UNAVAILABLE,
                            message="pip-audit not installed")
    manifests = [m for m in manifests if Path(m).exists() or (ROOT / m).exists()]
    if not manifests:
        return WorkerResult(worker="pip-audit", status=WorkerStatus.COMPLETE, message="no manifests")
    findings, total_ms = [], 0
    for m in manifests:
        # --no-deps --disable-pip: audit pinned requirements WITHOUT installing anything
        p = run(py_cmd("pip_audit") + ["-r", m, "--no-deps", "--disable-pip", "-f", "json",
                                        "--progress-spinner", "off"], timeout=180)
        total_ms += p.duration_ms
        try:
            data = json.loads(p.stdout or "")
        except json.JSONDecodeError:
            return WorkerResult(worker="pip-audit", status=WorkerStatus.ERROR, duration_ms=total_ms,
                                message=f"pip-audit exited {p.returncode}: {redact(p.stderr)[-300:]}")
        for dep in data.get("dependencies", []):
            for v in dep.get("vulns", []):
                fixes = ", ".join(v.get("fix_versions", [])) or "no fixed version listed"
                findings.append(Finding(
                    source="pip-audit", rule_id=v.get("id", ""), category="dependency_vulnerability",
                    severity=_rule_severity(policy, "pip-audit", v.get("id", ""), "HIGH"),
                    file=_rel(m), line=None,
                    description=f"{dep['name']}=={dep.get('version')} is affected by {v.get('id')}",
                    evidence=(v.get("description") or "")[:300],
                    recommendation=f"Upgrade {dep['name']} to a fixed version: {fixes}",
                ))
    return WorkerResult(worker="pip-audit", status=WorkerStatus.COMPLETE, findings=findings,
                        duration_ms=total_ms, tool_version=_version(py_cmd("pip_audit")))


def run_static(py_files: list[str], scan_paths: list[str], manifests: list[str],
               policy: dict, root: Path | None = None) -> list[WorkerResult]:
    """Run the four tools concurrently (independent, read-only)."""
    from concurrent.futures import ThreadPoolExecutor
    SCAN_ROOT[0] = root or ROOT
    try:
        with ThreadPoolExecutor(max_workers=4) as ex:
            futs = [ex.submit(run_ruff, py_files, policy), ex.submit(run_bandit, py_files, policy),
                    ex.submit(run_gitleaks, scan_paths, policy), ex.submit(run_pip_audit, manifests, policy)]
            return [f.result() for f in futs]
    finally:
        SCAN_ROOT[0] = ROOT

"""Common, validated schemas shared by every worker (X02)."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


SEVERITY_ORDER = {Severity.CRITICAL: 0, Severity.HIGH: 1, Severity.MEDIUM: 2, Severity.LOW: 3}


class WorkerStatus(str, Enum):
    COMPLETE = "COMPLETE"          # ran successfully (with or without findings)
    INCOMPLETE = "INCOMPLETE"      # deliberately not run / partial (gate, quota, oversize)
    ERROR = "ERROR"                # tool ran but failed
    UNAVAILABLE = "UNAVAILABLE"    # tool not installed / not configured


class Verification(str, Enum):
    DETERMINISTIC = "deterministic"   # produced by a conventional tool
    AI_CANDIDATE = "AI_candidate"     # potential issue reported by the LLM, not verified


class Finding(BaseModel):
    id: str = ""
    source: str                       # tool name: ruff, bandit, gitleaks, pip-audit, pytest, gemini
    rule_id: str = ""
    category: str
    severity: Severity
    file: str | None = None
    line: int | None = None
    description: str
    evidence: str = ""                # always redacted
    recommendation: str = ""
    confidence: str = "high"
    verification: Verification = Verification.DETERMINISTIC
    blocking: bool = False
    also_reported_by: list[str] = Field(default_factory=list)

    def model_post_init(self, __context) -> None:
        if not self.id:
            raw = f"{self.source}|{self.rule_id}|{self.file}|{self.line}|{self.description}"
            self.id = hashlib.sha256(raw.encode()).hexdigest()[:12]


class WorkerResult(BaseModel):
    worker: str
    status: WorkerStatus
    findings: list[Finding] = Field(default_factory=list)
    message: str = ""
    duration_ms: int = 0
    tool_version: str = ""
    simulated: bool = False
    metrics: dict = Field(default_factory=dict)


class ReviewDecision(str, Enum):
    PASS = "PASS"  # noqa: S105 - enum label, not a password
    FAIL = "FAIL"                  # blocking findings
    INCOMPLETE = "INCOMPLETE"      # a required worker did not complete


class ReviewReport(BaseModel):
    review_id: str
    repo: str
    pr_number: int | None = None
    base_sha: str | None = None
    head_sha: str | None = None
    changed_files: list[str] = Field(default_factory=list)
    workers: list[WorkerResult] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    decision: ReviewDecision
    blocking_reasons: list[str] = Field(default_factory=list)
    incomplete_checks: list[str] = Field(default_factory=list)
    human_approval_required: bool = True
    generated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    agent_version: str = ""


# ---- Strict schema for the LLM response (validated before use) ----
class LLMFinding(BaseModel):
    file: str
    line: int | None = None
    category: str = Field(description="one of: logic, security, authorization, performance, "
                          "concurrency, error_handling, maintainability, duplication, impact, "
                          "missing_tests, data_integrity, other")
    severity: Severity
    title: str
    explanation: str
    evidence: str = Field(description="short quote of the relevant changed code")
    recommendation: str
    confidence: str = Field(description="high, medium or low")
    invariant: str = Field(default="", description="violated project invariant id such as INV-3, "
                           "or empty")


class LLMReview(BaseModel):
    summary: str
    findings: list[LLMFinding] = Field(default_factory=list)

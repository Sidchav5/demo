"""Minimal GitHub REST client (B11/B12/X04). Uses the workflow GITHUB_TOKEN; never logs it."""

from __future__ import annotations

import base64
import os
import time

import requests

from agent.diff import ChangedFile, added_lines

API = os.environ.get("GITHUB_API_URL", "https://api.github.com")
MAX_FILES = 300          # GitHub's PR files API returns at most 3000; we cap for demo safety


class GitHubError(Exception):
    pass


class GitHubClient:
    def __init__(self, repo: str, token: str | None = None, timeout: int = 20):
        self.repo = repo
        self.s = requests.Session()
        self.s.headers.update({"Accept": "application/vnd.github+json",
                               "X-GitHub-Api-Version": "2022-11-28",
                               "User-Agent": "engineering-review-agent"})
        tok = token or os.environ.get("GITHUB_TOKEN")
        if tok:
            self.s.headers["Authorization"] = f"Bearer {tok}"
        self.timeout = timeout

    def _req(self, method: str, path: str, **kw):
        url = path if path.startswith("http") else f"{API}/repos/{self.repo}{path}"
        for attempt in range(3):
            r = self.s.request(method, url, timeout=self.timeout, **kw)
            if r.status_code in (502, 503, 504) or (r.status_code == 403 and
                                                    r.headers.get("X-RateLimit-Remaining") == "0"):
                time.sleep(2 * (attempt + 1))
                continue
            break
        if r.status_code >= 400:
            raise GitHubError(f"{method} {path} -> HTTP {r.status_code}: {r.text[:200]}")
        return r

    # ---- read ----
    def pull(self, number: int) -> dict:
        return self._req("GET", f"/pulls/{number}").json()

    def pull_files(self, number: int) -> list[ChangedFile]:
        files, page = [], 1
        while True:
            batch = self._req("GET", f"/pulls/{number}/files",
                              params={"per_page": 100, "page": page}).json()
            for f in batch:
                patch = f.get("patch") or ""
                files.append(ChangedFile(
                    path=f["filename"], status=f.get("status", "modified"), patch=patch,
                    added_lines=added_lines(patch),
                    patch_truncated=(not patch and f.get("status") != "removed" and f.get("changes", 0) > 0)))
            if len(batch) < 100 or len(files) >= MAX_FILES:
                return files
            page += 1

    def file_content(self, path: str, ref: str) -> str | None:
        try:
            data = self._req("GET", f"/contents/{path}", params={"ref": ref}).json()
        except GitHubError as exc:
            if "HTTP 404" in str(exc):
                return None
            raise
        if isinstance(data, dict) and data.get("encoding") == "base64":
            return base64.b64decode(data["content"]).decode("utf-8", errors="replace")
        return None

    def check_runs(self, sha: str, name: str) -> list[dict]:
        r = self._req("GET", f"/commits/{sha}/check-runs", params={"check_name": name})
        return r.json().get("check_runs", [])

    # ---- write (reviewer job only; pull-requests:write + statuses:write) ----
    def set_status(self, sha: str, state: str, description: str, context: str = "engineering-review",
                   target_url: str | None = None) -> None:
        body = {"state": state, "description": description[:140], "context": context}
        if target_url:
            body["target_url"] = target_url
        self._req("POST", f"/statuses/{sha}", json=body)

    def upsert_comment(self, number: int, marker: str, body: str) -> str:
        """Update the single bot summary comment (identified by marker) or create it."""
        page = 1
        while True:
            comments = self._req("GET", f"/issues/{number}/comments",
                                 params={"per_page": 100, "page": page}).json()
            for c in comments:
                if marker in (c.get("body") or "") and c.get("user", {}).get("type") == "Bot":
                    self._req("PATCH", f"/issues/comments/{c['id']}", json={"body": body})
                    return "updated"
            if len(comments) < 100:
                break
            page += 1
        self._req("POST", f"/issues/{number}/comments", json={"body": body})
        return "created"

    def inline_review(self, number: int, sha: str, comments: list[dict]) -> None:
        """Post a COMMENT-type review (never APPROVE / REQUEST_CHANGES) with inline comments."""
        if comments:
            self._req("POST", f"/pulls/{number}/reviews",
                      json={"commit_id": sha, "event": "COMMENT", "comments": comments,
                            "body": "Engineering review inline findings (see summary comment)."})

"""Changed-code extraction for local git refs and GitHub PR patches (B02)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from agent.tools import run

HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


@dataclass
class ChangedFile:
    path: str
    status: str = "modified"          # added / modified / removed / renamed
    patch: str = ""                   # unified diff hunk text ('' if binary / too large)
    added_lines: set[int] = field(default_factory=set)
    patch_truncated: bool = False

    @property
    def is_python(self) -> bool:
        return self.path.endswith(".py")


def added_lines(patch: str) -> set[int]:
    """Return head-side line numbers that were added or modified in a unified diff patch."""
    out, line = set(), 0
    for raw in (patch or "").splitlines():
        m = HUNK.match(raw)
        if m:
            line = int(m.group(1))
            continue
        if raw.startswith("+") and not raw.startswith("+++"):
            out.add(line)
            line += 1
        elif raw.startswith("-") and not raw.startswith("---"):
            continue
        elif raw.startswith("\\"):
            continue
        else:
            line += 1
    return out


def local_changes(base: str, head: str = "HEAD") -> list[ChangedFile]:
    """Changed files between two local git refs (merge-base diff)."""
    p = run(["git", "diff", "--name-status", "--no-renames", f"{base}...{head}"], timeout=60)
    if p.returncode != 0:
        raise RuntimeError(f"git diff failed: {p.stderr.strip()[:200]}")
    files = []
    for row in p.stdout.splitlines():
        status, _, path = row.partition("\t")
        st = {"A": "added", "D": "removed", "M": "modified"}.get(status[:1], "modified")
        patch = ""
        if st != "removed":
            d = run(["git", "diff", "--unified=3", f"{base}...{head}", "--", path], timeout=60)
            patch = "\n".join(d.stdout.splitlines()[4:]) if d.returncode == 0 else ""
        files.append(ChangedFile(path=path, status=st, patch=patch, added_lines=added_lines(patch)))
    return files

"""Repository context for the AI reviewer (deterministic, no LLM).

Gives Gemini what a human reviewer knows besides the diff:
- the project context file (config/review_context.md): architecture, business invariants, rules;
- related unchanged code: modules that call the changed module, its tests, and what it imports.

Trust: in CI the reviewer runs from a checkout of the protected base branch, so the context file and
related files are the REVIEWED versions on main — a PR cannot rewrite the rules it is judged by.
The context file's module map is generated from the code (scripts/update_context.py) and checked for
drift on every review, so it stays current.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from pathlib import Path

from agent.config import ROOT
from agent.redaction import detect, redact
from agent.schemas import Finding, Severity, WorkerResult, WorkerStatus

AUTO_START = "<!-- AUTO-GENERATED:MODULE-MAP:START (scripts/update_context.py) -->"
AUTO_END = "<!-- AUTO-GENERATED:MODULE-MAP:END -->"


@dataclass
class ModuleInfo:
    path: str                                   # e.g. demo_app/wallet.py
    module: str                                 # e.g. demo_app.wallet
    summary: str = ""
    symbols: list[str] = field(default_factory=list)       # public "name(sig)" lines
    names: set[str] = field(default_factory=set)           # public symbol names (incl. Class.method)
    imports: set[str] = field(default_factory=set)         # local modules imported
    is_test: bool = False


def context_settings(policy: dict) -> dict:
    c = policy.get("context", {})
    return {"file": c.get("file", "config/review_context.md"), "package": c.get("package", "demo_app"),
            "max_context_chars": int(c.get("max_context_chars", 20000)),
            "max_related_chars": int(c.get("max_related_chars", 40000)),
            "enabled": bool(c.get("enabled", True))}


# ---------------------------------------------------------------- code scanning
def _sig(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    args = [a.arg for a in fn.args.args]
    if args and args[0] in ("self", "cls"):
        args = args[1:]
    return f"{fn.name}({', '.join(args)})"


def _first_line(node) -> str:
    doc = ast.get_docstring(node) or ""
    return doc.strip().splitlines()[0] if doc.strip() else ""


def parse_module(path: str, text: str, package: str) -> ModuleInfo | None:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return None
    info = ModuleInfo(path=path, module=path[:-3].replace("/", "."), summary=_first_line(tree),
                      is_test="/tests/" in f"/{path}" or Path(path).name.startswith("test_"))
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] == package:
            info.imports.add(node.module)
        elif isinstance(node, ast.Import):
            info.imports.update(a.name for a in node.names if a.name.split(".")[0] == package)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
            info.names.add(node.name)
            info.symbols.append(f"`{_sig(node)}` — {_first_line(node)}".rstrip(" —"))
        elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            info.names.add(node.name)
            methods = [m for m in node.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))
                       and not m.name.startswith("_")]
            info.names.update(f"{node.name}.{m.name}" for m in methods)
            meth = ", ".join(_sig(m) for m in methods)
            info.symbols.append(f"`class {node.name}` — {_first_line(node)}"
                                + (f" Methods: `{meth}`" if meth else ""))
    return info


def scan_package(root: Path, package: str, overlay: dict[str, str] | None = None) -> dict[str, ModuleInfo]:
    """Parse every module of the package (overlay = PR versions of changed files)."""
    overlay = overlay or {}
    texts: dict[str, str] = {}
    pkg = root / package
    if pkg.is_dir():
        for f in sorted(pkg.rglob("*.py")):
            if "__pycache__" in f.parts:
                continue
            texts[f.relative_to(root).as_posix()] = f.read_text(encoding="utf-8", errors="replace")
    for p, t in overlay.items():
        if p.startswith(f"{package}/") and p.endswith(".py"):
            texts[p] = t
    out = {}
    for p, t in texts.items():
        if Path(p).name == "__init__.py":
            continue
        if (info := parse_module(p, t, package)) is not None:
            out[p] = info
    return out


def importers_of(module: str, infos: dict[str, ModuleInfo]) -> list[str]:
    return sorted(p for p, i in infos.items() if module in i.imports)


def tests_for(path: str, infos: dict[str, ModuleInfo]) -> list[str]:
    stem = Path(path).stem
    mod = path[:-3].replace("/", ".")
    return sorted(p for p, i in infos.items() if i.is_test and (Path(p).stem == f"test_{stem}" or mod in i.imports))


# ---------------------------------------------------------------- module map (auto section)
def render_module_map(infos: dict[str, ModuleInfo]) -> str:
    src = {p: i for p, i in infos.items() if not i.is_test}
    lines = ["| Module | Purpose | Depends on | Used by | Tests |", "|---|---|---|---|---|"]
    for p, i in sorted(src.items()):
        deps = ", ".join(sorted(d.split(".")[-1] for d in i.imports)) or "—"
        users = ", ".join(Path(u).stem for u in importers_of(i.module, src)) or "—"
        tests = ", ".join(Path(t).name for t in tests_for(p, infos)) or "**none**"
        lines.append(f"| `{p}` | {i.summary or '—'} | {deps} | {users} | {tests} |")
    lines.append("")
    for p, i in sorted(src.items()):
        lines.append(f"**`{p}`** public API:")
        lines += [f"- {s}" for s in i.symbols] or ["- (none)"]
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def splice_auto_section(doc: str, rendered: str) -> str:
    if AUTO_START not in doc or AUTO_END not in doc:
        raise ValueError("context file is missing the AUTO-GENERATED markers")
    head, rest = doc.split(AUTO_START, 1)
    _, tail = rest.split(AUTO_END, 1)
    return f"{head}{AUTO_START}\n{rendered}{AUTO_END}{tail}"


def refreshed_context(root: Path, policy: dict) -> tuple[str, str]:
    """(current file text, text with a freshly generated module map)."""
    cfg = context_settings(policy)
    path = root / cfg["file"]
    current = path.read_text(encoding="utf-8")
    return current, splice_auto_section(current, render_module_map(scan_package(root, cfg["package"])))


# ---------------------------------------------------------------- prompt context
def load_project_context(policy: dict, root: Path = ROOT) -> str:
    cfg = context_settings(policy)
    f = root / cfg["file"]
    if not cfg["enabled"] or not f.exists():
        return ""
    text = f.read_text(encoding="utf-8", errors="replace")
    return text[: cfg["max_context_chars"]]


def outline(text: str, path: str, package: str) -> str:
    """Signatures + docstrings only, for related files too large to send whole."""
    info = parse_module(path, text, package)
    if info is None:
        return ""
    return "\n".join([f"# outline of {path}: {info.summary}", *[f"# {s}" for s in info.symbols]])


def related_context(changed: dict[str, str], policy: dict, root: Path = ROOT,
                    budget: int | None = None) -> tuple[dict[str, tuple[str, str]], dict]:
    """Return ({path: (relation, text)}, metrics) for unchanged files related to the changed ones.

    Priority: callers of the changed modules > their tests > modules they import. Files are sent whole
    when they fit the budget, otherwise as an outline; files containing a possible secret are skipped.
    """
    cfg = context_settings(policy)
    package = cfg["package"]
    budget = cfg["max_related_chars"] if budget is None else min(budget, cfg["max_related_chars"])
    infos = scan_package(root, package, overlay=changed)
    changed_pkg = [p for p in changed if p in infos]
    ranked: list[tuple[str, str]] = []
    for p in changed_pkg:
        mod = infos[p].module
        ranked += [(u, f"calls {mod} (changed in this PR)") for u in importers_of(mod, infos) if not infos[u].is_test]
        ranked += [(t, f"tests for {mod}") for t in tests_for(p, infos)]
        ranked += [(d.replace(".", "/") + ".py", f"imported by {p}") for d in sorted(infos[p].imports)]
    out: dict[str, tuple[str, str]] = {}
    used, outlined, skipped = 0, [], []
    for path, why in ranked:
        if path in changed or path in out or not (root / path).is_file():
            continue
        text = (root / path).read_text(encoding="utf-8", errors="replace")
        if detect(text):
            skipped.append(path)
            continue
        text = redact(text)
        if used + len(text) > budget:
            text = outline(text, path, package)
            if not text or used + len(text) > budget:
                skipped.append(path)
                continue
            outlined.append(path)
        out[path] = (why, text)
        used += len(text)
    return out, {"related_files": list(out), "related_outlined": outlined, "related_skipped": skipped,
                 "related_chars": used}


# ---------------------------------------------------------------- drift check
def _api_block(ctx: str, path: str) -> str:
    """The module-map block describing one file (falls back to the whole context)."""
    m = re.search(rf"\*\*`{re.escape(path)}`\*\* public API:\n(.*?)(?:\n\n|\Z)", ctx, re.S)
    return m.group(1) if m else ctx


def _documented(name: str, block: str) -> bool:
    last = re.escape(name.split(".")[-1])
    return bool(re.search(rf"(`|\b)(class )?{last}(\(|`|\b)", block))


def context_drift(changed: dict[str, str], policy: dict, root: Path = ROOT,
                  pr_context: str | None = None) -> WorkerResult:
    """LOW advisory when a PR adds public API that the context file does not describe.

    Only NEW public names (PR version vs base version) are checked. If the PR also updates the context
    file, its version is used for this check (the prompt still uses the base-branch version)."""
    cfg = context_settings(policy)
    ctx = pr_context if pr_context is not None else load_project_context(policy, root)
    if not ctx:
        return WorkerResult(worker="context", status=WorkerStatus.COMPLETE, message="no context file configured")
    findings = []
    for path, text in changed.items():
        if not (path.startswith(f"{cfg['package']}/") and path.endswith(".py")):
            continue
        info = parse_module(path, text, cfg["package"])
        if info is None or info.is_test:
            continue
        base_file = root / path
        base = parse_module(path, base_file.read_text(encoding="utf-8", errors="replace"), cfg["package"]) \
            if base_file.is_file() else None
        new_names = info.names - (base.names if base else set())
        block = _api_block(ctx, path)
        missing = sorted(n for n in new_names if not _documented(n, block))
        if missing:
            findings.append(Finding(
                source="context", rule_id="context_drift", category="documentation", severity=Severity.LOW,
                file=path, description=f"New public API not described in {cfg['file']}: {', '.join(missing)}",
                recommendation="Run `python scripts/update_context.py` and describe any new business rule "
                               "in the hand-written sections, in this PR."))
    return WorkerResult(worker="context", status=WorkerStatus.COMPLETE, findings=findings,
                        message=f"{len(findings)} file(s) with undocumented public API" if findings
                        else "context file covers the changed public API")

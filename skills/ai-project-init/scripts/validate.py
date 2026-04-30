#!/usr/bin/env python3
"""
validate.py — Phase 6 mechanical gate. Runs the structural / syntactic checks
that don't need project-context (the realism-verifier subagent in Phase 5
handles every check that requires reading the analysis JSON or grepping for
contamination).

Usage:
    # validate the staging directory before promotion
    python validate.py --root /path/to/project --staging

    # validate the final installed state
    python validate.py --root /path/to/project

Exit codes:
    0 — all critical checks passed
    1 — at least one critical check failed
    2 — invalid arguments

Output (always emitted to stdout as JSON):
{
  "ok": true | false,
  "critical_failures": int,
  "warnings": int,
  "checks": [
    {
      "name": "settings_json_valid",
      "category": "structural" | "content" | "syntax",
      "severity": "critical" | "warning" | "info",
      "passed": bool,
      "details": str,
      "path": str | null
    },
    ...
  ]
}

Use --json to suppress the trailing human summary.

This script is intentionally project-agnostic. It does not know about layers,
manifest schemas, or stack-specific rules. Anything that requires reading the
analysis JSON or knowing the project's domain belongs in the realism-verifier
subagent, not here.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, asdict
from pathlib import Path


@dataclass
class Check:
    name: str
    category: str
    severity: str  # "critical" | "warning" | "info"
    passed: bool
    details: str
    path: str | None = None


REQUIRED_FILES = [
    "AGENTS.md",
    "CLAUDE.md",
    ".mcp.json",
    ".claude/settings.json",
]

# Required directories. The skill always installs these three; rules-author
# writes per-project content into them.
REQUIRED_DIRS = [
    ".claude/commands",
    ".claude/rules",
    ".claude/agents",
]

# Optional directories — present only on some projects (e.g. the rules-author
# may decide a project does not warrant any custom slash commands). Reported
# as info, never as a failure.
OPTIONAL_DIRS = [
    ".claude/skills",
    ".claude/scripts",
    ".claude/hooks",
    ".claude/output-styles",
    ".claude/prompts",
]


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------


def check_required_files(scope: Path) -> list[Check]:
    out: list[Check] = []
    for rel in REQUIRED_FILES:
        p = scope / rel
        out.append(Check(
            name=f"file_exists:{rel}",
            category="structural",
            severity="critical",
            passed=p.is_file(),
            details=f"{'found' if p.is_file() else 'MISSING'}: {p}",
            path=str(p),
        ))
    return out


def check_required_dirs(scope: Path) -> list[Check]:
    out: list[Check] = []
    for rel in REQUIRED_DIRS:
        p = scope / rel
        out.append(Check(
            name=f"dir_exists:{rel}",
            category="structural",
            severity="critical",
            passed=p.is_dir(),
            details=f"{'found' if p.is_dir() else 'MISSING'}: {p}",
            path=str(p),
        ))
    for rel in OPTIONAL_DIRS:
        p = scope / rel
        if p.is_dir():
            out.append(Check(
                name=f"dir_exists:{rel}",
                category="structural",
                severity="info",
                passed=True,
                details=f"optional dir present: {p}",
                path=str(p),
            ))
    return out


def check_hooks_executable(scope: Path) -> list[Check]:
    """Any shell script under .claude/hooks must be executable."""
    out: list[Check] = []
    hooks_dir = scope / ".claude" / "hooks"
    if not hooks_dir.is_dir():
        return out
    for script in hooks_dir.rglob("*.sh"):
        is_exec = os.access(str(script), os.X_OK)
        out.append(Check(
            name=f"hook_executable:{script.relative_to(scope)}",
            category="structural",
            severity="critical",
            passed=is_exec,
            details="executable" if is_exec else "NOT executable — run chmod +x",
            path=str(script),
        ))
    statusline = scope / ".claude" / "scripts" / "statusline.sh"
    if statusline.is_file():
        is_exec = os.access(str(statusline), os.X_OK)
        out.append(Check(
            name="statusline_executable",
            category="structural",
            severity="warning",
            passed=is_exec,
            details="executable" if is_exec else "NOT executable — run chmod +x",
            path=str(statusline),
        ))
    return out


def check_json_validity(scope: Path) -> list[Check]:
    out: list[Check] = []
    for rel in (".claude/settings.json", ".mcp.json"):
        p = scope / rel
        if not p.is_file():
            continue  # already reported by check_required_files
        try:
            json.loads(p.read_text())
            out.append(Check(
                name=f"json_valid:{rel}",
                category="syntax",
                severity="critical",
                passed=True,
                details="valid JSON",
                path=str(p),
            ))
        except json.JSONDecodeError as e:
            out.append(Check(
                name=f"json_valid:{rel}",
                category="syntax",
                severity="critical",
                passed=False,
                details=f"INVALID JSON: {e}",
                path=str(p),
            ))
    return out


def _walk_text_files(scope: Path) -> list[Path]:
    targets: list[Path] = []
    for rel in ("AGENTS.md", "CLAUDE.md", ".mcp.json", "MANIFEST.md"):
        p = scope / rel
        if p.is_file():
            targets.append(p)
    if (scope / ".claude").is_dir():
        for f in (scope / ".claude").rglob("*"):
            if not f.is_file():
                continue
            if f.suffix not in {".md", ".json", ".sh", ".yml", ".yaml"}:
                continue
            if ".staging" in f.parts or ".staging-old" in f.parts:
                continue
            targets.append(f)
    return targets


def check_no_placeholders(scope: Path) -> list[Check]:
    """No `{{VAR}}` placeholders may survive into the staged or installed tree."""
    pattern = re.compile(r"\{\{[A-Z_][A-Z0-9_]*\}\}")
    hits: list[tuple[Path, int, str]] = []
    for f in _walk_text_files(scope):
        for i, line in enumerate(f.read_text(errors="replace").splitlines(), 1):
            for m in pattern.finditer(line):
                hits.append((f, i, m.group(0)))

    if hits:
        first = hits[0]
        return [Check(
            name="no_unresolved_placeholders",
            category="content",
            severity="critical",
            passed=False,
            details=f"{len(hits)} unresolved placeholder(s); first: {first[0]}:{first[1]} -> {first[2]}",
        )]
    return [Check(
        name="no_unresolved_placeholders",
        category="content",
        severity="critical",
        passed=True,
        details="no {{VAR}} occurrences",
    )]


def check_no_conditional_fences(scope: Path) -> list[Check]:
    pattern = re.compile(r"<!--\s*/?if\s")
    hits: list[tuple[Path, int]] = []
    for f in _walk_text_files(scope):
        if f.suffix not in {".md", ".json"}:
            continue
        for i, line in enumerate(f.read_text(errors="replace").splitlines(), 1):
            if pattern.search(line):
                hits.append((f, i))

    if hits:
        return [Check(
            name="no_unprocessed_fences",
            category="content",
            severity="critical",
            passed=False,
            details=f"{len(hits)} <!-- if FLAG --> fence(s) left; first: {hits[0][0]}:{hits[0][1]}",
        )]
    return [Check(
        name="no_unprocessed_fences",
        category="content",
        severity="critical",
        passed=True,
        details="no leftover conditional fences",
    )]


def check_claude_md_redirect(scope: Path) -> list[Check]:
    p = scope / "CLAUDE.md"
    if not p.is_file():
        return []  # reported elsewhere
    content = p.read_text(errors="replace")
    has_redirect = "@AGENTS.md" in content
    return [Check(
        name="claude_md_redirect_to_agents",
        category="content",
        severity="critical",
        passed=has_redirect,
        details=("CLAUDE.md correctly references @AGENTS.md"
                 if has_redirect else "CLAUDE.md missing @AGENTS.md reference"),
        path=str(p),
    )]


def check_install_marker(scope: Path) -> list[Check]:
    p = scope / ".claude" / ".installed"
    if not p.is_file():
        return [Check(
            name="install_marker_present",
            category="structural",
            severity="warning",
            passed=False,
            details="no .claude/.installed marker — install metadata not recorded",
            path=str(p),
        )]
    try:
        marker = json.loads(p.read_text())
    except json.JSONDecodeError as e:
        return [Check(
            name="install_marker_valid",
            category="syntax",
            severity="critical",
            passed=False,
            details=f"INVALID JSON in .claude/.installed: {e}",
            path=str(p),
        )]
    required = {"skill", "version", "installed_at", "files_written"}
    missing = required - set(marker.keys())
    return [Check(
        name="install_marker_valid",
        category="content",
        severity="critical" if missing else "info",
        passed=not missing,
        details=(f"valid marker for {marker.get('skill')} v{marker.get('version')}, "
                 f"{len(marker.get('files_written', []))} files tracked"
                 if not missing else f"marker missing fields: {missing}"),
        path=str(p),
    )]


def check_manifest_present(scope: Path) -> list[Check]:
    """The skill installs MANIFEST.md at the project root. Layers, schema,
    and entries are project-specific (rules-author authors them) — we only
    check that the file exists. Schema-validity belongs in realism-verifier."""
    p = scope / "MANIFEST.md"
    if not p.is_file():
        return [Check(
            name="manifest_present",
            category="structural",
            severity="warning",
            passed=False,
            details="no MANIFEST.md at project root",
            path=str(p),
        )]
    return [Check(
        name="manifest_present",
        category="structural",
        severity="info",
        passed=True,
        details=f"MANIFEST.md present ({p.stat().st_size} bytes)",
        path=str(p),
    )]


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def run_all(scope: Path) -> list[Check]:
    checks: list[Check] = []
    checks.extend(check_required_files(scope))
    checks.extend(check_required_dirs(scope))
    checks.extend(check_hooks_executable(scope))
    checks.extend(check_json_validity(scope))
    checks.extend(check_no_placeholders(scope))
    checks.extend(check_no_conditional_fences(scope))
    checks.extend(check_claude_md_redirect(scope))
    checks.extend(check_install_marker(scope))
    checks.extend(check_manifest_present(scope))
    return checks


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, help="Project root.")
    ap.add_argument("--staging", action="store_true",
                    help="Validate the staging directory at <root>/.claude/.staging instead of the final state.")
    ap.add_argument("--json", action="store_true", help="Emit only JSON, no human summary.")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"error: --root {root} is not a directory", file=sys.stderr)
        return 2

    scope = root / ".claude" / ".staging" if args.staging else root
    if args.staging and not scope.is_dir():
        print(f"error: --staging set but {scope} doesn't exist", file=sys.stderr)
        return 2

    checks = run_all(scope)
    crit_fail = sum(1 for c in checks if c.severity == "critical" and not c.passed)
    warn = sum(1 for c in checks if c.severity == "warning" and not c.passed)

    report = {
        "ok": crit_fail == 0,
        "critical_failures": crit_fail,
        "warnings": warn,
        "scope": str(scope),
        "staging": args.staging,
        "checks": [asdict(c) for c in checks],
    }

    print(json.dumps(report, indent=2))
    if not args.json:
        print(file=sys.stderr)
        print("=" * 60, file=sys.stderr)
        print(f"  {('OK' if report['ok'] else 'FAIL')} - "
              f"{crit_fail} critical, {warn} warnings", file=sys.stderr)
        print("=" * 60, file=sys.stderr)

    return 0 if crit_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

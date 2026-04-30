#!/usr/bin/env python3
"""
upgrade.py — diff a previously-installed ai-project-init against the new
skill version and produce a per-file action plan.

The skill ships only a small set of *generic* shared assets (AGENTS-root.md,
CLAUDE.md, mcp.json, settings.json, statusline.sh, the three subagent
definitions). Everything project-specific (AGENTS.md, MANIFEST.md, rules,
commands, project-named agents) is authored by the rules-author subagent at
install time — those files have no template to diff against, so the upgrade
flow categorizes them as `authored_file` and recommends re-authoring (i.e.
re-run the analyzer + rules-author + verifier on the current project state).

Usage:
    python upgrade.py \\
        --root /path/to/project \\
        --new-skill-root /path/to/new/skills/ai-project-init \\
        --params /tmp/params.json \\
        --output /tmp/upgrade-plan.json

`--params` is a JSON file with the same generic placeholders substitute.py
fills (`PROJECT_NAME`, `PACKAGE_MANAGER`, `CLAUDE_MODEL`). It can be omitted
if the install marker recorded `params`.

Exit codes:
    0 — plan produced
    1 — invalid arguments / missing marker
    2 — installed version newer than new version (refuse downgrade)

Output: see categorize_file() docstring for the action shape.

Categories:
    unchanged          — generic-asset hash equal, nothing to do
    template_changed   — generic asset changed upstream, user file matches old; safe overwrite
    user_edited        — user edited a generic asset locally, upstream unchanged; keep
    three_way          — both upstream and user edited a generic asset; review
    added              — new generic asset present in this version but not previously installed
    removed            — old generic asset no longer ships in this version
    authored_file      — file was rules-author-authored; cannot template-diff. Recommend re-author.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

try:
    from substitute import render
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from substitute import render  # type: ignore[no-redef]


# Generic shared assets that the orchestrator copies verbatim during install.
# Anything in `assets/shared/` that matches one of these gets template-diffed.
# Anything else in the marker's `files_written` is categorized as authored.
GENERIC_ASSETS: dict[str, str] = {
    # asset-relative path → final-relative path
    "shared/CLAUDE.md": "CLAUDE.md",
    "shared/AGENTS-root.md": "AGENTS.md",  # only a fallback skeleton; rules-author overwrites
    "shared/mcp.json": ".mcp.json",
    "shared/claude/settings.json": ".claude/settings.json",
    "shared/claude/scripts/statusline.sh": ".claude/scripts/statusline.sh",
    "shared/claude/agents/project-analyzer.md": ".claude/agents/project-analyzer.md",
    "shared/claude/agents/rules-author.md": ".claude/agents/rules-author.md",
    "shared/claude/agents/realism-verifier.md": ".claude/agents/realism-verifier.md",
}


def sha256(text: str | bytes) -> str:
    if isinstance(text, str):
        text = text.encode("utf-8")
    return hashlib.sha256(text).hexdigest()[:16]


def parse_semver(v: str) -> tuple[int, int, int]:
    m = re.match(r"^(\d+)\.(\d+)\.(\d+)", v)
    if not m:
        return (0, 0, 0)
    return (int(m[1]), int(m[2]), int(m[3]))


def render_template(asset_path: Path, params: dict) -> str:
    text = asset_path.read_text(errors="replace")
    rendered, _ = render(text, params)
    return rendered


def _short_diff(new_text: str, user_text: str) -> str:
    new_lines = new_text.splitlines()
    old_lines = user_text.splitlines()
    return (f"~{abs(len(new_lines) - len(old_lines))} line delta; "
            f"old={len(old_lines)} new={len(new_lines)}")


def categorize_generic_file(
    rel_path: Path,
    new_rendered: str,
    user_path: Path,
    old_template_hash: str | None,
) -> dict[str, Any]:
    """Three-way diff for one generic shared asset."""
    new_hash = sha256(new_rendered)
    user_text = user_path.read_text(errors="replace") if user_path.is_file() else None
    user_hash = sha256(user_text) if user_text is not None else None

    if user_text is None:
        return {
            "rel_path": str(rel_path),
            "category": "added",
            "recommendation": "overwrite",
            "reason": "new in this version, no existing file",
            "old_template_hash": old_template_hash,
            "new_template_hash": new_hash,
            "user_state_hash": None,
            "diff_summary": None,
        }

    if user_hash == new_hash:
        return {
            "rel_path": str(rel_path),
            "category": "unchanged",
            "recommendation": "keep",
            "reason": "user file already matches new template",
            "old_template_hash": old_template_hash,
            "new_template_hash": new_hash,
            "user_state_hash": user_hash,
            "diff_summary": None,
        }

    if old_template_hash is None:
        return {
            "rel_path": str(rel_path),
            "category": "three_way",
            "recommendation": "review",
            "reason": "no old-template hash recorded; treat as user-modified",
            "old_template_hash": None,
            "new_template_hash": new_hash,
            "user_state_hash": user_hash,
            "diff_summary": _short_diff(new_rendered, user_text),
        }

    if user_hash == old_template_hash:
        return {
            "rel_path": str(rel_path),
            "category": "template_changed",
            "recommendation": "overwrite",
            "reason": "user file matches old template (no local edits); upgrade is safe",
            "old_template_hash": old_template_hash,
            "new_template_hash": new_hash,
            "user_state_hash": user_hash,
            "diff_summary": _short_diff(new_rendered, user_text),
        }

    # User edited AND template changed.
    return {
        "rel_path": str(rel_path),
        "category": "three_way",
        "recommendation": "review",
        "reason": "both user file and template have changed since last install",
        "old_template_hash": old_template_hash,
        "new_template_hash": new_hash,
        "user_state_hash": user_hash,
        "diff_summary": _short_diff(new_rendered, user_text),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, help="Target project root.")
    ap.add_argument("--new-skill-root", required=True,
                    help="Path to the new ai-project-init skill folder (containing assets/).")
    ap.add_argument("--params", default=None,
                    help="Path to params.json. Defaults to marker's recorded params.")
    ap.add_argument("--output", default="-", help="Path to write JSON to (default stdout).")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    skill_root = Path(args.new_skill_root).resolve()

    marker_path = root / ".claude" / ".installed"
    if not marker_path.is_file():
        print(f"error: no .claude/.installed marker at {marker_path}; "
              f"this is an upgrade flow — install first.", file=sys.stderr)
        return 1
    marker = json.loads(marker_path.read_text())

    if args.params:
        params = json.loads(Path(args.params).read_text())
    else:
        params = marker.get("params") or {}

    new_pkg = skill_root.parent.parent / ".claude-plugin" / "plugin.json"
    new_version = "0.0.0"
    if new_pkg.is_file():
        new_version = json.loads(new_pkg.read_text()).get("version", "0.0.0")

    old_version = marker.get("version", "0.0.0")
    if parse_semver(old_version) > parse_semver(new_version):
        print(f"refusing downgrade: installed {old_version} > new {new_version}",
              file=sys.stderr)
        return 2

    old_template_hashes: dict[str, str] = marker.get("template_hashes") or {}
    files_written: list[str] = list(marker.get("files_written") or [])
    actions: list[dict[str, Any]] = []
    seen_finals: set[str] = set()

    # 1. Generic shared assets — three-way diff each.
    for asset_rel, final_rel in GENERIC_ASSETS.items():
        asset_path = skill_root / "assets" / asset_rel
        if not asset_path.is_file():
            continue
        new_rendered = render_template(asset_path, params)
        action = categorize_generic_file(
            Path(final_rel),
            new_rendered,
            root / final_rel,
            old_template_hashes.get(final_rel),
        )
        actions.append(action)
        seen_finals.add(final_rel)

    # 2. Authored files from the marker — recommend re-author.
    for rel in files_written:
        if rel in seen_finals:
            continue
        target = root / rel
        actions.append({
            "rel_path": rel,
            "category": "authored_file",
            "recommendation": "re_author",
            "reason": ("file was authored from project evidence by rules-author at last install; "
                       "rerun the skill so the analyzer + rules-author refresh it from current state"),
            "old_template_hash": None,
            "new_template_hash": None,
            "user_state_hash": (sha256(target.read_text(errors="replace"))
                                if target.is_file() else None),
            "diff_summary": None,
        })

    # 3. Removed generic assets — present in marker but no longer shipped.
    for rel in files_written:
        if rel in seen_finals:
            continue
        if rel in GENERIC_ASSETS.values():
            continue  # handled above
        # already covered as authored_file
    # If a previously-installed generic asset is no longer in GENERIC_ASSETS, mark removed.
    old_generic_targets = {
        rel for rel in files_written
        if rel.endswith((".sh", "settings.json", "mcp.json", "CLAUDE.md", "AGENTS.md"))
        and rel not in seen_finals
    }
    for rel in old_generic_targets:
        actions.append({
            "rel_path": rel,
            "category": "removed",
            "recommendation": "review",
            "reason": "this generic asset was installed before but no longer ships",
            "old_template_hash": old_template_hashes.get(rel),
            "new_template_hash": None,
            "user_state_hash": (sha256((root / rel).read_text(errors="replace"))
                                if (root / rel).is_file() else None),
            "diff_summary": None,
        })

    summary = {
        "files_unchanged": sum(1 for a in actions if a["category"] == "unchanged"),
        "files_template_changed": sum(1 for a in actions if a["category"] == "template_changed"),
        "files_three_way": sum(1 for a in actions if a["category"] == "three_way"),
        "files_added_in_new": sum(1 for a in actions if a["category"] == "added"),
        "files_removed_in_new": sum(1 for a in actions if a["category"] == "removed"),
        "files_authored": sum(1 for a in actions if a["category"] == "authored_file"),
    }

    payload = json.dumps({
        "old_version": old_version,
        "new_version": new_version,
        "summary": summary,
        "actions": sorted(actions, key=lambda a: (a["category"], a["rel_path"])),
    }, indent=2)

    if args.output == "-":
        print(payload)
    else:
        Path(args.output).write_text(payload)
        print(f"wrote upgrade plan ({len(actions)} actions) to {args.output}",
              file=sys.stderr)

    return 0


if __name__ == "__main__":
    sys.exit(main())

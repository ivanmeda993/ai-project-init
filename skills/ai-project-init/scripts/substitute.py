#!/usr/bin/env python3
"""
substitute.py — apply parameter substitution + conditional fences to one
template file (or stdin → stdout). Used by the skill's Phase 3 to render
templates with the per-project values.

Usage:
    substitute.py --params params.json --in template.md --out output.md

params.json shape:
    {
      "PROJECT_NAME": "<analyzer.project.name>",
      "PACKAGE_MANAGER": "<analyzer.project.package_manager>",
      "CLAUDE_MODEL": "claude-sonnet-4-6"
    }

This script is generic — placeholder names are not hard-coded. Any
{{UPPER_SNAKE_CASE}} key in the input gets replaced with the corresponding
value from `params.json`. Conditional fences `<!-- if FLAG -->` ... `<!-- /if -->`
(plus `<!-- if NOT FLAG -->`) are also supported.

Used in Phase 3 of the skill to render the small set of generic shared
assets (CLAUDE.md, settings.json, etc.) before the rules-author subagent
authors any project-specific files.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


IF_OPEN_RE = re.compile(r"<!--\s*if\s+(NOT\s+)?([A-Z_]+)\s*-->\s*\n?")
IF_CLOSE_RE = re.compile(r"<!--\s*/if\s*-->\s*\n?")
PLACEHOLDER_RE = re.compile(r"\{\{([A-Z_]+)\}\}")


def truthy(v: Any) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        return v.lower() in ("true", "yes", "1")
    if v is None:
        return False
    return bool(v)


def apply_conditionals(text: str, params: dict[str, Any]) -> str:
    """Process `<!-- if FLAG -->` ... `<!-- /if -->` fences with proper nesting.

    Walks the string left-to-right, finding the next opening fence and the
    matching closing fence by counting nested opens. Inner fences are processed
    first via recursion on the captured body.
    """

    def process(t: str) -> str:
        out: list[str] = []
        i = 0
        while i < len(t):
            m = IF_OPEN_RE.search(t, i)
            if not m:
                out.append(t[i:])
                break
            # Append everything up to the next opening fence verbatim.
            out.append(t[i : m.start()])

            is_not = bool(m.group(1))
            flag = m.group(2)
            depth = 1
            j = m.end()
            close_start = close_end = -1
            # Walk forward counting nested opens until depth reaches zero.
            while j < len(t):
                next_open = IF_OPEN_RE.search(t, j)
                next_close = IF_CLOSE_RE.search(t, j)
                if not next_close:
                    raise ValueError(f"Unclosed conditional: <!-- if {flag} -->")
                if next_open and next_open.start() < next_close.start():
                    depth += 1
                    j = next_open.end()
                else:
                    depth -= 1
                    if depth == 0:
                        close_start = next_close.start()
                        close_end = next_close.end()
                        break
                    j = next_close.end()
            else:
                raise ValueError(f"Unclosed conditional: <!-- if {flag} -->")

            body = t[m.end() : close_start]
            flag_val = truthy(params.get(flag, False))
            keep = (not is_not and flag_val) or (is_not and not flag_val)
            if keep:
                # Recurse into the kept body so inner fences resolve too.
                out.append(process(body))
            i = close_end
        return "".join(out)

    return process(text)


def apply_substitutions(text: str, params: dict[str, Any]) -> tuple[str, list[str]]:
    """Replace {{VAR}} occurrences and return (text, missed)."""
    missed: list[str] = []

    # Sort keys longest first to avoid prefix collision.
    keys = sorted(params.keys(), key=len, reverse=True)
    for k in keys:
        v = params[k]
        if v is None or isinstance(v, bool):
            continue
        text = text.replace("{{" + k + "}}", str(v))

    for m in PLACEHOLDER_RE.finditer(text):
        if m.group(1) not in missed:
            missed.append(m.group(1))
    return text, missed


def render(template_text: str, params: dict[str, Any]) -> tuple[str, list[str]]:
    text = apply_conditionals(template_text, params)
    return apply_substitutions(text, params)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--params", required=True, help="Path to JSON params file.")
    ap.add_argument("--in", dest="infile", required=True, help="Input template path.")
    ap.add_argument("--out", required=True, help="Output path.")
    ap.add_argument("--strict", action="store_true", help="Fail if any placeholder is unresolved.")
    args = ap.parse_args()

    params = json.loads(Path(args.params).read_text())
    text = Path(args.infile).read_text()

    rendered, missed = render(text, params)

    if missed and args.strict:
        print(f"error: unresolved placeholders in {args.infile}: {missed}", file=sys.stderr)
        return 2

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(rendered)

    if missed:
        print(f"warn: {args.infile}: unresolved {missed}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

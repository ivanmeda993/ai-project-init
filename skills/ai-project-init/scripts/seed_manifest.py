#!/usr/bin/env python3
"""
seed_manifest.py — scan a TS/TSX UI library and emit one JSON record per file
that the bootstrap-ds-agents skill turns into MANIFEST.md entries.

The script is regex-based, not a real TS parser. That's intentional — it should
work without installing dependencies, and the agent does the final cleanup pass
with the user. False positives are fine; the agent re-reads each entry before
writing it.

Usage:
    python seed_manifest.py \
        --root /path/to/project \
        --components packages/ui/src/components \
        --blocks packages/ui/src/blocks \
        --templates packages/ui/src/templates \
        --import-prefix @workspace/ui \
        --output /tmp/manifest-seed.json

Output is a single JSON array on stdout (or written to --output if provided).
Each record looks like:

    {
        "file": "packages/ui/src/components/button.tsx",
        "layer_guess": "primitive",
        "exports": ["Button", "ButtonProps", "buttonVariants"],
        "primary_export": "Button",
        "props_type": "ButtonProps",
        "props_signature": "variant?: 'default' | 'outline' | ...",
        "jsdoc_first_line": "Pill-radius action button with DS variants.",
        "imports_radix": true,
        "imports_lucide_icons": ["ChevronRight"],
        "uses_class_variance_authority": true,
        "filename_keywords": ["button"],
        "import_path": "@workspace/ui/components/button"
    }
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

# ---------- regex helpers ----------

NAMED_EXPORT = re.compile(
    r"^export\s+(?:const|function|class|type|interface|enum)\s+([A-Za-z_][A-Za-z0-9_]*)",
    re.MULTILINE,
)
EXPORT_LIST = re.compile(r"^export\s*\{\s*([^}]+)\s*\}", re.MULTILINE)
DEFAULT_EXPORT = re.compile(r"^export\s+default\s+(?:function\s+)?([A-Za-z_][A-Za-z0-9_]*)", re.MULTILINE)

PROPS_TYPE = re.compile(
    r"(?:export\s+)?(?:type|interface)\s+([A-Za-z_][A-Za-z0-9_]*Props)\b",
)

JSDOC = re.compile(r"/\*\*\s*\n((?:\s*\*[^\n]*\n)+)\s*\*/", re.MULTILINE)

IMPORT_FROM = re.compile(
    r"""^\s*import\s+(?:[^'"]*?\s+from\s+)?['"]([^'"]+)['"]""",
    re.MULTILINE,
)

LUCIDE_NAMED_IMPORT = re.compile(
    r"""import\s*(?:type\s+)?\{\s*([^}]*?)\s*\}\s*from\s*['"]lucide-react['"]""",
    re.MULTILINE,
)

PROPS_BLOCK_TYPE = re.compile(
    r"(?:export\s+)?type\s+([A-Za-z_][A-Za-z0-9_]*Props)\s*=\s*([^;]+);",
    re.DOTALL,
)
PROPS_BLOCK_INTERFACE = re.compile(
    r"(?:export\s+)?interface\s+([A-Za-z_][A-Za-z0-9_]*Props)\s*(?:extends\s+[^{]+)?\{([^}]*)\}",
    re.DOTALL,
)

CVA_USAGE = re.compile(r"\bcva\s*\(|class-variance-authority", re.MULTILINE)

VARIANT_OPTIONS = re.compile(r"variants:\s*\{([^}]*)\}", re.DOTALL)


def find_files(root: Path, subdir: str) -> list[Path]:
    if not subdir:
        return []
    base = root / subdir
    if not base.is_dir():
        return []
    out: list[Path] = []
    for p in base.rglob("*.tsx"):
        # skip tests / stories
        name = p.name.lower()
        if any(name.endswith(s) for s in (".test.tsx", ".spec.tsx", ".stories.tsx")):
            continue
        if "/__tests__/" in str(p):
            continue
        out.append(p)
    return out


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="replace")


def collect_named_exports(src: str) -> list[str]:
    direct = NAMED_EXPORT.findall(src)
    grouped: list[str] = []
    for block in EXPORT_LIST.findall(src):
        for ident in (s.strip() for s in block.split(",")):
            if not ident:
                continue
            # handle `export { Foo as Bar }`
            ident = ident.split(" as ")[-1].strip()
            grouped.append(ident)
    defaults = DEFAULT_EXPORT.findall(src)
    seen: dict[str, None] = {}
    for n in defaults + direct + grouped:
        if n and n not in seen:
            seen[n] = None
    return list(seen.keys())


def first_jsdoc_line(src: str, near_line: int = 0) -> str | None:
    """Return the first non-empty line of the first JSDoc block."""
    blocks = JSDOC.findall(src)
    for b in blocks:
        for raw in b.splitlines():
            line = re.sub(r"^\s*\*\s?", "", raw).strip()
            if line and not line.startswith("@"):
                return line
    return None


def extract_props(src: str) -> tuple[str | None, str | None]:
    """Return (props_type_name, single-line props signature) or (None, None)."""
    m = PROPS_BLOCK_TYPE.search(src)
    if m:
        body = m.group(2)
        return m.group(1), _flatten(body)
    m = PROPS_BLOCK_INTERFACE.search(src)
    if m:
        body = m.group(2)
        return m.group(1), _flatten(body)
    # fallback to just the type name
    m = PROPS_TYPE.search(src)
    if m:
        return m.group(1), None
    return None, None


def _flatten(body: str) -> str:
    body = re.sub(r"//[^\n]*", "", body)
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.DOTALL)
    body = re.sub(r"\s+", " ", body).strip()
    body = body.replace(" ;", ";")
    return body


def extract_imports(src: str) -> list[str]:
    return IMPORT_FROM.findall(src)


def extract_lucide_icons(src: str) -> list[str]:
    out: list[str] = []
    for m in LUCIDE_NAMED_IMPORT.findall(src):
        for ident in (s.strip() for s in m.split(",")):
            ident = ident.replace("type ", "").split(" as ")[0].strip()
            if ident and ident not in out:
                out.append(ident)
    return out


def extract_variant_options(src: str) -> list[str]:
    """Pull literal option strings from a `variants:` block in a CVA call."""
    out: list[str] = []
    for block in VARIANT_OPTIONS.findall(src):
        for s in re.findall(r'["\']([a-zA-Z0-9_-]+)["\']', block):
            if s not in out:
                out.append(s)
    return out


def kebab(name: str) -> str:
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", name).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s


def filename_keywords(file: Path) -> list[str]:
    """Return kebab-case keywords from the filename. For folder-first templates
    (foo-bar-template/index.tsx) use the parent folder name instead of `index`."""
    base = file.stem
    if base == "index" and file.parent.name:
        base = file.parent.name
    return [s for s in base.split("-") if s]


def primary_export(exports: list[str], file: Path) -> str | None:
    """Pick the most likely primary export — usually a PascalCase name matching the filename."""
    if not exports:
        return None
    expected = "".join(part.capitalize() for part in filename_keywords(file))
    for e in exports:
        if e == expected:
            return e
    # fallback: first PascalCase non-Props export
    for e in exports:
        if e[0].isupper() and not e.endswith("Props") and not e.endswith("Variants"):
            return e
    return exports[0]


DEFAULT_LAYER_FOLDER: dict[str, str] = {
    "primitive": "components",
    "block": "blocks",
    "template": "templates",
}


def import_path(
    prefix: str,
    layer: str,
    file: Path,
    root_subdir: str,
    layer_folder: dict[str, str],
) -> str:
    """Build the public import path. For folder-first templates
    (templates/<name>/index.tsx) drop the trailing /index."""
    rel = file.with_suffix("")
    parts = list(rel.parts)
    # strip leading parts up to the layer subfolder
    if root_subdir:
        anchor = Path(root_subdir).parts[-1]
        if anchor in parts:
            i = parts.index(anchor)
            parts = parts[i + 1 :]
    # folder-first templates: strip trailing /index
    if parts and parts[-1] == "index":
        parts = parts[:-1]
    folder = layer_folder.get(layer, layer + "s")
    base = f"{prefix}/{folder}" if folder else prefix
    return base + "/" + "/".join(parts) if parts else base


def scan_one(
    file: Path,
    layer: str,
    root: Path,
    prefix: str,
    subdir: str,
    layer_folder: dict[str, str],
) -> dict[str, Any]:
    src = read(file)
    exports = collect_named_exports(src)
    primary = primary_export(exports, file)
    props_type, props_sig = extract_props(src)
    return {
        "file": str(file.relative_to(root)),
        "layer_guess": layer,
        "exports": exports,
        "primary_export": primary,
        "props_type": props_type,
        "props_signature": props_sig,
        "jsdoc_first_line": first_jsdoc_line(src),
        "imports_radix": any("@radix-ui/" in p for p in extract_imports(src)),
        "imports_lucide_icons": extract_lucide_icons(src),
        "uses_class_variance_authority": bool(CVA_USAGE.search(src)),
        "variant_option_literals": extract_variant_options(src),
        "filename_keywords": filename_keywords(file),
        "import_path": (
            import_path(prefix, layer, file, subdir, layer_folder) if primary else None
        ),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, help="Target project root.")
    ap.add_argument("--components", default="", help="Components subdir, repo-relative.")
    ap.add_argument("--blocks", default="", help="Blocks subdir, repo-relative.")
    ap.add_argument("--templates", default="", help="Templates subdir, repo-relative.")
    ap.add_argument("--import-prefix", required=True, help="UI import alias, e.g. @workspace/ui.")
    ap.add_argument(
        "--components-folder",
        default="components",
        help="Layer folder used in the import path for primitives (default: 'components'). "
        "Use 'ui' for shadcn-style single-app layouts where imports look like '@/components/ui/button'.",
    )
    ap.add_argument(
        "--blocks-folder",
        default="blocks",
        help="Layer folder used in the import path for blocks (default: 'blocks').",
    )
    ap.add_argument(
        "--templates-folder",
        default="templates",
        help="Layer folder used in the import path for templates (default: 'templates').",
    )
    ap.add_argument("--output", default="-", help="Path to write JSON to (default stdout).")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"error: --root {root} is not a directory", file=sys.stderr)
        return 2

    layer_folder: dict[str, str] = {
        "primitive": args.components_folder,
        "block": args.blocks_folder,
        "template": args.templates_folder,
    }

    records: list[dict[str, Any]] = []
    layers = [
        ("primitive", args.components),
        ("block", args.blocks),
        ("template", args.templates),
    ]
    for layer, subdir in layers:
        for f in find_files(root, subdir):
            records.append(scan_one(f, layer, root, args.import_prefix, subdir, layer_folder))

    payload = json.dumps(records, indent=2)
    if args.output == "-":
        print(payload)
    else:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(payload, encoding="utf-8")
        print(f"wrote {len(records)} records to {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

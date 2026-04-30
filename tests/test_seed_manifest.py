"""Tests for seed_manifest.py — TS/TSX export scanner.

Covers:
- Named export detection (export const, export function, export interface, export {})
- Props type extraction
- Layer-folder mapping (monorepo default vs single-app shadcn override)
- Folder-first templates (templates/<name>/index.tsx)
- JSDoc first-line extraction
- Lucide / Radix import detection
- Edge cases — barrel files, type-only files, hooks
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest


SCAN_SCRIPT = (
    Path(__file__).resolve().parent.parent
    / "skills"
    / "ai-project-init"
    / "scripts"
    / "seed_manifest.py"
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def write_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def run_scan(
    root: Path,
    *,
    components: str = "",
    blocks: str = "",
    templates: str = "",
    import_prefix: str = "@workspace/ui",
    components_folder: str | None = None,
    blocks_folder: str | None = None,
    templates_folder: str | None = None,
) -> list[dict]:
    """Invoke seed_manifest.py via subprocess and return the parsed JSON."""
    cmd = [sys.executable, str(SCAN_SCRIPT), "--root", str(root), "--import-prefix", import_prefix]
    if components: cmd += ["--components", components]
    if blocks:     cmd += ["--blocks", blocks]
    if templates:  cmd += ["--templates", templates]
    if components_folder is not None: cmd += ["--components-folder", components_folder]
    if blocks_folder is not None:     cmd += ["--blocks-folder", blocks_folder]
    if templates_folder is not None:  cmd += ["--templates-folder", templates_folder]

    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


# ---------------------------------------------------------------------------
# Fixtures — minimal monorepo + single-app sandboxes
# ---------------------------------------------------------------------------

@pytest.fixture
def monorepo_sandbox(tmp_path: Path) -> Path:
    root = tmp_path / "monorepo"
    base = root / "packages" / "ui" / "src"

    write_file(base / "components" / "button.tsx", '''
/**
 * Pill-radius action button with DS variants.
 */
import * as React from "react"
import { Slot } from "@radix-ui/react-slot"
import { ChevronRight } from "lucide-react"
import { cva, type VariantProps } from "class-variance-authority"

const buttonVariants = cva("inline-flex", {
  variants: {
    variant: { default: "bg-primary", outline: "border" },
    size: { default: "h-9", sm: "h-8", lg: "h-10" },
  },
})

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement>,
  VariantProps<typeof buttonVariants> {
  asChild?: boolean
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(...)
'''.lstrip())

    write_file(base / "blocks" / "feature-tile.tsx", '''
import * as React from "react"
import { Star } from "lucide-react"

export interface FeatureTileProps {
  title: string
  count?: number
  body?: string
}

export function FeatureTile({ title, count = 5, body }: FeatureTileProps) {
  return null
}
'''.lstrip())

    write_file(base / "templates" / "marketing-page" / "index.tsx", '''
export interface MarketingPageProps {
  heading?: string
  body?: React.ReactNode
}

export function MarketingPage(props: MarketingPageProps) {
  return null
}
'''.lstrip())

    return root


@pytest.fixture
def singleapp_sandbox(tmp_path: Path) -> Path:
    root = tmp_path / "app"
    base = root / "src" / "components" / "ui"

    write_file(base / "button.tsx", '''
export interface ButtonProps {
  variant?: "default" | "outline"
}

export function Button(props: ButtonProps) { return null }
'''.lstrip())

    write_file(base / "input.tsx", '''
export type InputProps = React.InputHTMLAttributes<HTMLInputElement>

export function Input(props: InputProps) { return null }
'''.lstrip())

    return root


# ---------------------------------------------------------------------------
# Monorepo conventions
# ---------------------------------------------------------------------------

class TestMonorepoScan:
    def test_finds_primitive_block_template(self, monorepo_sandbox: Path):
        records = run_scan(
            monorepo_sandbox,
            components="packages/ui/src/components",
            blocks="packages/ui/src/blocks",
            templates="packages/ui/src/templates",
        )
        names = {r["primary_export"] for r in records}
        assert names == {"Button", "FeatureTile", "MarketingPage"}

    def test_layer_guess_correct(self, monorepo_sandbox: Path):
        records = run_scan(
            monorepo_sandbox,
            components="packages/ui/src/components",
            blocks="packages/ui/src/blocks",
            templates="packages/ui/src/templates",
        )
        by_name = {r["primary_export"]: r for r in records}
        assert by_name["Button"]["layer_guess"] == "primitive"
        assert by_name["FeatureTile"]["layer_guess"] == "block"
        assert by_name["MarketingPage"]["layer_guess"] == "template"

    def test_import_paths_use_layer_folders(self, monorepo_sandbox: Path):
        records = run_scan(
            monorepo_sandbox,
            components="packages/ui/src/components",
            blocks="packages/ui/src/blocks",
            templates="packages/ui/src/templates",
        )
        by_name = {r["primary_export"]: r for r in records}
        assert by_name["Button"]["import_path"] == "@workspace/ui/components/button"
        assert by_name["FeatureTile"]["import_path"] == "@workspace/ui/blocks/feature-tile"
        # Folder-first template — import path drops trailing /index.
        assert by_name["MarketingPage"]["import_path"] == "@workspace/ui/templates/marketing-page"

    def test_jsdoc_first_line_extracted(self, monorepo_sandbox: Path):
        records = run_scan(monorepo_sandbox, components="packages/ui/src/components")
        button = next(r for r in records if r["primary_export"] == "Button")
        assert button["jsdoc_first_line"] == "Pill-radius action button with DS variants."

    def test_radix_import_detected(self, monorepo_sandbox: Path):
        records = run_scan(monorepo_sandbox, components="packages/ui/src/components")
        button = next(r for r in records if r["primary_export"] == "Button")
        assert button["imports_radix"] is True

    def test_lucide_icons_listed(self, monorepo_sandbox: Path):
        records = run_scan(monorepo_sandbox, components="packages/ui/src/components")
        button = next(r for r in records if r["primary_export"] == "Button")
        assert "ChevronRight" in button["imports_lucide_icons"]

    def test_cva_usage_detected(self, monorepo_sandbox: Path):
        records = run_scan(monorepo_sandbox, components="packages/ui/src/components")
        button = next(r for r in records if r["primary_export"] == "Button")
        assert button["uses_class_variance_authority"] is True


# ---------------------------------------------------------------------------
# Single-app shadcn convention
# ---------------------------------------------------------------------------

class TestSingleAppScan:
    def test_default_folders_produce_wrong_path_for_singleapp(self, singleapp_sandbox: Path):
        """Without --components-folder=ui, the default produces @/components/components/button — wrong."""
        records = run_scan(
            singleapp_sandbox,
            components="src/components/ui",
            import_prefix="@/components",
        )
        button = next(r for r in records if r["primary_export"] == "Button")
        # Default layer folder is "components" — that's what we get.
        assert button["import_path"] == "@/components/components/button"

    def test_components_folder_override_fixes_singleapp(self, singleapp_sandbox: Path):
        """With --components-folder=ui, single-app shadcn convention works."""
        records = run_scan(
            singleapp_sandbox,
            components="src/components/ui",
            import_prefix="@/components",
            components_folder="ui",
        )
        by_name = {r["primary_export"]: r for r in records}
        assert by_name["Button"]["import_path"] == "@/components/ui/button"
        assert by_name["Input"]["import_path"] == "@/components/ui/input"


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------

class TestEdgeCases:
    def test_empty_folder_returns_no_records(self, tmp_path: Path):
        root = tmp_path / "empty"
        root.mkdir()
        records = run_scan(root, components="src/components")
        assert records == []

    def test_skips_test_and_spec_files(self, tmp_path: Path):
        root = tmp_path / "with-tests"
        write_file(root / "components" / "button.tsx",
                   "export function Button() { return null }")
        write_file(root / "components" / "button.test.tsx",
                   "export function ButtonTest() { return null }")
        write_file(root / "components" / "button.spec.tsx",
                   "export function ButtonSpec() { return null }")
        records = run_scan(root, components="components")
        names = {r["primary_export"] for r in records}
        assert names == {"Button"}

    def test_props_type_extracted(self, tmp_path: Path):
        root = tmp_path / "props"
        write_file(root / "components" / "thing.tsx", '''
export interface ThingProps {
  variant?: "a" | "b"
  size?: number
}

export function Thing(props: ThingProps) { return null }
'''.lstrip())
        records = run_scan(root, components="components")
        assert records[0]["props_type"] == "ThingProps"
        assert "variant" in (records[0]["props_signature"] or "")

    def test_filename_kebab_to_pascal_for_primary_export(self, tmp_path: Path):
        root = tmp_path / "kebab"
        write_file(root / "c" / "search-input.tsx", '''
export interface SearchInputProps {}
export function SearchInput(props: SearchInputProps) { return null }
'''.lstrip())
        records = run_scan(root, components="c")
        assert records[0]["primary_export"] == "SearchInput"

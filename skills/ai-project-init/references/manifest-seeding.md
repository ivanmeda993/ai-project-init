# MANIFEST Seeding

Optional Phase 8 algorithm for converting an existing source tree into a populated `MANIFEST.md`. Runs after the install promotes (Phase 7) and only on user request.

## Goal

For a project that already has substantial source but a fresh `MANIFEST.md`, produce one entry per public export under each layer the rules-author defined in `analysis.manifest_schema`. The output must be good enough that any project-specific reuse-discovery rule can match against it on the first run.

## Inputs

- `analysis.manifest_schema.layers` — the layer list the rules-author authored. Each layer has a `name`, `path_pattern`, `description`, and `entry_fields`.
- `analysis.project.language` — used to pick the scanner mode (TS/TSX scanner is the default; other languages can be added).
- `<root>/MANIFEST.md` — the staged or already-promoted manifest, with one section per layer and a placeholder note inside each.

## Algorithm

### Step 1 — Run the auto-scan script

`scripts/seed_manifest.py` is a TS/TSX-only export scanner. It walks the directories you point it at and emits one JSON record per file:

```json
{
  "file": "<rel-path-from-root>",
  "layer_guess": "primitive | block | template",
  "exports": ["<named-export-1>", "<named-export-2>"],
  "primary_export": "<best-guess-default>",
  "props_type": "<TS interface name if found>",
  "props_signature": "<extracted prop list, if applicable>",
  "jsdoc_first_line": "<first JSDoc sentence above primary export, if any>",
  "imports_radix": <bool>,
  "imports_lucide_icons": [...],
  "uses_class_variance_authority": <bool>,
  "variant_option_literals": [...],
  "filename_keywords": [...],
  "import_path": "<computed-import-string>"
}
```

Run it from the workspace bash:

```bash
python <skill-root>/scripts/seed_manifest.py \
  --root <project-root> \
  --components <layer-1-path> \
  --blocks <layer-2-path> \
  --templates <layer-3-path> \
  --import-prefix <project-import-alias> \
  --output /tmp/manifest-seed.json
```

The flag names mirror an earlier UI-oriented schema. They map to **arbitrary directories** — pass any layer's path under `--components` (it will be tagged `layer_guess: "primitive"`), any second directory under `--blocks` (tagged `block`), any third under `--templates` (tagged `template`). The orchestrator re-tags the records to the actual layer names declared in `analysis.manifest_schema.layers` before showing them to the user.

The script never writes to the project — it reads and emits JSON.

### Limitations of the current scanner

- **TypeScript / TSX only.** Python, Go, Rust, Swift, etc. projects need manual MANIFEST entries for now.
- **Three-bucket cap.** The current CLI accepts at most three input directories. Projects whose `manifest_schema` declares more than three layers should run the scanner once per ≤3-layer batch, or populate the additional layers manually.
- **Project-agnostic layer naming is a future enhancement.** A future version will accept `--layers <json-array>` to remove the three-bucket constraint. Until then, the orchestrator picks the first three TS/TSX-amenable layers from `manifest_schema` and passes them as `--components/--blocks/--templates`; remaining layers are surfaced to the user as "manual-entry layers".

### Step 2 — Convert each record into a manifest entry

The `entry_fields` declared in the analysis JSON drive the YAML schema. Build the entry shape per record using only fields the analysis declared. Common fields include `name`, `path`, `purpose`, `exports`, `depends_on`, plus any project-specific fields. The orchestrator does **not** ship a fixed entry schema — it follows the analysis.

If the analysis declared a `purpose` field, fill it from this priority list:

1. JSDoc comment immediately above the primary export (`/** … */`)
2. README / docs page in a sibling folder if it documents this export
3. First sentence of any inline comment block at the top of the file
4. Inferred from filename + props/exports

If no source is reliable, mark `purpose: "TODO — describe"` and surface to the user for review.

If the analysis declared a `tags`-style field for matching, derive tags from filename keywords, the imports list, and prop variant literals. Aim for 3–6 tags. Less than 2 means the entry can't be matched; more than 8 is noise.

### Step 3 — Bucket entries into layers

Use the `layer` field from the seed_manifest output (already aligned with `analysis.manifest_schema.layers`). Each entry lands under the section header in `MANIFEST.md` that matches its layer name.

If a record's path matches multiple layer patterns (e.g. an entry sits in both `services/` and `core/`), pick the most specific layer (the one with the longer or more specific `path_pattern`) and ask the user to confirm.

### Step 4 — Surface in batches

Don't dump 50 entries on the user at once. Show ≤10 entries per `AskUserQuestion` round. For each batch:

```
Batch 1/N — <layer name> (10 entries)

[show YAML preview]

approve / edit / skip-this-entry / abort
```

- **edit** — user names which entries need changes; apply per-entry.
- **skip-this-entry** — exclude that entry from the write.
- **abort** — save the partial result and stop.

### Step 5 — Write to MANIFEST.md

After every batch is approved, append the entries to the appropriate section in `<root>/MANIFEST.md`. Preserve the user's batch order — don't re-sort.

After all batches complete, run a sanity pass:

- Every entry has the analysis-declared required fields.
- No duplicate `name` values within a layer.
- No entries placed under a layer header whose `path_pattern` doesn't match the entry's path.

## Edge cases

- **Multiple exports per file**. Default: emit one entry per top-level export, sharing `import` / `path`. Ask the user if uncertain.
- **Re-exports / barrel files** (`index.ts` that re-exports everything). Detect and skip — barrels aren't manifest-worthy unless the layer's pattern explicitly covers them.
- **CSS-only utilities or pure-helper files**. Skip — they aren't manifest-worthy unless the analysis declared a layer for them.
- **Hooks / generic utilities**. Skip unless the analysis declared a layer (e.g. `hooks/`).
- **Type-only files**. Skip.

## Languages other than TypeScript / JavaScript

The default scanner is regex-based and tuned for TS/TSX. For Python (`pyproject.toml` projects), Go (`go.mod`), Rust (`Cargo.toml`), etc.:

- The current `seed_manifest.py` will report layers it can't seed under `warnings`.
- The user populates those layers manually using the rules-author's MANIFEST schema as the structure guide.
- Future versions of the skill may ship language-specific scanners; the orchestrator should not block on absent ones.

## Quality bar

Before declaring success, spot-check 3 random entries per layer:

1. Is the `path` correct?
2. Are the matching fields useful for reuse discovery, or too generic to be informative?
3. Does the `purpose` (or equivalent) read like something an agent would use to make a reuse decision?

If any spot-check fails, re-run that entry's pass with the user.

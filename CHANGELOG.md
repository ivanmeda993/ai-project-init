# Changelog

All notable changes to `ai-project-init` will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.0] — 2026-04-30

### Changed (breaking)

The skill no longer ships pre-built command packs. v0.1's pack-driven design
produced rules and slash commands that contained verbatim references to one
specific source project's vocabulary (atomic-design, named components, monorepo
paths) — `{{VAR}}` substitution could swap the paths but not the vocabulary,
so installs on unrelated projects produced files full of dead links and
foreign concepts.

v0.2 replaces packs with **three subagents** that read the actual project
and author every project-specific file from scratch:

- `project-analyzer` — read-only; emits a structured analysis JSON describing
  stack, conventions, domain vocabulary, recommended rule topics, recommended
  slash commands, recommended agents, and a project-specific MANIFEST schema.
- `rules-author` — staging-only writer; authors AGENTS.md, MANIFEST.md,
  `.claude/rules/<topic>.md`, `.claude/commands/<name>.md`,
  `.claude/agents/<name>.md` from scratch using only what the analyzer
  surfaced. No template substitution. No imported vocabulary.
- `realism-verifier` — read-only gate; checks paths exist, aliases resolve,
  packages are real, slash-command targets are real folders, and no
  contamination tokens leaked in. Returns pass / fail per file with corrections.

The orchestrator is otherwise unchanged in shape: marker check → analyzer →
plan review → copy generic shared assets → rules-author → verifier → mechanical
validate → atomic promote. Atomic install via `.claude/.staging/` and the
`.claude/.installed` marker survive verbatim.

### Added

- `assets/shared/claude/agents/project-analyzer.md`, `rules-author.md`,
  `realism-verifier.md` — the three subagent definitions, each ~150 lines
  with strict guardrails (no invention, real-paths-only, contamination
  blocklist, evidence allowlist).
- The realism-verifier ships an explicit contamination blocklist (literal
  tokens from prior pack-era leaks) plus an allowlist mechanism keyed off
  the analyzer's surfaced vocabulary. Suspicious-token scanning surfaces
  warnings the orchestrator shows the user before promote.

### Removed

- `assets/command-packs/` — all three packs (`ui-design-system`,
  `backend-api`, `library`). Source of the v0.1 contamination.
- `scripts/detect_stack.py` — replaced by `project-analyzer` subagent.
- `scripts/compose_pack.py` — no more packs to compose.
- `scripts/author_agents_md.py` — replaced by `rules-author` subagent.
- `scripts/author_command.py` — replaced by `rules-author` subagent.
- `references/agents-md-authoring.md` — encoded the v0.1 author_agents_md
  algorithm; obsolete under the new pipeline.
- `references/parameterization.md` — pack-era variable map.
- `references/stack-detection.md` — pack-era detection heuristics.
- `assets/shared/claude/hooks/reuse-audit.sh` and `README.md` — UI-specific
  hook with hardcoded primitive/block import vocabulary.
- `assets/shared/claude/output-styles/design-system.md` — UI-DS specific
  output style. Project-specific output styles are now the rules-author's
  job (when the project warrants one).

### Refactored

- `scripts/validate.py` — dropped pack-era requirements (`reuse-audit.sh`
  hook, `design-system.md` output style, hardcoded MANIFEST schema with
  `semantic-tags`). Now generic: required files, required dirs, JSON
  validity, no `{{VAR}}` leftover, no leftover `<!-- if -->` fences,
  CLAUDE.md → @AGENTS.md redirect, install marker shape.
- `scripts/upgrade.py` — pack-era heuristics removed. Three-way diff now
  runs only on the small set of generic shared assets; rules-author-authored
  files are categorized as `authored_file` and recommended for re-author
  via fresh analyzer + rules-author run.
- `scripts/substitute.py` — docstring example neutralized. Mechanics
  unchanged.
- Shared assets (`CLAUDE.md`, `settings.json`, `mcp.json`, `AGENTS-root.md`)
  reduced to truly generic baseline. Permissions allow-list trimmed; the
  rules-author appends per-project entries derived from `analysis.project.scripts`
  and `analysis.stack`.
- All references files (`idempotency-and-rollback.md`, `manifest-seeding.md`,
  `manifest-shape-example.md`, `research-best-practices.md`,
  `research-fallback-urls.md`) rewritten to match the new pipeline. The
  former `example-manifest-from-magic-digs.md` (1100+ lines of one specific
  project's manifest) was deleted and replaced with a short
  `manifest-shape-example.md` showing three deliberately different small
  examples (backend, library, data pipeline) all explicitly labeled as
  illustrative shape, not a template.

### Tests

- Dropped `tests/test_compose_pack.py` and `tests/test_detect_stack.py`
  (corresponding scripts removed).
- Kept `tests/test_substitute.py` and `tests/test_seed_manifest.py`.
- Added edge-case tests to `test_substitute.py`: shared-prefix keys,
  surrounding punctuation, multi-line repeated substitution, three-level
  nesting, multiple independent blocks, NOT-with-missing-flag,
  chained-substitution.
- Test fixtures renamed from pack-era vocabulary (`ReviewCard`,
  `AboutTemplate`) to neutral fixtures (`FeatureTile`, `MarketingPage`).

## [0.1.0] — 2026-04-30

Initial public release. Pack-driven architecture (deprecated in 0.2.0).

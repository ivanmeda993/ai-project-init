# ai-project-init

> Initialize any project for Claude Code. Three subagents author `AGENTS.md`, `MANIFEST.md`, `.claude/rules/`, `.claude/commands/`, `.claude/agents/`, `.mcp.json`, and `settings.json` from your project's actual evidence — no pre-built packs, no template vocabulary, no fixed taxonomy. Works on UI design systems, backend APIs, libraries, mobile apps, CLIs, ML pipelines, and anything in between.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)
[![Plugin](https://img.shields.io/badge/Claude%20Code-Plugin-blue)](#install)
[![Tests](https://img.shields.io/badge/tests-52%20passing-green)](./tests)
[![Skill](https://img.shields.io/badge/Skill-0.2.0-green)](#)

## What it does

`ai-project-init` is a Claude Code skill that bootstraps an agent system tailored to **the project it actually lands on**. The skill itself ships no opinion about what kind of project that is — there are no pre-built "UI" or "backend" or "library" packs, no atomic-design or layered-architecture vocabulary baked in. Whatever lands in the user's `.claude/` is authored at install time from evidence the project-analyzer subagent extracted from the real codebase.

## How it works

Three subagents and a thin orchestrator:

1. **`project-analyzer`** (read-only). Walks `package.json` / `pyproject.toml` / `Cargo.toml` / `go.mod` / etc., framework configs, README, sample source files, existing AI configs. Emits one structured **analysis JSON** describing stack, conventions, domain vocabulary, recommended rule topics, recommended slash commands, recommended agents, and a project-specific MANIFEST schema.

2. **`rules-author`** (writes only into `.claude/.staging/`). Reads the analysis JSON. Authors `AGENTS.md`, `MANIFEST.md`, `.claude/rules/<topic>.md`, `.claude/commands/<name>.md`, `.claude/agents/<name>.md` **from scratch**, citing real paths, real aliases, real packages, real domain words. No template substitution. No vocabulary the analyzer didn't surface.

3. **`realism-verifier`** (read-only). Checks every staged file: paths exist (`test -e`), import aliases resolve through `tsconfig.json`, packages exist in the project's manifest, slash-command targets are real folders, no `{{VAR}}` placeholders, no contamination tokens leaked in. Returns `pass` / `fail` per file with `corrections` JSON. The orchestrator gates promotion on a clean pass.

If verification fails, the orchestrator hands the corrections JSON back to `rules-author` for one or two retries. After the last failure, the install aborts; the project's existing files are untouched (everything was staged).

The orchestrator phases:

```
0. Mode + marker check
1. project-analyzer        → /tmp/ai-init/analysis.json
2. Plan review with user
3. Copy generic shared assets to .claude/.staging/
4. rules-author            → fills out .claude/.staging/
5. realism-verifier        → /tmp/ai-init/verification.json   (gate)
6. validate.py             → mechanical structural checks      (gate)
7. Atomic promote staging to project
8. (optional) seed_manifest.py for retrofit MANIFEST seeding
```

## Install

### Via Claude Code plugin marketplace (recommended)

```bash
# In Claude Code:
/plugin marketplace add ivanmilicevicmeda/ai-project-init
/plugin install ai-project-init@ai-project-init
```

Then in any project root: ask Claude "init this project for AI" / "namesti claude rules" / "setup AGENTS.md".

### Via curl one-liner

```bash
curl -sSL https://raw.githubusercontent.com/ivanmilicevicmeda/ai-project-init/main/install.sh | bash
```

### Manual

```bash
git clone https://github.com/ivanmilicevicmeda/ai-project-init.git
mkdir -p ~/.claude/skills
cp -r ai-project-init/skills/ai-project-init ~/.claude/skills/
```

## Usage

In any project, any of the following triggers the skill:

- "init this project for AI"
- "namesti claude rules ovde"
- "setup AGENTS.md and MANIFEST"
- "init claude config for this backend / mobile / library / pipeline"
- "scaffold rules for this repo"

The skill spawns the analyzer, shows you a digest of what it found and what it would author, you approve or refine, then it runs through authoring + verification + promotion.

## Project types

The skill is project-type-agnostic. The analyzer reads what's there and the rules-author authors rules that fit. Verified-by-design coverage:

- TypeScript / JavaScript projects (Node, Bun, Deno) — frontend, backend, library, mobile (Expo / React Native).
- Python projects (Django, FastAPI, Flask, ML pipelines, CLI tools).
- Go, Rust, Swift, Kotlin, Java, Ruby, PHP, .NET — the analyzer reads each language's manifest format.
- Monorepos (Turborepo, Nx, pnpm/Yarn workspaces, Cargo workspaces, Go workspaces).
- Hybrid projects (UI + backend, library + CLI, etc.).

If the analyzer can't read a manifest format, it surfaces that under `open_questions` and the user can answer.

## What it does NOT do

- It doesn't replace your source code — it documents and indexes it.
- It doesn't scaffold a new app from scratch — that's a different skill (use `new-project-bootstrap` if you have it). `ai-project-init` is about adding the agent system around an existing or freshly-initialized app.
- It doesn't auto-commit. Always pauses for your review before promoting staging.
- It doesn't lock you in — every file it writes is plain Markdown / JSON / shell. Edit or remove anything.

## Surviving infrastructure

Subagents do the substantive work; a small set of scripts handles the mechanical, testable parts:

- `scripts/substitute.py` — generic placeholder substitution + `<!-- if FLAG -->` conditional fences. Used **only** for the small set of generic shared assets (`CLAUDE.md`, `settings.json` skeleton, `mcp.json`).
- `scripts/seed_manifest.py` — optional Phase 8 TS/TSX export scanner for retrofit MANIFEST seeding.
- `scripts/validate.py` — mechanical Phase 6 gate (file existence, JSON validity, no leftover placeholders, hooks executable).
- `scripts/upgrade.py` — three-way diff per generic shared asset on re-run; rules-author-authored files are recommended for re-author rather than diffed.

## Development

```bash
git clone https://github.com/ivanmilicevicmeda/ai-project-init.git
cd ai-project-init
python3 -m venv .venv && .venv/bin/pip install pytest
.venv/bin/python -m pytest tests/
```

GitHub Actions CI runs pytest on Python 3.10 / 3.11 / 3.12 and shellcheck on shipped shell scripts.

## Honest assessment of v0.2

What's solid:
- Three subagent definitions written with strict guardrails (no invention, real-paths-only, contamination blocklist in the verifier).
- Atomic install via staging means failures never corrupt your project.
- Mechanical scripts (substitute, seed_manifest, validate, upgrade) are unit-tested.

What's not yet validated end-to-end:
- A live Claude run from analyzer → rules-author → verifier → promote on a real test project. The phases are documented but the orchestrator's job of running them is unproven.
- The verifier's contamination blocklist starts with the v0.1 leaked tokens; expanding it as new contamination patterns are observed is a maintenance task.

If something breaks on your project, [open an issue](https://github.com/ivanmilicevicmeda/ai-project-init/issues) with the `analysis.json` and `verification.json` outputs from the run. That's enough context to debug.

## Versioning

[CHANGELOG.md](./CHANGELOG.md). Following [Semantic Versioning](https://semver.org).

## License

[MIT](./LICENSE) — Ivan Milicevic, 2026.

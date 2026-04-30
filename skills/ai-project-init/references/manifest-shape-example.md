# MANIFEST shape — illustrative example

> **This file is not a template.** It shows three small, deliberately different examples of what a populated `MANIFEST.md` could look like for three different kinds of project. The skill ships no opinion about what your project's manifest should look like. The `rules-author` subagent picks layers, entry fields, and section headings based on what `project-analyzer` actually found in your codebase — your manifest will not look like the examples below unless your project happens to be structured the same way.
>
> Focus on the **shape** (one section per layer, YAML-like entries with named fields). Your project's manifest will use vocabulary the analyzer surfaced from your own code.

## Example A — backend HTTP API (Node + Express + Prisma)

```markdown
# Backend Manifest

This file lists the project's reusable surface so the slash commands can
run reuse-discovery before scaffolding new code.

## Layers

- `routes` — HTTP handlers under `src/routes/`
- `services` — business-logic modules under `src/services/`
- `repositories` — Prisma-backed data access under `src/repositories/`
- `migrations` — Prisma migrations under `prisma/migrations/`

## Entry fields

Every entry under any layer carries:

- `name` — exported symbol or migration ID
- `path` — repo-relative file path
- `purpose` — one-sentence description
- `exports` — list of named exports (when applicable)
- `depends_on` — other manifest entries this entry calls or imports

## Routes

- name: healthRouter
  path: src/routes/health.ts
  purpose: "Liveness + readiness probe endpoints used by the orchestrator."
  exports: [healthRouter]
  depends_on: []

- name: usersRouter
  path: src/routes/users.ts
  purpose: "CRUD endpoints for the User model."
  exports: [usersRouter]
  depends_on: [usersService]

## Services

- name: usersService
  path: src/services/users.ts
  purpose: "User lifecycle: creation, update, deactivation, audit log emission."
  exports: [createUser, updateUser, deactivateUser]
  depends_on: [usersRepository]

## Repositories

- name: usersRepository
  path: src/repositories/users.ts
  purpose: "Prisma access for the User table; encapsulates pagination and soft-delete filtering."
  exports: [findById, findManyPaginated, insert, update, softDelete]
  depends_on: []

## Migrations

- name: 20260101_init
  path: prisma/migrations/20260101_init/migration.sql
  purpose: "Initial schema: users + sessions tables."
```

## Example B — Rust CLI / library

```markdown
# Crate Manifest

## Layers

- `public-api` — exports under `src/lib.rs` plus modules that re-export them
- `internal` — `pub(crate)` helpers
- `cli` — clap-driven entrypoints under `src/bin/cli/`

## Entry fields

`name`, `module_path`, `purpose`, `exports`, `stability` (one of: `stable`, `unstable`, `internal`).

## public-api

- name: parse_config
  module_path: crate::config
  purpose: "Parse a TOML configuration file and return a typed Config."
  exports: [parse_config, Config]
  stability: stable

## internal

- name: schema_validation
  module_path: crate::config::schema
  purpose: "Validate parsed config against the schema; not exposed to consumers."
  exports: [validate_schema]
  stability: internal

## cli

- name: cmd_run
  module_path: cli::commands::run
  purpose: "`<bin> run` subcommand — executes the configured pipeline."
  exports: [cmd_run]
  stability: stable
```

## Example C — Python data pipeline

```markdown
# Pipeline Manifest

## Layers

- `extractors` — `src/extractors/*.py` — pull from external systems
- `transformers` — `src/transformers/*.py` — pure functions
- `sinks` — `src/sinks/*.py` — write outputs
- `dags` — `src/pipelines/*.py` — orchestration entrypoints

## Entry fields

`name`, `path`, `purpose`, `inputs`, `outputs`.

## extractors

- name: postgres_extractor
  path: src/extractors/postgres_extractor.py
  purpose: "Pull rows from a Postgres table given a query and connection string."
  inputs: ["query: str", "conn: Connection"]
  outputs: ["pandas.DataFrame"]
```

## What to take away

1. **Layers are named after how the project organizes itself.** A backend has routes/services/repositories. A library has public-api/internal. A pipeline has extractors/transformers/sinks. Pick whatever cuts cleanly through the project at hand.
2. **Entry fields vary by what's useful for matching.** A backend cares about which service a route depends on; a library cares about stability tier; a pipeline cares about input/output shape. The rules-author chooses fields the analyzer's evidence supports.
3. **The shape stays consistent.** `## <layer name>` followed by a list of YAML-like entries — readable to humans and parseable enough that slash commands can match against it.

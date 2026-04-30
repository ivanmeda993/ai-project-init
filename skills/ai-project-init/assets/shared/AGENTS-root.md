# {{PROJECT_NAME}} — Agent Instructions

> This file is a **starting skeleton**. The `ai-project-init` skill spawns a
> project-analyzer subagent that rewrites this file based on what your project
> actually IS (framework, conventions, paths, naming). Do not treat the
> sections below as opinionated requirements — they are placeholders the
> analyzer fills in.

## Project Overview

_(To be authored by the project-analyzer subagent based on `package.json`,
README, and source folder structure.)_

**Tech stack**: _(detected and listed here by the analyzer.)_

## Workspace

```
_(directory tree authored from real folder structure, not a template)_
```

## Commands

```bash
_(filled from package.json scripts.)_
```

## Project conventions

_(Authored by the rules-author subagent based on observed source patterns —
import aliases, file naming, layer organization, error handling, validation,
testing approach. Each item links to a `.claude/rules/<topic>.md` file
authored from scratch for this project.)_

## Project commands available

_(Slash commands installed by the skill, listed with one-line summaries. The
commands themselves live in `.claude/commands/` and were authored for this
specific project's stack and conventions — they are not generic templates.)_

## Local instructions

<!-- Sub-package / sub-app AGENTS.md files, when present. -->

## Notes

- These instructions are versioned at `<root>/.claude/.installed`. Re-running
  `ai-project-init` triggers an upgrade flow that diffs your current rules
  against any new ones the analyzer would propose, and lets you approve/skip
  each.
- Project memory: capture decisions, milestones, problems, and conventions in
  whichever tool your team uses (in-repo Markdown, Linear, Notion, Mempalace).

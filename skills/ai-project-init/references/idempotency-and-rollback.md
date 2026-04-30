# Idempotency and Rollback

The skill writes a project-specific number of files into a project (typically a few dozen, depending on what the analyzer + rules-author decide). Two failure modes matter:

1. **Re-run** — user invokes the skill on a project that already has a partial or full install. Naive re-run overwrites files the user has since edited.
2. **Mid-flight failure** — the rules-author errors out part-way through writing the staging tree, or the realism-verifier returns `fail`. The user must end up no-worse-off than before the run.

Both are addressed by:

- An **install marker** that records "this project already has the system installed, version X, on date Y, and these are the files we touched".
- A **staging directory** (`.claude/.staging/`) that buffers writes until the run finishes. The final step is a `mv` from staging into the target — atomic from the user's perspective.

## Install marker

Path: `<root>/.claude/.installed`

Format (JSON):

```json
{
  "skill": "ai-project-init",
  "version": "0.2.0",
  "installed_at": "2026-04-30T14:32:00Z",
  "mode": "new" | "retrofit",
  "params": {
    "PROJECT_NAME": "<analyzer.project.name>",
    "PACKAGE_MANAGER": "<analyzer.project.package_manager>",
    "CLAUDE_MODEL": "claude-sonnet-4-6"
  },
  "analysis_summary": {
    "stack": "<one-line summary copied from analysis.summary>",
    "rule_count": 7,
    "command_count": 3,
    "agent_count": 2,
    "manifest_layers": ["<layer-1>", "<layer-2>"]
  },
  "files_written": [
    "AGENTS.md",
    "CLAUDE.md",
    ".mcp.json",
    "MANIFEST.md",
    ".claude/settings.json",
    ".claude/agents/project-analyzer.md",
    ".claude/agents/rules-author.md",
    ".claude/agents/realism-verifier.md",
    ".claude/rules/<topic-1>.md",
    ".claude/commands/<name-1>.md",
    "..."
  ],
  "template_hashes": {
    "CLAUDE.md": "<sha256-prefix>",
    ".claude/settings.json": "<sha256-prefix>",
    "..."
  }
}
```

`template_hashes` is recorded only for the **generic shared assets** (CLAUDE.md, settings.json, mcp.json, statusline.sh, the three subagent definitions). Project-specific files authored by the rules-author do not have templates to hash; they are tracked in `files_written` only and re-authored on upgrade.

## When the marker exists at Phase 0

If `<root>/.claude/.installed` exists when the skill runs, **stop** and present options via `AskUserQuestion`:

- **upgrade** — re-run analyzer, refresh authored files, three-way diff the generic shared assets against new templates. Default selection.
- **reinstall** — overwrite everything (user wants a clean state). Backup the current `.claude/` to `.claude.bak-<timestamp>/`, then re-run analyzer + rules-author + verifier from scratch.
- **verify-only** — re-run only the realism-verifier against the existing files; useful when the user wants confirmation nothing rotted relative to the project's current state.
- **abort** — stop without writing.

When `version` in the marker matches the installed skill version exactly, **upgrade** is a no-op for shared assets but the analyzer may still want to refresh authored rules if the project itself changed. Offer **refresh-authored / verify-only / abort** as a sub-question.

## Staging directory

Path: `<root>/.claude/.staging/`

When Phase 3 starts, the orchestrator copies the generic shared assets into `.claude/.staging/<original-relative-path>`. When Phase 4 runs, the rules-author writes its files into the same staging tree. Examples:

```
<root>/.claude/.staging/AGENTS.md
<root>/.claude/.staging/CLAUDE.md
<root>/.claude/.staging/.mcp.json
<root>/.claude/.staging/MANIFEST.md
<root>/.claude/.staging/.claude/settings.json
<root>/.claude/.staging/.claude/agents/project-analyzer.md
<root>/.claude/.staging/.claude/agents/rules-author.md
<root>/.claude/.staging/.claude/agents/realism-verifier.md
<root>/.claude/.staging/.claude/rules/<topic>.md
<root>/.claude/.staging/.claude/commands/<name>.md
...
```

Phase 5 (realism-verifier) and Phase 6 (`validate.py`) run against the staging directory. Only after both pass does the orchestrator run the **promotion step**:

1. Read every file in `.staging/`.
2. For each, check if the final target exists; if so, move it to `.claude/.staging-old/<path>` (rollback dump).
3. Move the staged file to its final target.
4. After all promotions complete, write the install marker.
5. On success, leave `.staging-old/` for one run cycle so the user can compare; clean it up on the next successful run.

If Phase 5 or Phase 6 fails:

- The `.staging/` content is left in place for the orchestrator to inspect.
- The original files in the project are untouched.
- The orchestrator reports the failing checks. Default action is to send the verifier's `corrections` JSON back to the rules-author for one retry. After the second failure, surface to the user: **fix-and-retry / abort-and-clean-staging / accept-anyway-and-promote**. Promotion-with-failures is gated behind an explicit user override.

## File-list driven uninstall

Because the install marker stores `files_written`, an `uninstall` command can iterate the list and remove each file (asking before clobbering anything that has been edited since install). Future enhancement.

## Implementation notes for the orchestrator

- **Always read the marker first.** Even when the user says "fresh install", load the marker so you know which files would be overwritten and can warn.
- **Never delete `.claude/.staging-old/` without confirmation.** It's the rollback safety net.
- **The staging step adds exactly one phase to the run** (promotion). Don't skip it for "small" runs — even one-file edits benefit from atomicity.
- **The marker is also a debug log.** If a user reports "the skill broke X", reading `.claude/.installed` shows you the version, mode, params, files touched, and analysis summary.

## Backwards compat (pre-marker installs)

Older installs (pre-marker) can be detected by:

- Presence of `<root>/AGENTS.md` referencing `.claude/rules/` or `.claude/commands/`.
- Presence of `<root>/.claude/agents/`, `<root>/.claude/rules/`, or `<root>/.claude/commands/` populated with files.

When markers are absent but the directory tree exists, treat as **detected legacy install** — offer to write a marker after running the analyzer to recover params + files-written. Do not assume any specific layer schema or vocabulary; the analyzer reports what's actually there.

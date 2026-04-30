# Research Best Practices

When the project-analyzer's `open_questions` (or `external_research`-flagged items the user agreed to research) include something the local files alone can't resolve, fill the gap with a 4-tier fallback chain that survives MCP outages and missing API keys.

## The chain

```
Tavily MCP  →  Context7 MCP  →  WebFetch (curated allow-list)  →  WebSearch  →  skip + warn
    1               2                         3                          4              5
```

| Tier | Tool | When it's used | When it's skipped |
|---|---|---|---|
| 1 | Tavily MCP `tavily_search` | Default. Best signal-to-noise for general "best practices" or "current convention" queries. | Tavily MCP not connected, or no `TAVILY_API_KEY`, or returns empty. |
| 2 | Context7 MCP `resolve-library-id` + `query-docs` | Library- or framework-specific authoritative docs (e.g. "what is the current Prisma migration command", "what does Next 16 deprecate"). | Context7 MCP not connected, or library not in the index. |
| 3 | `WebFetch` against the allow-list in [`research-fallback-urls.md`](research-fallback-urls.md) | Both MCPs unavailable. Built-in tool, no API key needed. | All allow-list URLs return 4xx or empty. |
| 4 | `WebSearch` (built-in) with a focused query | Tier 3 produced nothing. Last resort. | Returns no relevant hit. |
| 5 | Skip + record the gap in the install marker | Everything above failed. Install proceeds with whatever the analyzer already has. | — |

**The skill never blocks waiting for research.** If the chain falls through, the install proceeds and the unresolved item is left in `analysis.open_questions` for the user to fill in later.

## When research is needed

Only when the analyzer surfaced an item under `open_questions` that the user accepted as worth researching, **and** the analyzer didn't already record an `existing_ai_configs` entry that answers it.

Common reasons to invoke the chain:

- The project uses an unfamiliar version of a known framework and the analyzer wasn't certain which conventions apply (e.g. an older or pre-release version).
- The project uses a tool the analyzer can identify by package name but didn't have enough config to extract conventions from.
- The user has explicitly asked the orchestrator to "double-check the X convention before authoring rules".

Skip research entirely when `open_questions` is empty or every question can be resolved by re-reading existing project files.

## How to use Tavily (Tier 1)

Frame the query around the **specific gap**, not a generic ask. Examples:

- "What is the conventional folder layout for a Fastify + TypeORM project as of 2025?"
- "Current best practice for `mlflow` experiment tracking when training jobs are orchestrated via Prefect."
- "Where does the SwiftUI community keep custom view modifiers in a multi-target Xcode project (2024+)?"

Pull 3–5 high-signal results. Distill into 2–5 bullets and append them to the analysis JSON under `external_research`. Do not paste the raw search transcript.

## How to use Context7 (Tier 2)

When the unresolved item is library- or framework-specific:

1. Call `resolve-library-id` with the package name from `analysis.stack.frameworks[].name` or `analysis.stack.additional_libraries[]`.
2. Call `query-docs` with the resolved ID and a focused question.

Treat the answer as authoritative. Distill into 2–5 bullets and feed into the analysis JSON.

## How to use WebFetch (Tier 3)

The allow-list in `research-fallback-urls.md` is a curated set of stable doc URLs (framework homepages, language references, popular libraries). Pick one or two URLs per gap, fetch, and read the relevant section.

## How to use WebSearch (Tier 4)

When all of the above failed, frame a focused query and read the top 3–5 results. Manually filter for current sources (last 12–18 months) — older posts often disagree with current conventions.

## What NOT to research

- **The skill itself.** Don't search the web for how `ai-project-init` should work — the design lives in this repo.
- **Project-specific code patterns.** If the answer is in the user's source, the analyzer should re-read the source. Research fills gaps the local files can't fill.
- **Anything already in `analysis`.** If the analyzer surfaced a convention with evidence, trust it.

## How to brief a research subagent (when one is spawned)

Bad: "Find best practices."

Good:

> Research current (2025–2026) best practices for the specific gap I'll quote below. Return a 200-word distillation, no raw search transcripts.
>
> Gap: <verbatim from analysis.open_questions[i]>
> Project context: <one-line summary copied from analysis.summary>
> Stack: <comma-separated list copied from analysis.stack>
>
> Specifically I want to know:
> 1. <focused sub-question>
> 2. <focused sub-question>
> 3. <focused sub-question>

The subagent's deliverable should fit into one short message you can read at a glance. Append the bullets to `analysis.external_research`. Phase 4 (`rules-author`) consumes that field as additional context when authoring rules.

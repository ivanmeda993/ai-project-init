# Research Fallback URLs

Curated allow-list of stable documentation URLs the skill uses with `WebFetch` in **tier 3** of the research fallback chain (when Tavily and Context7 are unavailable). These are authoritative pages where the content rarely moves.

The chain is documented in [`research-best-practices.md`](research-best-practices.md):

```
Tavily MCP  →  Context7 MCP  →  WebFetch (this list)  →  WebSearch  →  skip + warn
```

## How the orchestrator uses this list

When tiers 1 and 2 fail or are unavailable:

1. Identify the topic from `analysis.open_questions[i]` (folder layout, build configuration, framework convention, library theming, etc.).
2. Pick one or two URLs from the matching set.
3. Run `WebFetch` with the prompt:
   `"Extract the recommended convention for <topic>. 5–10 actionable bullets, no marketing copy."`
4. Distill the response and append to `analysis.external_research`.

If a fetch fails (404, blocked, redirect to login), move on to the next URL in the set. If the whole set fails, fall through to tier 4 (`WebSearch`).

## Allow-list

The list is grouped by ecosystem. Add entries when supporting a new framework or library; drop entries that have been deprecated for ~12 months.

### Web frameworks

| Stack | URLs |
|---|---|
| Next.js | `https://nextjs.org/docs/app/getting-started/project-structure`, `https://nextjs.org/docs/app/building-your-application/routing` |
| Vite | `https://vitejs.dev/guide/`, `https://vitejs.dev/guide/build.html` |
| Astro | `https://docs.astro.build/en/basics/project-structure/` |
| Remix | `https://remix.run/docs/en/main/file-conventions/routes` |
| SvelteKit | `https://kit.svelte.dev/docs/project-structure` |
| Nuxt | `https://nuxt.com/docs/getting-started/introduction` |
| Solid Start | `https://start.solidjs.com/getting-started/what-is-solidstart` |

### Backend / API

| Stack | URLs |
|---|---|
| Express | `https://expressjs.com/en/starter/installing.html` |
| Fastify | `https://fastify.dev/docs/latest/Guides/Getting-Started/` |
| NestJS | `https://docs.nestjs.com/first-steps` |
| Hono | `https://hono.dev/docs/getting-started/basic` |
| FastAPI | `https://fastapi.tiangolo.com/tutorial/` |
| Django | `https://docs.djangoproject.com/en/stable/intro/tutorial01/` |
| Spring Boot | `https://docs.spring.io/spring-boot/index.html` |

### Languages

| Language | URLs |
|---|---|
| TypeScript | `https://www.typescriptlang.org/docs/handbook/2/basic-types.html`, `https://www.typescriptlang.org/tsconfig` |
| Python | `https://docs.python.org/3/`, `https://packaging.python.org/en/latest/tutorials/packaging-projects/` |
| Go | `https://go.dev/doc/`, `https://go.dev/doc/modules/managing-source` |
| Rust | `https://doc.rust-lang.org/book/`, `https://doc.rust-lang.org/cargo/reference/manifest.html` |
| Swift | `https://docs.swift.org/swift-book/documentation/the-swift-programming-language/` |
| Kotlin | `https://kotlinlang.org/docs/home.html` |

### ORMs and data

| Tool | URLs |
|---|---|
| Prisma | `https://www.prisma.io/docs/getting-started`, `https://www.prisma.io/docs/orm/prisma-migrate` |
| Drizzle | `https://orm.drizzle.team/docs/get-started` |
| TypeORM | `https://typeorm.io/` |
| SQLAlchemy | `https://docs.sqlalchemy.org/en/20/tutorial/` |
| GORM | `https://gorm.io/docs/` |

### Styling and component libraries

| Tool | URLs |
|---|---|
| Tailwind | `https://tailwindcss.com/docs/installation/using-vite`, `https://tailwindcss.com/docs/theme` |
| shadcn/ui | `https://ui.shadcn.com/docs/installation` |
| Radix Primitives | `https://www.radix-ui.com/primitives/docs/overview/introduction` |
| Mantine | `https://mantine.dev/getting-started/` |
| Chakra | `https://chakra-ui.com/getting-started` |
| MUI | `https://mui.com/material-ui/getting-started/` |

### Mobile

| Stack | URLs |
|---|---|
| Expo / React Native | `https://docs.expo.dev/get-started/installation/`, `https://docs.expo.dev/router/introduction/` |
| Flutter | `https://docs.flutter.dev/get-started/install` |

### Monorepo tooling

| Tool | URLs |
|---|---|
| Turborepo | `https://turbo.build/repo/docs/getting-started` |
| Nx | `https://nx.dev/getting-started/intro` |
| pnpm workspaces | `https://pnpm.io/workspaces` |
| Yarn workspaces | `https://yarnpkg.com/features/workspaces` |

### General references

| Topic | URLs |
|---|---|
| GitHub source code | `https://github.com`, `https://raw.githubusercontent.com` |
| MDN web reference | `https://developer.mozilla.org/en-US/docs/Web` |

## Note on settings.json permissions

The shared `settings.json` ships only `WebFetch(domain:github.com)` and `WebFetch(domain:raw.githubusercontent.com)` by default — keeping the baseline small. When the rules-author authors a project's `.claude/settings.json` permissions extension, it can add the domain entries above that match the project's actual stack. Including all of them by default would be noise on a non-web project.

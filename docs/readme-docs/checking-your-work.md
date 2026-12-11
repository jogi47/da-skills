# Checking your work, and the verification suite

A unit test calls the code directly. It cannot say how a route answers a real client with a real session,
which role gets through, or what a person sees. Each project therefore has a verification suite: its own
skills and tools that start the product with clean seeded data and drive it from the outside.

## The suite's layers

```mermaid
flowchart TB
    FM["Feature map<br/>docs/feature-map/<br/>one entry per area: routes, screens,<br/>seed data, logins, click path"]
    Seed["Seed tool and its skill<br/>seed-test-data"]
    Run["Run skill<br/>local-run: where a check runs"]
    BE["Backend end-to-end skill<br/>ERIK: verify-api-change<br/>others: verify-backend-e2e"]
    PE["Product end-to-end skill<br/>ERIK: verify-on-screen<br/>others: verify-product-e2e"]
    Tools["CLI tools<br/>ERIK: pnpm ex, others: cmx, iwx"]
    FM --> Seed
    FM --> PE
    Seed --> Run
    Run --> BE
    Run --> PE
    BE --> Tools
    Seed --> Tools
```

| Layer | Answers | Lives in |
|---|---|---|
| Feature map | which files, routes, roles and seed data sit behind a screen, and how to check it | `docs/feature-map/`, with its own `feature-map` skill |
| Seed tool | which person, school or club and which state a check needs | the tool's repo; skill `seed-test-data` |
| Run skill | whether a check runs in a throwaway world, an agent-test session or a dev server | `.claude/skills/local-run/` |
| Backend end-to-end | a route proved as a client would call it, with assertions | project skill, driving the CLI tool |
| Product end-to-end | a screen proved the way a person uses it, in the browser pane | project skill |

The manifest `.claude/cli-tools.json` lists the tools, their commands and what each needs (`none`, `db`,
`api`, `docker`).

## Which check, when

```mermaid
flowchart LR
    C["You changed"] --> A{"what?"}
    A -->|a route, service, job, email| BE["backend end-to-end skill"]
    A -->|what a person sees| PE["product end-to-end skill"]
    A -->|the seed| S["seed-test-data,<br/>then rerun affected scenarios"]
    A -->|several things| Both["both, through local-run"]
    BE --> K["keep a good unscripted check<br/>as a scenario"]
    PE --> K
```

Read `local-run` before starting any server, world or session: it is the one place each project decides
where a check runs. agent-test's `test-session` runs isolated sessions when the run skill sends you there,
and `test-and-report` writes a test report from one.

## Keeping the suite true

The suite goes stale as the product grows. Three skills keep it current, and `project-upkeep` tells them
where to look:

```mermaid
flowchart LR
    U["/project-upkeep<br/>logs TL rows"] --> W["/backlog-worker"]
    W -->|seed, scenarios, CLI| MC["maintain-cli-tools"]
    W -->|map, run and verify skills| MV["maintain-verification-skill-advanced"]
    W -->|one map entry| FMA["the project's feature-map<br/>audit pass"]
```

| Skill | Use it for |
|---|---|
| `/create-verification-skill-advanced` | setting up a new project's suite, or completing a missing layer |
| `/maintain-cli-tools` | a full pass over the seed and verification tools: measure gaps, add modules and scenarios, prove them |
| `/maintain-verification-skill-advanced` | a full pass over the map and the suite skills, in dependency order; it calls `maintain-cli-tools` for the tools |
| `/backlog-worker` | one gap at a time, routed to the two above |

Run `maintain-cli-tools` before `maintain-verification-skill-advanced` when both are due: a new seed module
or scenario can change a map entry.

## Reading what happened

When a check fails and the screen or the response does not explain why, read the recording agent-test made:

| Recording | Skill |
|---|---|
| backend requests, logs, spans, queries | `/read-backend-trace` |
| browser clicks, network calls, console, screenshots | `/read-browser-trace` |
| Flutter app taps, requests, frames | `/read-mobile-trace` |

Each has a profile per project and joins a click to its request and its backend log line.

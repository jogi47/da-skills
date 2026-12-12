# A project's life, and which skill runs when

## Once, when a project starts

```mermaid
flowchart LR
    A["create-verification-skill-advanced<br/>feature map, seed and verify skills,<br/>run skill"] --> B["trap-hunt init<br/>docs/traps/"]
    B --> C["maintain-issue-docs Build<br/>docs/issues-info-docs/"]
    C --> D["upkeep section in<br/>.claude/cli-tools.json"]
    D --> E["agent-trust-audit<br/>baseline score"]
```

| Step | Skill | Leaves behind |
|---|---|---|
| 1 | `/create-verification-skill-advanced` | the feature map, the seed tool's skill, the backend end-to-end skill, the run skill (`local-run`) and the product end-to-end skill |
| 2 | `/trap-hunt` with `init` | `docs/traps/config.json`, a first register and a baseline |
| 3 | `/maintain-issue-docs` (Build) | `docs/issues-info-docs/` with one backlog per issue type |
| 4 | `/project-upkeep` | stops and shows the `upkeep` section to add to `.claude/cli-tools.json`, then runs |
| 5 | `/agent-trust-audit`, `/fast-feedback-loop` | a score per layer and the test-loop fixes |

All three current projects have steps 1 to 4 done.

## Every change

```mermaid
flowchart LR
    T["ticket or request"] --> P["plan-work<br/>if several files"]
    P --> F["tdd<br/>failing test first"]
    F --> C["code-comments<br/>at commit"]
    C --> V["project verify skills<br/>proof on the running product"]
    V --> L["land on the branch<br/>the project uses"]
    L --> Q["ado-work-items handoff<br/>ticket to QA"]
```

Detail: [building-a-change.md](building-a-change.md) and [checking-your-work.md](checking-your-work.md).

## Every week

```mermaid
flowchart TB
    Mon["Monday<br/>/project-upkeep"] --> Week["During the week<br/>/backlog-worker --batch 3<br/>between feature work"]
    Week --> Fri["End of a session<br/>/session-report, /archive-session"]
    Fri --> TS["/timesheet-report &lt;date&gt;"]
```

| When | Run | Why |
|---|---|---|
| Start of the week, or on a schedule | `/project-upkeep` | logs the gaps last week's merges left in seed data, scenarios, the feature map, the suite skills and the agent-test and agent-dev profiles |
| Whenever there is an hour | `/backlog-worker` (`--batch 3` for three items) | fixes the top of the list, tooling first, so later checks can be trusted |
| End of a long session | `/session-report`, then `/archive-session` | one page of what changed, then a clean close |
| Any day | `/timesheet-report <date>` | the day's work in plain words |

## Before a release or a demo

```mermaid
flowchart LR
    BH["/bug-hunt"] --> MI["/maintain-issue-docs<br/>Sweep"] --> BW["/backlog-worker<br/>High rows first"] --> RP["/release-pack<br/>or /dev-progress-page"]
```

The bug hunt writes a run to `tmp/keep/bug-hunt/<topic>/`; the sweep turns each bug that still happens into
a row and marks the run as taken in; the worker fixes them in order. Release notes and the test checklist
come last, from the commits that actually shipped.

## Every month or so

| Run | When |
|---|---|
| `/trap-hunt` | a census and a sweep for new traps; `diff` before a large PR |
| `/test-audit` | after a big burst of new tests, or when CI is slow or flaky |
| `/doc-tidy` | when plans and audits pile up without a status |
| `/tune-permissions` | when agents keep stopping for the same prompts |
| `/tune-instructions` | when instruction files have grown long, or agents keep missing a rule, a skill or a tool |
| `/opencode-parity` | after a project's CLAUDE files, settings, hooks or MCP servers change, so OpenCode in T3 follows the same rules |
| `/project-manual`, `/agent-workflow-map` | after features or rules change, to bring the manuals up to date |
| `/tidy-tmp` | when `tmp/` or the worktree list grows |
| `/security-audit` | before a launch, and after sign-in or access changes |

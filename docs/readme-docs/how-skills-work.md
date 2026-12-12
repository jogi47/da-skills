# How the skills work

## Two kinds of skill

```mermaid
flowchart TB
    Task["A task in a session"] --> Q{"Does a skill's<br/>description match?"}
    Q -->|yes, skill can load itself| Auto["Model loads it<br/>e.g. code-comments, plan-work,<br/>writing rules via its path"]
    Q -->|manual skill| Wait["Only runs when<br/>you type /name"]
    Plan["plan-work skill map"] -->|reads SKILL.md by path| Wait
    Other["another skill or a rule file"] -->|reads SKILL.md by path| Wait
```

- **Model can load:** the agent sees the description and loads the skill when the task matches. These are
  rules that should apply everywhere without asking: `code-comments`, `plan-work`, `agent-proof-architecture`,
  `principle-prove-it-works`, `ado-work-items`, `dev-progress-page`, `security-audit`.
- **Manual** (`disable-model-invocation: true` for Claude Code, and `agents/openai.yaml` with
  `policy: allow_implicit_invocation: false` for Codex): the agent never sees the description. It runs when
  you type `/<name>` (`$<name>` in Codex), or when a skill or rule file tells the agent to read
  `~/.claude/skills/<name>/SKILL.md`. Most skills are manual, so a long pass (a bug hunt, an upkeep pass, an
  audit) never starts by accident. Codex ignores `disable-model-invocation`, so a manual skill without the
  `openai.yaml` policy still puts its description in every Codex session.

[skills-status.md](../../skills-status.md) says which is which.

## Method here, data in the project

```mermaid
flowchart LR
    subgraph DA["da-skills (this repo)"]
        S["skills/&lt;name&gt;/SKILL.md<br/>scripts, references,<br/>one profile per project"]
    end
    subgraph WS["each project workspace"]
        D1["docs/issues-info-docs/<br/>backlogs"]
        D2["docs/traps/<br/>config, register, baseline"]
        D3["docs/feature-map/"]
        D4[".claude/cli-tools.json<br/>tools, suite, upkeep"]
        D5[".claude/skills/<br/>run and verify skills"]
        D6["tmp/<br/>keep, tasks, skills, worktrees"]
    end
    S -->|reads and writes| WS
```

A skill never copies itself into a project. When a skill needs to know a project's details (repositories,
base branches, ticket project, wording rules), it has a profile in its own `references/projects/` folder, or
it reads the project's manifest, `.claude/cli-tools.json`. A skill only one project uses lives in that
project's `.claude/skills/`.

Skills from two other repositories sit beside these: `test-session`, `test-and-report` and
`agent-test-cleanup` come from agent-test, and `dev-run`, `agent-dev-intake` and `agent-dev-maintain` from
agent-dev.

## Where files go

| Folder | Holds | Kept? |
|---|---|---|
| `docs/` in the workspace | backlogs, trap register, feature map, plans, explainers, manuals | committed |
| `tmp/keep/` | bug hunt runs, session reports, tutor courses | never cleaned, never committed |
| `tmp/tasks/<topic>/` | one task's notes, reviews, gate files | cleaned when old |
| `tmp/skills/<skill>/` | a skill's own state, such as the upkeep pass's last-run record | cleaned when old |
| `tmp/worktrees/<topic>/` | worktrees for changes | removed when landed |

`tidy-tmp` keeps this layout. A backlog row never cites a `tmp/` path, because `tmp/` is cleaned without
warning; a bug hunt run is the one exception, cited by name (`bug-hunt:<topic>#BUG-003`) and kept in
`tmp/keep/`.

## Changing a skill

Edit it here only; both global folders hold symlinks to `skills/<name>`. An edit reaches every project at
once, so check its effect on each workspace first, run the skill's tests (`python3 -m unittest discover -s
tests` in the skill folder where it has them) and the writing checker on its Markdown, then commit on
`main`. `reflect` proposes skill edits from a session's lessons; `correct` turns a repeated agent mistake into
a guard in the project instead.

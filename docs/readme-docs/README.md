# da-skills user guide

Which skill to run, when, and what happens next. The skill list itself is in the repository
[README](../../README.md); this folder explains how the skills fit together across a project's life, so a
reader who has been away for a month can pick the right one again. Each page covers one topic and has a
diagram at the top.

The same skills serve ERIK, ClubMatch and Inspection Worx. Each project keeps only its own data (backlogs,
trap register, feature map, `.claude/cli-tools.json`, its run and verification skills); the skills here hold
the method.

## The whole picture

```mermaid
flowchart LR
    subgraph Build["Build a change"]
        P[plan-work] --> T[tdd] --> V[project verify skills]
    end
    subgraph Find["Find what is wrong or missing"]
        U[project-upkeep]
        B[bug-hunt]
        H[trap-hunt]
    end
    subgraph Store["Write it down"]
        I["issue backlogs<br/>maintain-issue-docs"]
        R["trap register<br/>trap-hunt"]
    end
    subgraph Fix["Work the list"]
        W[backlog-worker]
    end
    Build -->|merged| Find
    U --> I
    B --> I
    H --> R
    I --> W
    R --> W
    W -->|each fix is a small build| Build
```

Building and fixing are the same flow: a plan where the change needs one, a failing test first, the fix,
proof on the running product. Finding and writing down are separate skills that never fix anything, so the
list of open work stays honest and in one place per project.

## Start here, by what you are doing

| You are about to | Read |
|---|---|
| Understand manual and automatic skills, profiles, and where files go | [how-skills-work.md](how-skills-work.md) |
| See a project's week from start to finish and which skill runs at each point | [lifecycle.md](lifecycle.md) |
| Build a feature or fix a bug | [building-a-change.md](building-a-change.md) |
| Check a change on the running product, set up or repair the verification suite, read a trace | [checking-your-work.md](checking-your-work.md) |
| Find gaps, bugs and traps, keep the backlogs current, work through them | [open-work-loop.md](open-work-loop.md) |
| Split work across sessions, hand off, report on or close a session | [sessions-and-coordination.md](sessions-and-coordination.md) |
| Audit a repository: tests, agent trust, architecture, permissions, docs, security | [project-health-audits.md](project-health-audits.md) |
| Write anything another person reads: pages, PDFs, release packs, tickets | [writing-and-output.md](writing-and-output.md) |

## Quick answers

| Question | Answer |
|---|---|
| Something is broken and I know where | Fix it: [building-a-change.md](building-a-change.md) |
| Something is broken and I will not fix it now | Add a row: `/maintain-issue-docs` in Add mode |
| The product changed a lot this week | `/project-upkeep` |
| A screen or flow was redesigned | `/maintain-issue-docs` in Check mode: which rows it made obsolete |
| A release or demo is coming | `/bug-hunt`, then `/maintain-issue-docs`, then `/backlog-worker` |
| I have an hour for the backlog | `/backlog-worker --batch 3` |
| Agents keep making the same mistake | `/correct`, or `/trap-hunt` for the wider sweep |
| I want to know what I did on a day | `/timesheet-report <date>` |
| A session is finished | `/session-report`, then `/archive-session` |

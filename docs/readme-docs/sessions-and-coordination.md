# Sessions, coordination and hand-offs

How to split work across agents, pass it on, and close a session cleanly.

## Choosing how to split work

```mermaid
flowchart TB
    W["Work to do"] --> One{"Fits in one session?"}
    One -->|yes| Here["Do it here"]
    One -->|no| Kind{"What kind?"}
    Kind -->|"one task, several parts,<br/>same checkout"| Orc["/orchestrate<br/>Opus plans, Sonnet subagents do,<br/>Opus checks every result"]
    Kind -->|"a queue of tasks<br/>over days"| Coord["/coordinator<br/>a long-lived session that only<br/>sends work to children and checks it"]
    Kind -->|"use the product as<br/>real people, report bugs"| BH["/bug-hunt<br/>a hunt lead with one child per area"]
    Kind -->|"a ticket to a draft PR,<br/>unattended"| Dev["/dev-run<br/>agent-dev"]
```

| Skill | Host | Use it for |
|---|---|---|
| `/orchestrate` | Claude Code | one large task split into independent pieces in the same checkout |
| `/coordinator` | desktop app or T3 Code | a standing session for a workspace that hands out tasks, fix rounds and reviews, and lands the results; where agent-test manages the workspace's worktrees, it makes and removes them with the `task-worktree` skill's commands |
| `/bug-hunt` | desktop app or T3 Code | a bug hunt; see [open-work-loop.md](open-work-loop.md) |
| `/dev-run` | any | hand a ticket or bug to agent-dev for a checked draft pull request |

## Passing work on

```mermaid
flowchart LR
    S["Session running long,<br/>or switching topic"] --> H1["/handoff<br/>writes a file, starts nothing"]
    S --> H2["/handoff-new-session<br/>writes it and starts the new session"]
    H1 --> N["New session reads the file<br/>and carries on"]
    H2 --> N
```

Use `/handoff` when you want to start the next session yourself, later or on another machine. Use
`/handoff-new-session` when the next session should start now in the same project.

## Understanding what happened

| Skill | Use it when |
|---|---|
| `/ketchup` | you were away and want a short catch-up with every decision waiting on you |
| `/ketchup-video` | the same, as a short video |
| `/bro` | the last message was too dense: say it again plainly |
| `/grilling` | a plan or decision needs hard questions before you commit to it |

## Closing a session

```mermaid
flowchart LR
    Done["Work finished"] --> SR["/session-report<br/>one HTML page: what changed,<br/>before and now, screenshots"]
    SR --> AR["/archive-session<br/>refuses while anything is pending,<br/>then cleans up and archives"]
    AR --> TS["/timesheet-report &lt;date&gt;"]
```

- `/session-report` covers the whole chain of sessions (hand-offs, children, forks) and is written to
  `tmp/keep/session-report/`. A second run updates the same page.
- `/archive-session` lists unanswered questions, unfinished task lists, uncommitted or unpushed work, open
  PRs, running servers, test sessions and project worlds. It archives only when nothing is pending or you
  agree. It removes a task worktree through the workspace's finish command where there is one. It never
  deletes pages, documents, remote branches or branches with unpushed work.
- `/timesheet-report 17 Nov` writes the day's work per project, worded as your own work.
- `/reflect` at the end of a session proposes edits to the skills it used, from what went wrong or right.

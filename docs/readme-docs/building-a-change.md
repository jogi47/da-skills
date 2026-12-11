# Building a change

A feature, a bug fix or one backlog row: the same flow. `plan-work` decides which of the skills below a piece
of work needs and names each one on the step where it applies, so the agent loads it at that point instead of
trying to remember it.

```mermaid
flowchart TB
    Start["Request, ticket or backlog row"] --> Size{"Several files, a behaviour<br/>change or real risk?"}
    Size -->|no: one-file fix, doc tweak| Small["Edit, test, prove"]
    Size -->|yes| Plan["plan-work<br/>plan in docs/implementation-plans/"]
    Plan --> Design{"New module or seam?"}
    Design -->|yes| CD["codebase-design<br/>agent-proof-architecture"]
    Design -->|no| Bug{"Bug with an unknown cause?"}
    CD --> Bug
    Bug -->|yes| Diag["diagnosing-bugs<br/>principle-fix-root-causes"]
    Bug -->|no| TDD
    Diag --> TDD["tdd<br/>one failing test, then the code"]
    TDD --> Loop["fast-feedback-loop<br/>only the checks the change reaches"]
    Loop --> Com["code-comments<br/>checker before commit"]
    Com --> Prove["principle-prove-it-works<br/>project verify skills"]
    Prove --> Land["commit, land, ticket to QA<br/>ado-work-items"]
    Small --> Prove
```

## The skills, in the order they come up

| Stage | Skill | Kind | What it brings |
|---|---|---|---|
| Ticket | `ado-work-items` | loads itself | reads the ticket and comments first; at the end moves it to QA with the project's handoff |
| Plan | `plan-work` | loads itself | the plan in the project's template, a Skills section, and a skill tag on every step |
| Design | `codebase-design` | manual | deep modules: a small interface over a lot of behaviour |
| Design | `agent-proof-architecture` | loads itself | the wrong change should fail: one writer per value, forbidden imports fail, new work adds files |
| Bug | `diagnosing-bugs` | manual | reproduce, form hypotheses, test them one at a time |
| Bug | `principle-fix-root-causes` | manual | fix the first place the system went wrong |
| Test | `tdd` | manual | one test, seen failing for the expected reason, then the code |
| Test | `principle-test-behavior-not-implementation` | manual | assert what callers can observe |
| Loop | `fast-feedback-loop` | manual | affected tests while working, full suites once at the end |
| Commit | `code-comments` | loads itself | no comment unless it says why; the checker scans added lines |
| Proof | `principle-prove-it-works` | loads itself | prove on the real thing, not on a green unit run alone |
| Proof | the project's verify skills | project | see [checking-your-work.md](checking-your-work.md) |
| Words | `writing-standard` | manual | any doc, message or PR text; see [writing-and-output.md](writing-and-output.md) |

## When a change is not yours to make here

- **Found something else on the way:** do not fix it. Add a backlog row (`/maintain-issue-docs`, Add mode) or
  name the trap for trap-hunt, and carry on.
- **Hand the whole task to agent-dev:** `/dev-run` with the ticket or bug, when you want a draft pull request
  built and checked without this session.
- **Work too big for one session:** `/orchestrate` or `/coordinator`; see
  [sessions-and-coordination.md](sessions-and-coordination.md).

## Project rules still win

Each workspace's rule file says where work happens and how it lands. In ERIK, every change is made in a
worktree under `tmp/worktrees/` and landed on `jp-dev` in one step; the plan template and Review section are in
`docs/implementation-plans/README.md`. The skills follow those rules; they never replace them.

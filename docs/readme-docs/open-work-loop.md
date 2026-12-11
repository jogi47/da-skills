# Open work: find, store, fix

Every project has two lists of open work, and five skills look after them. Finders write to the lists and
never fix. One organiser keeps the issue list true. One worker fixes from both lists in a fixed order.

```mermaid
flowchart LR
    subgraph Find
        U["/project-upkeep<br/>gaps the last changes left"]
        B["/bug-hunt<br/>bugs on the running product"]
        H["/trap-hunt<br/>things that lead agents wrong"]
        O["testers, reviews,<br/>session notes"]
    end
    subgraph Store
        I["Issue backlogs<br/>docs/issues-info-docs/<br/>FN UX SEC ENV TL TD"]
        R["Trap register<br/>docs/traps/register.json"]
    end
    subgraph Fix
        W["/backlog-worker"]
    end
    U -->|rows via issue_docs.py| I
    B -->|run in tmp/keep/bug-hunt| M["/maintain-issue-docs<br/>Sweep"]
    O --> M
    M --> I
    H --> R
    I --> W
    R --> W
```

## The two lists

| List | Holds | Written by | Closed by |
|---|---|---|---|
| Issue backlogs, `docs/issues-info-docs/` | something broken or missing in the product or a tool | `project-upkeep` (rows straight in), `maintain-issue-docs` (from every other source) | deleting the row in the commit that fixes it |
| Trap register, `docs/traps/register.json` | something that would lead the next change wrong: a drifted copy, a doc that contradicts the code, a soft CI gate | `trap-hunt` | setting it to `fixed` with its new enforcer, then `ratchet` |

A trap is never copied into a backlog, and a broken behaviour is never registered as a trap. There is no
"fixed" row: a done row is a deleted row, and history lives in commits, plans and tickets.

## The skills

| Skill | Run it when | It never |
|---|---|---|
| `/project-upkeep` | weekly or on a schedule, after merges | fixes anything, or edits an existing row |
| `/bug-hunt` | before a release or demo, after a large feature | fixes or finds causes; it reports what a person sees |
| `/trap-hunt` | monthly, when agents repeat a mistake, `diff` before a PR | registers a hit it has not read and judged |
| `/maintain-issue-docs` | right after a bug hunt, before sprint planning, when a session ends with unfixed issues, and after a redesign (Check mode lists the rows it made obsolete) | runs the app or tests; it judges rows from code and git |
| `/backlog-worker` | whenever there is time to fix things | finds new work; anything new it sees is logged, not fixed |

## The order backlog-worker follows

```mermaid
flowchart TB
    S1["1. Security<br/>SEC rows, or High FN rows about access<br/>where there is no security backlog"] --> S2["2. Tooling<br/>TL rows: later fixes are proved<br/>with these tools"]
    S2 --> S3["3. High FN and UX rows"]
    S3 --> S4["4. Open traps"]
    S4 --> S5["5. The rest, by severity"]
```

Inside a tier: High, then Medium, then Low, then the lower ID. Unchecked rows wait for `maintain-issue-docs`
to confirm them; environment rows are listed for a person; Blocked and Parked rows are skipped.

`/backlog-worker queue` prints the list without fixing anything. `/backlog-worker` takes the top item,
`--batch 3` takes up to three, and `/backlog-worker TL-004` takes that one.

## One item, start to finish

```mermaid
flowchart TB
    Q["Top item"] --> C{"Still happening today?<br/>a quick check"}
    C -->|gone, code shows why| D["Delete the row<br/>in its own commit"]
    C -->|not seen, cause unclear| UC["Status Unchecked<br/>with what was tried"]
    C -->|needs someone's decision| BL["Status Blocked<br/>with whose"]
    C -->|seen| Route["Fix through its owner"]
    Route --> MC["maintain-cli-tools"]
    Route --> MV["maintain-verification-skill-advanced"]
    Route --> FM["feature map audit"]
    Route --> TH["trap-hunt fix ladder"]
    Route --> PF["plan-work, tdd,<br/>project verify skills"]
    MC --> Proof["Prove, rerun the check"]
    MV --> Proof
    FM --> Proof
    TH --> Proof
    PF --> Proof
    Proof --> Close["Delete the row or set the trap fixed<br/>in the same commit as the fix"]
```

A row that came from a bug hunt cites its run as `bug-hunt:<topic>#BUG-003`. The worker reads that bug's
steps, role and screenshots from `tmp/keep/bug-hunt/<topic>/` and repeats them before and after the fix.

## Bug hunt runs and the sweep

1. `/bug-hunt` writes `tmp/keep/bug-hunt/<topic>/` with `bugs.json`, a Markdown report, an HTML page and the
   screenshots. It stays there: never moved, committed or published.
2. `/maintain-issue-docs` Sweep rechecks each bug against the code, writes one row per bug still happening,
   and runs `issue_docs.py mark-run`, which writes `swept.json` in the run with each bug's row ID or the reason
   it has none.
3. A run without `swept.json` shows up in every later `scan`, however old, so no run is forgotten or half
   read.

## Typical sessions

| Situation | Run |
|---|---|
| Monday | `/project-upkeep`, then `/backlog-worker queue` to see what it added |
| A free hour | `/backlog-worker --batch 3` |
| Release next week | `/bug-hunt`, `/maintain-issue-docs`, then `/backlog-worker` on the High rows |
| A tester's report arrives | save it, `/maintain-issue-docs` |
| Agents keep making the same mistake | `/correct` for that mistake; `/trap-hunt` for the wider sweep |

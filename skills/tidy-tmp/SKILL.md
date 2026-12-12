---
name: tidy-tmp
description: "Keep a project's gitignored tmp/ folder in one fixed layout and clean it: remove finished git worktrees, old task files and leftovers, and point skills that write to tmp/ at the right subfolder. Use when asked to clean up tmp/, worktrees or scratch files, and whenever you are about to write a file into a project's tmp/ folder and need to know where it goes."
disable-model-invocation: true
---

# Tidy tmp/

`tmp/` at the project root is gitignored scratch space. It stays useful only if every file sits in a
folder that says what it belongs to. This skill defines that layout and cleans the folder.

## The layout

```
tmp/
├── worktrees/<topic>/<repo>/   git worktrees, nothing else
├── tasks/<topic>/              one folder per task: screenshots, logs, PR bodies, drafts, page sources
├── skills/<skill-name>/        files a skill keeps between runs (ledgers, scans, downloads)
├── run/                        pid files and session files of processes running now
└── keep/<name>/                things the user asked to keep; never cleaned automatically
```

Rules for anyone writing into `tmp/`:

- Nothing goes directly in `tmp/`. Pick one of the five folders.
- `<topic>` is the task's short name, the same one used for its branch and its worktree folder, so a
  task's worktree and its files sit under the same name. No client names.
- Inside `tasks/<topic>/` and `skills/<name>/`, organise freely (`shots/`, `logs/`, `before/`, `after/`).
- A skill or scheduled job that needs a scratch folder uses `tmp/skills/<its-own-name>/`.
- Write to `keep/` only when the user says to keep something. Standing instructions to keep: every
  session report (`keep/session-report/<id>-<topic>/`) and every bug hunt run folder
  (`keep/bug-hunt/<topic>/`).

## Cleaning

Run from the project root. The report needs `git` and `gh`, so run it outside the sandbox.

1. **Report.** `python3 <this-skill>/scripts/tmp_report.py` prints one row per entry with a verdict
   and why, and saves the plan to `tmp/run/tidy-tmp-plan.json`. Verdicts:
   - `REMOVE`: safe to delete by the rules below.
   - `MOVE`: a loose file or folder in `tmp/` root that is still fresh; the row says where it goes.
   - `KEEP`: leave it; the reason column says why (unpushed commits, open PR, recent, `keep/`).
2. **Ask once.** Show the user the REMOVE and MOVE rows with sizes, and the KEEP rows that need a
   decision (unpushed commits, no PR). One question covers the whole list. Deleting untracked files
   cannot be undone, so never skip this.
3. **Apply.** After a yes: `python3 <this-skill>/scripts/tmp_report.py --apply`. It acts only on the
   saved plan: `git worktree remove` for worktrees, then deletes or moves the rest, then runs
   `git worktree prune` in each repo it touched. Rows the user said to keep: edit them out of the plan
   file (or set their verdict to `KEEP`) before applying. When agent-test manages `tmp/worktrees/`, apply
   finds the project and says so (`--project <p>` chooses one): a topic whose worktrees are all REMOVE
   then goes through `agent-test worktree finish`, which takes its worlds and test databases down first.
   Any failed row prints its reason, keeps the plan file and makes apply exit 1.
4. **Prove it.** Run the report again and show that only KEEP rows are left.

What the rules say (the script follows them; you can judge a row by hand with the same rules):

| Where | REMOVE when |
| --- | --- |
| `worktrees/<topic>/<repo>` | no uncommitted changes, no commits missing from the remote, and the branch's PR is merged or closed (GitHub), or its tip is already in an integration branch on the remote, or every one of its commits is there as a copy (`git cherry`: a cherry-pick or a rebase) (Azure DevOps and others; a squash merge is not detected, so that row stays KEEP for you to judge) |
| `worktrees/...` on a detached HEAD | never: usually a standing worktree a scheduled job reuses |
| `worktrees/...` not a worktree, or empty | always (leftover folder); apply deletes only empty topic folders in the plan or emptied by the same run |
| `tasks/<topic>` | nothing changed in it for 7 days and no `worktrees/<topic>` exists |
| `skills/<name>/<entry>` | not changed for 14 days, unless that skill's own instructions say otherwise |
| `run/<file>.pid` | the process is gone |
| anything loose in `tmp/` root | not changed for 7 days (newer loose entries get `MOVE` into `tasks/<name>/`; a loose folder named after a skill moves to `skills/<name>/`) |
| `keep/` | never |

Anything changed in the last 24 hours is `KEEP`: another session may be using it. Removing a worktree
never deletes its branch; the branch and its commits stay in the repo.

## Keeping other skills in line

When cleaning, also check that skills, project rules and the project's own tools point inside the
layout:

```
rg -n '\btmp/[A-Za-z]' -t md -t json -t js -t ts -t py -t sh \
  <project> <global-skills-folder> ~/.claude/scheduled-tasks
rg -n --no-ignore '\btmp/[A-Za-z]' -t md -t json -t js -t ts -t py -t sh \
  -g '!node_modules' -g '!tmp/**' <project>/.claude <project>/CLAUDE.local.md
```

The first covers the project's rule files (`CLAUDE.md`, `AGENTS.md`, repo rules), its docs, scripts
and tools, global skills and scheduled jobs. The second covers what `.gitignore` hides from the first:
the project's own skills, hooks and local rule files under `.claude/`.

Ignore `/tmp/...` (the system temp folder) and shell variables named `$tmp`. For each skill that
writes to `tmp/<something>` outside the layout, change it to `tmp/skills/<skill-name>/` (state the
skill keeps) or `tmp/tasks/<topic>/` (files for one task), and move its existing files to match.
Historic plans and reports that mention old paths are records: leave them.

A script or doc tracked in the project's git repository is not part of the clean-up: report it with
file and line and offer the change, which then goes through that repository's own rules for changes
(branch or worktree, commit, landing).

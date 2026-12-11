---
name: backlog-worker
description: "Work through a project's open issues and traps in priority order, a few per run: security first, then tooling, then High product rows, then open traps, then the rest. Reads the backlogs in docs/issues-info-docs and the trap register in docs/traps/register.json, builds one ordered list, and fixes the top item through the skill that owns that kind of fix (maintain-cli-tools, the feature map audit, trap-hunt's fix ladder, or the project's plan and failing-test-first flow). Each fix is proved, committed under the project's rules, and closes its item in the same commit. Finds nothing new: project-upkeep, trap-hunt and maintain-issue-docs do the finding. Use for /backlog-worker, or when asked to work the backlog, fix the next issue or burn down the traps. Run only when the user types /backlog-worker."
disable-model-invocation: true
---

# Backlog worker

Three skills write a project's open work down: `project-upkeep` logs gaps in the supporting layers, trap-hunt
confirms traps into the register, and `maintain-issue-docs` gathers bugs from hunts, tests and reviews. This skill is
the one that works through what they wrote, in an order that keeps the project's own checks trustworthy first.

## The two stores

- **Issue backlogs**, `docs/issues-info-docs/` (or `upkeep.issues` in `.claude/cli-tools.json`): one file per type,
  rows with an ID such as `TL-004`. A fixed row is deleted in the same commit as its fix.
- **Trap register**, `docs/traps/register.json`: things that would lead an agent to a wrong change, kept by trap-hunt
  (`~/.claude/skills/trap-hunt/SKILL.md`). A fixed trap is set to `fixed` with its new `enforcer`, and the baseline is
  ratcheted.

A trap is never copied into a backlog, and a broken behaviour is never registered as a trap. If an item turns out to
be in the wrong store, say so in the report; do not move it in this pass.

## The order

`scripts/worklist.py queue <workspace>` (in this skill's folder,
`~/.claude/skills/backlog-worker/scripts/worklist.py`) prints the list:

1. Security: SEC rows; in a project with no security backlog (ERIK), High FN rows about access, tenancy, roles or
   sign-in.
2. Tooling: TL rows. Every later fix is proved with the seed data, scenarios, map and skills, so they come first.
3. High FN and UX rows.
4. Open traps.
5. The rest, by severity.

Inside a tier: High, Medium, Low, then the lower ID. Rows marked Open or Partly are picked. Blocked and Parked rows,
and traps that are `planned`, `fixed` or `accepted`, are left out. Unchecked rows are listed apart: they need
`maintain-issue-docs` to confirm them first. Environment rows are listed for a person, because they change a shared
setting, not code.

## Arguments

| Argument | Runs |
|---|---|
| (none) | the top item |
| `--batch <n>` | the top `n` items, at most 3, one after another |
| `queue` | print the list with the reasons, fix nothing |
| `<ID>` | that item, whatever its place in the list |

## Pass

1. **Locate and read.** Find the workspace (the folder holding the issues folder and `docs/traps/`). Read the
   project's rule files and `fix_route` in `docs/traps/config.json`: it says where plans go, how a fix is proved, and
   where a security finding may be written. Fetch each repository the item names.
2. **Queue.** Run `worklist.py queue <workspace>`. Show the top five with tier and route before starting.
3. **Confirm the item is real before any fix.** A quick check, minutes not an investigation, that shows the
   problem happening today at the base the project uses. Read the row or entry and the code it cites, then see it.
   A row's bug hunt run (`bug-hunt:<topic>#BUG-003`) is in `tmp/keep/bug-hunt/<topic>/` of the main checkout or
   workspace, never in a worktree; it is the full record, and the row is its summary.

   | Item | Seen when |
   |---|---|
   | a row from a bug hunt (`evidence` in the list) | its screenshots and record match the screen today: the `steps` repeated as the same `role`, in the stack the project's run skill gives for a check |
   | another FN, UX or SEC row | its "how to see it" steps, or one call or screen through the project's verify skill, show it; or a test written for it fails for the stated reason |
   | a TL row | the check that names the gap still reports it (the route still pending in the ledger, the map check still failing, the profile file still missing) |
   | a trap | the cited file and line still hold the pattern, and its detector still counts it (`trap_hunt.py census`) |
   | a TD row | the code it cites still has the shape it describes |

   - **Seen:** carry on. The check becomes the failing check of the fix, and its result goes in the report.
   - **Gone, and the code shows why:** fix nothing. Delete the row (or set the trap to `fixed`) in its own
     commit, naming the commit that fixed it, and take the next item.
   - **Not seen, cause unclear:** fix nothing. Set the status to `Unchecked: not reproduced <date>, <what was
     tried>` so `maintain-issue-docs` judges it, and take the next item.
   - **The fix is a choice someone has to make:** set `Blocked: <whose decision>` and take the next item.
4. **Claim.** For a trap, `worklist.py claim <workspace> <id>` sets it to `planned`, so trap-hunt does not pick it up
   at the same time. If the fix fails, `claim <workspace> <id> --release` puts it back.
5. **Fix through its owner** (the `route` the list gives is a hint; read the item to confirm it):

   | Route | Follow |
   |---|---|
   | `maintain-cli-tools` | `~/.claude/skills/maintain-cli-tools/SKILL.md`, limited to this one gap |
   | `feature-map` | the project's feature map skill and its audit pass for the one entry, with a live drive of each step it changes |
   | `maintain-verification-skill-advanced` | `~/.claude/skills/maintain-verification-skill-advanced/SKILL.md` for the backend, run or product skill the row names, limited to this one gap |
   | `agent-test`, `agent-dev` | that repository's own rules (agent-dev: `agent-dev-maintain`); the change is its project file or integration |
   | `trap-hunt` | the fix ladder in `~/.claude/skills/trap-hunt/SKILL.md` (architecture, type, check, test, note last), then `ratchet` and the register entry set to `fixed` with its new `enforcer` |
   | `product-fix`, `tooling` | the project's own flow: a plan where `fix_route.plans` says (`plan-work`), a failing test first (`~/.claude/skills/tdd/SKILL.md`), the fix, and proof with the project's verify skills |

   Work in the place the project's rules say: a worktree for ERIK and for every product repo, never the main
   checkout.
6. **Prove** at the layer the fix runs in, as `fix_route.verify` lists, and re-run the step 3 check: it must now
   show the fixed behaviour. For a bug hunt row, repeat its steps and compare the screen with its screenshots.
7. **Close in the same commit.** Delete the backlog row (or set the trap to `fixed`) in the commit that carries the
   fix, run `issue_docs.py lint` (`~/.claude/skills/maintain-issue-docs/scripts/issue_docs.py`) or
   `trap_hunt.py register --check`, and commit and push under the project's rules. For ERIK, land the branch on
   `jp-dev` in one step.
8. **Next or stop.** With `--batch`, take the next item. Stop at the first item that does not prove: release its
   claim, leave the row open, and add what was tried to its Fix wanted cell.

## Report

For each item worked: its ID, how it was confirmed (step 3), what changed (files, commit, branch), the proof, and the item's new state (deleted,
fixed, Blocked with whose decision, or left open with what was tried). Then the next five in the list, and counts of
Unchecked, Blocked and environment items.

## Hard rules

- Only items already written down are worked. Something new found on the way is not fixed: log it the way the
  project does (a backlog row through `issue_docs.py number`, or a trap through trap-hunt) and carry on.
- One item at a time; at most three per run.
- A product decision is never made by guessing: the item goes back as Blocked with the question.
- Security findings follow `fix_route.security`: nothing about an unfixed security row goes into a file a client or
  other vendor can read.
- Never weaken a test, an assertion, a detector or a baseline to close an item.
- Never close an item without its proof, and never in a commit apart from its fix.
- Never start a fix on an item step 3 did not see happen.

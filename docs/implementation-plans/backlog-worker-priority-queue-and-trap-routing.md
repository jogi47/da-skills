---
status: built
updated: 2026-12-11
evidence: ''
---

# A skill that works through a project's open issues and traps in priority order, and one rule for where a trap goes

Read before starting: `skills/maintain-issue-docs/SKILL.md` with `references/backlog-format.md`, `references/sources.md`
and `references/projects/`; `skills/trap-hunt/SKILL.md` with `references/register-and-config.md`;
`skills/project-upkeep/SKILL.md`; each project's `docs/traps/config.json` (`fix_route`) and
`docs/issues-info-docs/README.md`.

## 1. What exists

Checked on 11 December 2026, da-skills at `106cf38`.

- **Three skills find problems and write them down.** `project-upkeep` logs gaps in the supporting layers as backlog
  rows. `maintain-issue-docs` gathers bugs from bug hunts, tester runs, reviews and plans into the backlogs and deletes
  rows whose fix is merged. trap-hunt confirms traps (code, pipelines and docs that lead an agent to a wrong change)
  into `docs/traps/register.json`, with a detector, an enforcer level and a baseline count that may only fall.
- **Two stores of open work.** The backlogs in `docs/issues-info-docs/` (one file per type: FN, UX, SEC, ENV, TL, TD)
  and the trap register. Open traps today: ERIK 24, ClubMatch 34, InspectionWorx 28.
- **Only traps have a fixer.** trap-hunt's loop fixes a trap at the highest level it can (architecture, type, check,
  test, note) under the project's `fix_route` in `docs/traps/config.json`, which names where plans go, how a fix is
  proved and where security findings may be written. Nothing works through the backlog rows; each is picked up by
  hand.
- **The rule for traps in the backlog disagrees between profiles.** ERIK's `maintain-issue-docs` profile lists
  `docs/traps/` registers as a source to copy issues from, and `sources.md` lists "trap registers" under Audits.
  ClubMatch's profile says the feature map's Traps entries are not issues. InspectionWorx's says
  `veridate-local-traps.md` lists tooling mistakes that are not issues unless still unfixed. A trap can end up in
  both stores, written by two skills.

## 2. What the change adds

**A new manual global skill, `backlog-worker`**, run as `/backlog-worker` from a project's workspace. It reads both
stores, builds one queue, and works the top of it a few items per run. It finds nothing new and invents no work: every
item it touches is already an open backlog row or an open register entry.

The queue order:

1. Security: rows in the SEC backlog, and High rows the project's profile files as security inside FN (ERIK).
2. Tooling: TL rows, because every later check depends on the seed data, scenarios, map and skills being right.
3. High FN and UX rows.
4. Open traps, High first.
5. Everything else, by severity.

Inside a tier, High before Medium before Low, then oldest ID first. A row marked Blocked, Parked or waiting on a
decision is never picked; the report lists it with whose decision it waits for.

For each item it picks, it routes the fix to the skill that already knows how, under the project's `fix_route`:

| Item | Fixed with |
|---|---|
| a TL row about seed data, scenarios, the CLI tools or the runner | `maintain-cli-tools` |
| a TL row about the feature map or a suite skill | the map's audit pass and `maintain-verification-skill-advanced` |
| a TL row about agent-test or agent-dev | the rules of that repository |
| a register trap | trap-hunt's fix ladder and its `ratchet`, then the entry set to `fixed` with its new enforcer |
| an FN, UX, SEC or TD row | the project's plan, failing-test-first fix and proof (`plan-work`, `tdd`, its verify skills) |

Each fix is proved, committed under the project's rules, and closes its item in the same commit: the backlog row is
deleted (the backlog's own rule) or the register entry is set to `fixed`. One item that does not prove cleanly stops
the run; it stays open with a note on what was tried.

**One rule for where a trap goes.** Something that would lead an agent to a wrong change is a trap: it goes in the
trap register, and only there. Something in the product or a tool that is broken is an issue: it goes in the backlog,
and only there. `maintain-issue-docs` stops reading the trap register and the feature map's Traps sections as sources,
except a Trap that says "found broken", which is an issue and is copied in as one.

Out of scope: changing how trap-hunt finds or confirms traps, a schedule, and opening or merging pull requests (each
project's rules decide that, as now).

## 3. Risks

- **Two fixers on one trap.** trap-hunt's own loop and `backlog-worker` could pick the same open entry. Check:
  `backlog-worker` sets the entry to `planned` (the register's existing status for "a plan exists") before it starts,
  and never picks a `planned` entry; trap-hunt's skill gets one line saying so.
- **Too much in one run.** A run that fixes many items is hard to review. Check: one item by default, `--batch 3` at
  most, and the run stops at the first fix that does not prove.
- **A fix that is really a product decision.** Some open rows need someone to decide a rule. Check: before picking an
  item, the worker reads its Fix wanted cell; an item whose fix is a choice goes back as Blocked with the question,
  never fixed by guess.
- **Security rows in the open.** ERIK says security findings are told to Jigar in chat before anything is committed;
  ClubMatch and InspectionWorx keep them in the workspace only. Check: the worker follows `fix_route.security` and
  writes nothing about a security row into a product repo before the fix ships.
- **Queue parsing.** The backlogs differ in columns (ERIK has no Repo, Checked or Source) and statuses ("Blocked:
  needs Juniper's view"). Check: the queue script reads the header of each file, as `upkeep.py stage` does, and is
  tested on a copy of each project's real backlog header.
- **Removing a source from `maintain-issue-docs`.** Rows that came from the trap register earlier would lose their
  source. Check: list the current backlog rows whose Source names a trap register before the change, and say in the
  Review whether each is a trap (left in the register) or an issue (kept).

## 4. Skills

| Skill | Where | The rule to follow |
| --- | --- | --- |
| `codebase-design` (manual) | Step 2 | `queue.py` has one job, the ordered list; routing a fix lives in the skill text, not in the script. |
| `agent-proof-architecture` | Steps 2, 5 | One writer per value: register statuses change only through trap-hunt's script or the one `planned` claim; backlog rows are deleted only in the fix's own commit. |
| `tdd` (manual) | Step 3 | One failing test per queue rule (tier order, Blocked skipped, `planned` skipped) before the code. |
| `code-comments` | Step 3 | No comments except the why; run the checker before committing. |
| `writing-standard` (manual) | Steps 2, 4, 5, 8 | Skill text, profile edits and the plan pass `check_writing.py`. |
| `maintain-issue-docs` (manual) | Steps 4, 7 | Backlog format and the delete-in-the-fix rule; routing table for which file a row belongs in. |
| `trap-hunt` (manual) | Steps 5, 7 | Fix ladder, `ratchet`, register `--check` after a status change. |
| `plan-work` | Step 7 | The proof fix gets its own plan in the project's plan folder. |
| `principle-prove-it-works` | Step 7, Review | Proof is a real item fixed and closed on one project, not a queue printout alone. |

## 5. Steps

- [x] 1. Show Jigar the per-project effect of the edits to `maintain-issue-docs` (steps 4) and trap-hunt (step 5)
  and get his go before starting them.
- [x] 2. Write `skills/backlog-worker/SKILL.md` (manual) with the queue order, the routing table, the claim and close
  rules, `--batch`, the stop rules and the report. (skills: codebase-design, agent-proof-architecture,
  writing-standard)
- [x] 3. Write `skills/backlog-worker/scripts/queue.py` with tests: read every backlog in the issue folder and the
  trap register, drop Blocked, Parked and `planned` items, order by tier, severity and ID, and print the queue as JSON
  with each item's file, ID, tier and routing hint. Test against fixture copies of the three projects' real headers.
  (skills: tdd, code-comments)
- [x] 4. `maintain-issue-docs`: remove trap registers from the Audits row in `references/sources.md`, add the
  trap-or-issue rule there, and make the three profiles say the same (ERIK drops `docs/traps/` from its extra
  sources; ClubMatch and InspectionWorx keep "a Trap marked found broken is an issue"). (skills:
  maintain-issue-docs, writing-standard)
- [x] 5. trap-hunt: one line under "The loop" and one under "Related skills" saying `backlog-worker` also fixes open
  entries, claims an entry by setting it to `planned`, and that trap-hunt never picks a `planned` entry. (skills:
  trap-hunt, agent-proof-architecture, writing-standard)
- [x] 6. Point `project-upkeep`'s "Who fixes the rows" at `backlog-worker`; add `backlog-worker` to
  `plan-work/references/skill-map.md` under "Not for plans", to `skills-status.md` and the README; link it from
  `~/.claude/skills` and `~/.agents/skills`.
- [x] 7. Prove on ERIK: print the queue for all three projects and check its top ten by hand against the backlogs and
  registers; then run `/backlog-worker` on ERIK with the default batch of one. The top item is expected to be TL-001
  (no kept scenario for the second-factor routes). It is fixed in a worktree under ERIK's rules with its own plan,
  proved with `pnpm ex`, and the row deleted in the same commit, landed on `jp-dev`. (skills: plan-work, tdd,
  maintain-issue-docs, principle-prove-it-works)
- [x] 8. Run `check_writing.py` on the new and changed skill files and this plan; fill the Review. (skills:
  writing-standard)

## 6. How it will be proved

- **Unit tests** for `queue.py` on fixture backlogs and a fixture register: a SEC row comes before a TL row, a TL row
  before a High FN row, a High FN row before an open High trap; a Blocked row and a `planned` trap are left out; ERIK's
  header (no Repo, Checked or Source) and ClubMatch's (all nine columns) both parse.
- **Queue check**: the queue printed for ERIK, ClubMatch and InspectionWorx, its first ten items compared by hand with
  the files, and any item in the wrong place traced to a rule.
- **One real fix on ERIK**: the item, its plan, the failing scenario seen red, the scenario green, `pnpm ex scenarios
  --affected` passing, the row gone from `tooling-issues-backlog.md` in the same commit, and `jp-dev` equal to
  `origin/jp-dev` afterwards. A second queue run no longer lists it.
- **No stray writes**: `git status` in every repository the run touched shows only the fix's own files.

## 7. Review

- **Ran:** `worklist.py` tests, 11 (scoped to the new skill, all pass); `project-upkeep` tests (13) and
  `maintain-issue-docs` tests, both pass after the edits; comment checker 0 findings; writing checker no HARD or
  CUT on the new and changed lines (trap-hunt's four CUT flags are on lines this change did not touch).
- **Proof:** the queue on the three real workspaces. ERIK: TL-001 to TL-006, then the High trap
  FM-SHARE-LINK-NO-REACH. ClubMatch: SEC-001, SEC-003, SEC-004, SEC-006, then TL-002 onwards (FN-003 stopped
  counting as security once a project with its own security backlog was excluded from the word match).
  InspectionWorx: ten SEC rows first. 43, 25 and 0 Unchecked rows are listed apart, as are 29 and 22
  environment rows. The real fix: ERIK's top item, TL-001, first stopped on the worker's own rule (a fix that
  needs a choice: worlds could not switch the staff second factor on). Jigar chose a world setting. ERIK commit
  `dea0631`, landed on `jp-dev`, adds `pnpm ex world up --settings`, a scenario `settings` need that runs such
  a file on a scratch world of its own, and `second-factor.scenario.ts`. The scenario failed on a world without
  the setting and passed through `pnpm ex scenarios`; `pnpm ex verify --keep-going` passed (118 tests on the
  world, 2 on the scratch world); the on-screen step was driven and marked seen; TL-001 was deleted in the same
  commit. The ERIK queue now starts at TL-002.
- **Not covered:** a trap item worked end to end through `claim`, the ladder and `ratchet`; the claim was
  proved only by its tests on fixture registers.
- **Left open:** whether `backlog-worker` should run on a schedule. Whether a fixed trap should also leave a
  one-line note in the backlog's history (today git is the record). A tooling gap found on the way and not yet
  logged: a `pnpm ex scenarios` filter word that is part of the checkout's own path matches every file.
- **Kept:** the skill, `scripts/worklist.py` and its 11 tests; the shared edits listed in steps 4 to 6.

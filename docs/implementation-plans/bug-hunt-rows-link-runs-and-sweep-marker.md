---
status: built
updated: 2026-12-11
evidence: ''
---

# Bug hunt rows link to the exact bug in the kept run, every run is swept once, and the fixer reads the full record

Read before starting: `skills/bug-hunt/SKILL.md` (sections 0, 4 and 7) with `references/bug-format.md`;
`skills/maintain-issue-docs/SKILL.md` with `references/sources.md`, `references/backlog-format.md` and the three
project profiles; `skills/backlog-worker/SKILL.md` and `scripts/worklist.py`.

## 1. What exists

Checked on 11 December 2026, da-skills at `23f0785`.

- **A hunt writes one kept folder.** `/bug-hunt` writes `tmp/keep/bug-hunt/<topic>/` in the workspace: `bugs.json`
  (per bug: id, title, severity, area, role, where, preconditions, steps, expected, actual, frequency,
  screenshots, evidence), `bug-report.md`, `bug-report.html` with an anchor per bug (`id="bug-003"`), and
  `shots/`. `keep/` is never cleaned. Bug ids start again at `bug-001` in every run. The report must stay local
  and is never published (section 0).
- **The sweep finds runs by date.** `issue_docs.py scan` lists sources whose file date is on or after the
  README's `swept:` date, or `updated:` when there is no `swept:`. Editing a backlog moves that date, so a run
  older than the edit is never listed again. ClubMatch's README says `updated: 2026-12-10`: a default scan lists
  1 bug hunt file, `--all` lists 7, and both 3 December runs (32 bugs) would be skipped. ERIK's README has no
  date, so it lists every run today.
- **Nothing from the kept runs is in a backlog.** ERIK has 3 runs (37 bugs), ClubMatch 3 (49 bugs),
  InspectionWorx none. No backlog file cites any of them.
- **The archive step would commit the report.** `sources.md` says a report worth keeping is moved into
  `docs/issues-info-docs/archive/<date>-<topic>/`. That folder is tracked in ERIK and ClubMatch, so a bug hunt
  run (3.8 MB for `new-features-2026-12-09`, 2.1 MB of it screenshots) would be committed and pushed, against
  bug-hunt's "the report stays local" rule.
- **The fixer sees only the row.** `backlog-worker` reads the row's cells; nothing sends it to the screenshots,
  steps or expected result the hunt recorded.

## 2. What the change adds

- **Rows that point to the bug.** A row from a bug hunt cites the run and the bug, `tmp/keep/bug-hunt/<topic>#BUG-003`,
  in its Source column (or at the end of Finding where the backlog has no Source column, as in ERIK). The
  Finding also carries the steps, expected and actual in one or two sentences, so a fixer without the folder
  (agent-dev, another machine) can still act.
- **No archiving of bug hunt runs.** They stay in `tmp/keep/`. `archive/` keeps text reports only.
- **Each run swept once, by folder.** After a sweep takes a run in, `issue_docs.py mark-run <run> bug-001=FN-031 ...`
  writes `swept.json` in the run folder: the date and the row each bug became (or why it did not: not
  reproducible on the current code, duplicate of a row, already fixed). `scan` lists every run without
  `swept.json`, whatever its date.
- **The fixer reads the full record.** `worklist.py` adds an `evidence` field to any row that cites a bug hunt
  run: the run folder, the bug's entry from `bugs.json` and its screenshot paths, and the HTML anchor.
  `backlog-worker` reads it and looks at the screenshots before starting, repeats the steps as the failing
  check before the fix, and repeats them after to show the screen changed. A missing folder is reported and the
  row is worked from its own text.
- **bug-hunt** gains one line in its report section: `maintain-issue-docs` takes runs in, and marks each with
  `swept.json`.

Out of scope: session reports and task notes in `tmp/` keep the date cut-off; a schedule; publishing any report.

## 3. Risks

- **Existing rows that cite a run another way.** Check: search all three projects' backlogs for `bug-hunt` and
  `bug hunt` before the change and say in the Review how each cites its run (ClubMatch has rows from older hunts
  in `archive/`, which stay as they are).
- **A marked run that was only half taken in.** Check: `mark-run` refuses unless every bug id in `bugs.json` is
  named, with a row id or a reason.
- **Paths from a worktree.** A fix runs in a worktree, but `tmp/keep/` lives in the main checkout. Check:
  `worklist.py` resolves the run against the workspace it was given, and the skill says to read it there.
- **Two copies of the bug's text.** The row holds a summary, the run holds the full record. Check: the row
  format says the run is the record and the row is the summary; neither is updated from the other.

## 4. Skills

| Skill | Where | The rule to follow |
| --- | --- | --- |
| `tdd` (manual) | Steps 2, 4 | One failing test per rule (a run without `swept.json` is listed whatever its date; `mark-run` refuses a partial run; `evidence` resolved from `bugs.json`) before the code. |
| `code-comments` | Steps 2, 4 | Only the why; checker before commit. |
| `agent-proof-architecture` | Steps 2, 3 | One writer for `swept.json` (`mark-run`), one record per bug (the run), rows only summarise. |
| `maintain-issue-docs` (manual) | Steps 3, 6 | Backlog format, numbering with `number --append`, lint. |
| `writing-standard` (manual) | Steps 3, 4, 5, 7 | Skill text, profiles and this plan pass `check_writing.py`. |
| `principle-prove-it-works` | Step 6, Review | Proof is a real run swept into a real backlog and seen through `worklist.py`, not tests alone. |

## 5. Steps

- [x] 1. Show Jigar the effect per project of the edits to `maintain-issue-docs`, `backlog-worker` and bug-hunt,
  and get his go before making them.
- [x] 2. `issue_docs.py`: `scan` lists bug hunt runs without `swept.json` whatever their date; new `mark-run`
  writes `swept.json` and refuses a partial list. Tests. (skills: tdd, code-comments, agent-proof-architecture)
- [x] 3. `maintain-issue-docs`: `sources.md` and the Sweep section say how a bug hunt row cites its run, what
  its Finding carries, that runs are never archived, and that `mark-run` closes the sweep of a run; the three
  profiles say where the reference goes in their columns. (skills: maintain-issue-docs, writing-standard,
  agent-proof-architecture)
- [x] 4. `backlog-worker`: `worklist.py` adds `evidence` for rows citing a run (tests on a fixture run);
  `SKILL.md` step 3 reads it, looks at the screenshots, and reproduces before and after the fix. (skills: tdd,
  code-comments, writing-standard)
- [x] 5. bug-hunt: one line in section 7 on how runs are taken in. (skills: writing-standard)
- [x] 6. Prove on ERIK: `scan` lists the 3 runs; sweep the smallest, `today-features-2026-12-09` (8 bugs), into
  the backlogs in a worktree under ERIK's rules and land it on `jp-dev`; `mark-run` it; a second `scan` no
  longer lists it; `worklist.py queue` shows `evidence` with the run's screenshots for its rows. On ClubMatch,
  `scan` without `--all` now lists all 3 runs. (skills: maintain-issue-docs, principle-prove-it-works)
- [x] 7. Writing checker on every changed file; fill the Review. (skills: writing-standard)

## 6. How it will be proved

- **Unit tests** for `scan` (a run older than `updated:` and without `swept.json` is listed; one with it is
  not), `mark-run` (writes the mapping; refuses a missing bug id) and `worklist.py` (`evidence` holds the bug's
  steps and screenshot paths; a missing run folder gives a note, not a crash).
- **The real sweep** of one ERIK run: the rows, each citing `tmp/keep/bug-hunt/today-features-2026-12-09#BUG-NNN`,
  committed on `jp-dev`; `swept.json` written; the second scan; the queue output.
- **No report in git**: `git status` and the commit list no file from `tmp/` and nothing under `archive/`.

## 7. Review

- **Ran:** full test suites of the three skills touched: `maintain-issue-docs` 23, `backlog-worker` 13,
  `project-upkeep` 13, all pass. Comment checker 0 findings; writing checker no HARD or CUT on changed lines
  (bug-hunt's three HARD flags, one banned word at lines 82 and 86, are on lines this change did not touch).
- **Proof:** default `scan` on the real projects: ClubMatch now lists its 3 runs (1 before), ERIK 3,
  InspectionWorx 0. The real ERIK sweep of `today-features-2026-12-09` found all 8 bugs already fixed on `jp-dev`
  (`c0b8cb1`, `cc81abe`, `0b68c22`, each an ancestor of `origin/jp-dev` and covered by kept scenarios or unit
  tests), so the run gives no rows; a partial `mark-run` was refused naming the 6 missing bugs, the full one
  wrote `swept.json`. `new-features-2026-12-09` went the same way: all 14 fixed (`15384d9`, `77c1d04`,
  `c31a843`, `23e8b5e`; BUG-007 traced through the `23e8b5e` plan, which names BUG-004 to BUG-007). The next scan
  lists only `everything-2026-12-03`. `worklist.py queue` on a throwaway workspace whose run folder links to the
  real `new-features-2026-12-09` resolved a row citing `#BUG-007` to its steps, the report anchor and the
  screenshot file, which exists.
- **Not covered:** no backlog row was written or landed on `jp-dev`, because neither run had a bug still
  happening; the row format was proved only in tests and the throwaway workspace. The confirm gate in
  `backlog-worker` step 3 is text, not yet used on a real item.
- **Changed during the build:** rows cite the run by name (`bug-hunt:<topic>#BUG-003`), not by `tmp/` path,
  because `lint` refuses `tmp/` paths in rows; bug ids are upper case as `bugs.json` writes them. At Jigar's
  request, `backlog-worker` step 3 became a confirm gate: before any fix the item is seen happening (bug hunt
  steps repeated as the same role, the row's own steps or a failing test, the tooling check still reporting the
  gap, the trap's detector still counting it); not seen means no fix.
- **Left open:** sweeping the other four kept runs (ERIK `everything-2026-12-03`, ClubMatch 3), a normal sweep
  now. Session reports and task notes keep the date cut-off.
- **Kept:** `mark-run` and its tests; the `evidence` field and its tests; the confirm gate; `swept.json` in the
  two swept ERIK runs (local, under `tmp/keep/`).

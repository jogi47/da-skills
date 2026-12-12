---
status: done
updated: 2026-12-12
evidence: 'committed on main in da-skills; project configs on each workspace jp-dev'
---

# doc-tidy archives a plan once it is merged, and lists every unfinished plan by status

Read before starting: `skills/doc-tidy/SKILL.md`, `references/statuses.md`, `references/config.md`,
`scripts/doc_tidy.py` and `scripts/test_doc_tidy.py`; ERIK's `scripts/plan-status.mjs` and `scripts/plans.test.mjs`.

## 1. What exists

Checked on 12 December 2026, da-skills at `bcadfbd`.

- `ARCHIVABLE = {"done", "superseded", "dropped"}` in `doc_tidy.py`. A `merged-dev` or `on-stag` plan stays live
  until production. `statuses.md` says the same; ERIK's plans README says `merged-dev` archives, so the two
  disagree.
- Live plans today: ERIK 140 (122 `merged-dev`), ClubMatch 242 (27 `merged-dev`, 74 `on-stag`, 60 `done`),
  Inspection Worx 121 (4 `merged-dev`, 40 `on-stag`, 36 `done`).
- ERIK has its own `scripts/plan-status.mjs` that writes a list of unfinished plans into its plans README, with a
  test. ClubMatch and Inspection Worx have nothing like it.

## 2. What the change adds

- Jigar's decision (12 December 2026): a plan is finished once it is merged into the development branch, so
  `merged-dev` and `on-stag` join the archive statuses, after the same 14 quiet days, in all three projects.
- A config key, `archive_statuses`, with that set as its default, so a project can choose to wait for production.
- A `status-list` command: writes the unfinished plans by status (draft, approved, in progress, parked, built, and
  any with no valid status) between two markers in a file the config names (`status_list`), with counts of the
  finished ones; `--check` exits 1 when the file is out of date.
- ERIK's script and test call the skill's command instead of keeping a copy; ClubMatch and Inspection Worx get
  the config key and the section in their plans README.
- Out of scope: archiving any plan now. Each project gets its own triage and go-ahead.

## 3. Risks

- **Many plans become archive candidates at once** (about 270 across the three projects). Nothing moves without
  an approved triage row.
- **A typo in `archive_statuses` archives nothing, and `parked` in the list would end a plan's hold.**
  `load_config` refuses a word outside the set, the never-touched words and the unfinished ones.
- **ERIK's workspace test depends on the global skill.** The workspace is personal and the skill is always linked
  on this Mac; the test names the skill path in its message.

## 4. Skills

| Skill | Where | The rule to follow |
| --- | --- | --- |
| `tdd` (manual) | Steps 1, 2 | See each new test fail before the code |
| `code-comments` | Steps 1, 2, 4 | Comments say why only; run the checker on the added lines |
| `writing-standard` (manual) | Step 3 | Run `check_writing.py` on the skill docs and README edits |
| `principle-prove-it-works` | Step 5 | Run `status-list` and `scan` on the three real projects and read the output |

## 5. Steps

- [x] 1. `archive_statuses`: default includes `merged-dev` and `on-stag`; an override restores the old set; a bad word is refused (skills: `tdd`, `code-comments`)
- [x] 2. `status-list` with write and `--check` modes (skills: `tdd`, `code-comments`)
- [x] 3. `SKILL.md`, `statuses.md`, `config.md` (skills: `writing-standard`)
- [x] 4. ERIK: script and test call the skill; ClubMatch and Inspection Worx: config and README section (skills: `code-comments`, `writing-standard`)
- [x] 5. Prove: unit tests, each project's own tests, `status-list --check` and a scan count per project (skills: `principle-prove-it-works`)
- [x] 6. Found while proving: moving a plan to another folder restarted its quiet days, so no plan in any project could be archived; follow renames when dating content (skills: `tdd`)

## 6. How it will be proved

`python3 -m unittest test_doc_tidy` (full); in each project, `status-list` writes its README section and
`--check` passes, a scan reports the expected archive-candidate count, and the project's own doc tests pass.

## 7. Review

- **Ran:** `python3 -m unittest test_doc_tidy` (full, 49 tests); ERIK `node --test scripts/*.test.mjs` (full, 45
  tests); `status-list` and `status-list --check` in all three projects; `scan --git` in all three; the comments
  checker on the added lines and `check_writing.py` on the docs.
- **Proof:** each new test failed first (archive set, bad config word, missing command, moved plan). ERIK's README
  test failed against the old markers and passed once the skill wrote the list. After the rename fix, `scan --git`
  finds 63 archive candidates in ClubMatch (27 `done`, 23 `on-stag`, 10 `merged-dev`, 2 `superseded`, 1
  `dropped`) and 7 in Inspection Worx; before it, every plan in all three projects read 0 quiet days because each
  project moved its plans into folders on 12 December.
- **Not covered:** ClubMatch and Inspection Worx have no test that keeps their list current; it is rebuilt by
  `status-list` after `apply` and status changes, as the skill's loop says.
- **Left open:** ERIK shows no candidates until about 26 December, because its plans came into the workspace repo
  on 12 December from another repository, and history in another repository is not followed. Each project's
  archive triage waits for its own go-ahead. Existing status problems: ClubMatch `clubmatch-club-email-own-address-plan.md`
  has status `on`; Inspection Worx `iwx-cleanup-ledger-plan.md` has none.
- **Kept:** the four tests; `archive_statuses` and `status_list` in all three configs. All named skills were used.

---
name: doc-tidy
description: Keep a project's Markdown docs in order - plans, audits and explainers across a workspace and its repos. Gives every plan and audit a status from a fixed set (draft, approved, in-progress, built, merged-dev, on-stag, done, parked, superseded, dropped, open) backed by git and PR evidence, lists the unfinished plans by status in the plans README, archives what is merged, finished, superseded or dropped into a flat archive/ folder and rewrites every inbound link, deletes only exact duplicates and empty files, and finds stale facts in explainers (broken links and paths, docs older than the code they name, stray root docs, drifted copies, docs missing from the index). Proposes a triage first and applies only the rows a person approved. Use when asked to tidy, clean up, archive or audit docs or plans, when a plan's status is stale or missing, when a doc folder has grown messy, after a plan ships, or when a closeout check says to run /doc-tidy on a file. One global skill; each project keeps its config in docs/doc-tidy/config.json.
disable-model-invocation: true
---

# Doc tidy

Docs rot in three ways: finished plans pile up next to live ones, statuses stop telling the truth, and explainers drift from the code they describe. This skill keeps all three in check without losing history: it proposes, a person approves, and a script applies.

The skill is project-neutral. Everything project-specific lives in the project's `docs/doc-tidy/config.json` (tracked in git, beside other skills' project data such as `docs/traps/`): the doc areas and their kind, the repos and their base branches, index files, the folders whose links get rewritten, holds, and thresholds. Schema: [references/config.md](references/config.md). Status set, archive triggers and evidence rules: [references/statuses.md](references/statuses.md). Triage file: [references/triage-format.md](references/triage-format.md).

## The script

`scripts/doc_tidy.py`, Python 3 standard library, `git` on PATH, `gh` only for `--gh`. Run it from anywhere inside the project (it finds the config in the nearest parent) or pass `--root`. Call it by its full path: `python3 <this skill>/scripts/doc_tidy.py <command>`.

| Command | Does |
|---|---|
| `init` | Write a starter config from the `docs/` folders and git repos under the root |
| `scan [scope ...] [--git] [--gh] [--json] [--no-triage]` | Signals for every doc in scope; writes `<out_dir>/<date>-<scope>-scan.json` and a triage skeleton beside it |
| `apply <triage.md>` | Carry out the rows marked `y`: frontmatter statuses, `reviewed` dates, archive and move (with link rewrites), delete. Records rows marked `n` in `docs/doc-tidy/decisions.json` so they are not proposed again until the doc changes. Prints what changed, rows left undecided, files outside the link roots that still name a moved doc, and how to undo it |
| `migrate [scope] [--dry-run]` | Move older body `Status:` lines whose word is in the set into frontmatter (`status`, `updated`, `evidence`). Mechanical, so it leaves and lists held docs, words outside the set and lines that name a second state ("Approved 2 Nov. Built the same day"); run `--dry-run` first |
| `check [--strict]` | Status rules for live plans and audits; exit 1 only when the config enforces them or `--strict` |
| `links <path>` | Every inbound reference to a file, across the link roots |
| `status-list [--check]` | Write the live plans not yet merged (draft, approved, in progress, parked, built, no valid status), newest first, and a count of the finished ones, between the markers in the config's `status_list` file. `--check` writes nothing and exits 1 when the list is out of date. Run it after any status change, and after `apply` |

The script never runs a git write. Moves are plain file moves; whoever lands the change commits them.

## The loop

1. **Scan** the scope: one area, one file, or everything. Add `--git` for status work (it searches commits and branches for each plan's topic) and `--gh` when pull requests are the evidence (`gh` needs the network, so run outside a sandbox).
2. **Judge.** Open the triage skeleton. For each row, read what the signal needs before keeping it:
   - a status row: open the plan, check its evidence (cited PRs and SHAs first, then the scan's commits and branches, then `gh pr view`), and write the status as `<word>, <date>, <evidence>`. Set Confidence honestly; when the evidence is thin, leave a `flag` row with the question rather than a guess.
   - an archive row: confirm the work really is finished, superseded or dropped, and that nothing live depends on the doc.
   - a `named in code` flag: code, tests, scripts or tool data outside the link roots name the doc, so moving it breaks them (a hook test baseline, a test file's comment). Either fix those references in the same change and turn the row into `archive`, or keep the doc and decline the row (`n`).
   - a `mixed-status` flag: the old status line names two states; read the plan and write one status row.
   - an explainer flag (`subject-changed`, `broken-path`): read the doc against the code. Fix plain facts (a renamed path, a moved script) as an edit row you will make by hand; a requirement that looks changed is flagged with evidence, never rewritten unasked. When the doc is still right, add a `reviewed` row: its date silences `subject-changed` for code changes before it.
   - a rename row (`vague-name`): the scan builds the new name from the plan's title. Rewrite it by the project's naming rule (usually in the plans README; area first, then what changes, then the ticket number) and check it is not taken, here or in `archive/`. Renaming updates links inside the link roots only: tickets, chat and pull requests that name the old file keep it, so propose renames for live plans and say so in the summary. A `name-reused` flag gets the same treatment.
   - `stray-root`, `duplicate`, `empty`, `copy-drift`: follow the project's rules on where docs live and whether repos may share files.
   Drop rows that are noise. Add rows the scan could not see.
3. **Ask once.** Give the person a short summary (counts per action, anything surprising) and the triage path. They approve rows by putting `y` in the first column, or tell you which to approve and you mark them. Every row should end `y` or `n`: when they approve "high confidence only", put the medium and low rows to them as one short list, a line each with your recommendation, and mark their answer. A declined row is remembered; a blank one comes back on every run.
4. **Apply** the approved rows. Then make the by-hand edits the triage lists (index entries for moved explainers, fixed facts), and run `status-list` when the config names a list.
5. **Land** the change the way the project's rules say. Typically: a docs-only workspace change is left in the working tree with a suggested commit message; a product repo change goes on a task branch, committed and pushed, then one bundled question for a draft PR.
6. **Prove.** Rerun `scan` on the scope: applied rows are gone, no new broken link appeared, the project's doc tests pass. If `apply` reported files it could not write (a sandboxed folder, a read-only memory folder) or files outside the link roots that name a moved doc, fix those by hand and run the tests that read them.

## Rules

- **Nothing is archived on age alone.** Age only makes a finished doc a candidate; an unfinished doc that went quiet gets a "status looks stale, confirm" flag.
- **Holds win.** Docs named in the config's `holds`, in the memory index's hold section, or with status `parked` or `open` are never proposed for change.
- **Archive, do not delete.** Delete only an exact duplicate (name the file it duplicates) or an empty file; `apply` refuses anything else.
- **Plans and audits are history.** The scanner does not hold them to today's tree (no broken-path signals for them); only their status is checked.
- **Links move with the file.** Every move rewrites relative links, project-relative and repo-relative mentions and absolute paths in the link roots. Never leave a stub at the old path.
- **Keep each repo self-contained.** A doc copied into several repos stays one per repo; the skill checks the copies agree.
- **Respect where a project keeps sensitive docs** (security findings, data fixes): never move them into a repo others can read.
- **One go-ahead per run.** Apply only approved rows; a new row found while applying waits for the next run.
- Do not copy this skill into a project. Projects keep config; the skill stays here.

## First sweep of a messy project

Work in batches by area, one triage and one go-ahead each, rather than one huge triage: plans first (status, then archive), then audits, then explainers, then each repo. When every live plan and audit has a valid status, turn on `enforce_status` (and any project test that reads it).

## Related skills

- `trap-hunt`: docs that contradict the code by value (doc claims) live there; when doc-tidy finds a fact worth guarding, suggest a trap-hunt claim instead of keeping a second copy.
- `consolidate-memory`: memory files are out of scope here.
- `writing-standard` (manual: read `~/.claude/skills/writing-standard/SKILL.md`) or the project's writing rules: wording of any status or edit you write.

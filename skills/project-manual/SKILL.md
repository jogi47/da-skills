---
name: project-manual
disable-model-invocation: true
description: Create, update or check a project's pair of HTML manuals (developer and product) in docs/manuals/, each fact checked against the code at a recorded commit. Update mode rewrites only the sections whose code changed since then.
---

# Project manual

Every project gets two manuals, made and kept together:

| Manual | Reader | File |
| --- | --- | --- |
| Developer manual | Engineers and agents about to change the code | `docs/manuals/<project>-developer-manual.html` |
| Product manual | Support, QA, sales, new staff, and anyone using the product or tool | `docs/manuals/<project>-product-manual.html` |

`docs/manuals/` sits in the project's repository, or in its workspace for a multi-repository project
(ClubMatch: `clubmatch-workspace/docs/manuals/`). Use another place only when the person names one.
Every mode covers both files unless the person asks for one by name. The two link to each other in
their lead paragraphs, so a reader who opened the wrong one finds the other.

For an internal tool (agent-dev, a CLI, a pipeline), the developer manual explains how the tool is
built and decides things, and the product manual is its user guide: how to run it, what each command
and screen does, what to do when it stops. `references/manual-types.md` lists the sections for each.

A manual is worth reading only while it is right. So every fact is checked against the code at a
named commit, and the page records which code each section came from. That record makes updating
cheap later: a diff since the recorded commit says which sections may be wrong.

Every word follows the writing standard. Read `~/.claude/skills/writing-standard/SKILL.md` before
writing text (it is a manual skill, so the Skill tool cannot load it) and run its checker on each page before you call it done.

Manuals to match in tone and depth (all three carry a sources record):
- `~/tappable-repos/clubmatch-workspace/docs/manuals/clubmatch-developer-manual.html` (seven repositories)
- `~/tappable-repos/clubmatch-workspace/docs/manuals/clubmatch-product-manual.html` (five repositories)
- `~/tappable-repos/agent-dev/docs/manuals/agent-dev-developer-manual.html` (a tool, one repository)

## Pick the mode

| The person asks to | Mode |
| --- | --- |
| Write manuals for a project that has none | Create |
| Refresh, update or "bring up to date" the manuals | Update |
| Know whether the manuals are still right, without changing them | Check |

If only one of the pair exists, update it and create the other. When the existing one is up to date,
its only change is the link to the new manual in its lead: validate it and run the writing checker,
but do not stamp it. A single manual under an older name
(`<project>-manual.html`) is the developer manual unless it is plainly written for users: rename it
(`git mv` when the folder is tracked) and say so in the report.

## The tools

Both scripts are in `scripts/` (paths relative to this skill); run them with `python3 -I`. Each
prints one JSON value.

| Command | Does |
| --- | --- |
| `manual_sources.py init <page> --repo KEY=PATH ...` | Adds a sources block to a page that has none, one empty entry per section, and picks each repository's baseline commit |
| `manual_sources.py check <page> [--full]` | Per repository: first-parent commits since the recorded one, the stale sections and their files, summary sections to re-read, uncovered files grouped by folder |
| `manual_sources.py validate <page>` | The block, the page's sections, the contents links and every source agree with each other and with the repositories |
| `manual_sources.py stamp <page>` | Validates, then records each repository's HEAD and today's date in the block and the visible spans |
| `render.py <page> <out-folder> [--height N]` | Screenshots the page with headless Chrome (16000 px tall by default) and cuts it into 4000 px pieces; check that part-0 starts at the page title, and raise `--height` if the last piece ends mid-content |

`stamp` and `init` rewrite the file outside the Edit tool, so Read the page again before the next
Edit. Edit the sources block itself with the Edit tool like any other text; never patch it with an
ad-hoc script.

### The sources block

```json
{"generated": "2026-12-01",
 "repos": {
  "backend": {"path": "../../clubmatch-backend", "commit": "3cd9585b0"},
  "workspace": {"path": "../..", "commit": "0400348"}
 },
 "ignore": ["docs/plans/"],
 "sections": {
  "payments": ["backend:route-services-models/**/payments/", "backend:utils/lib/stripe*.js"],
  "example": [],
  "start": "summary"
 }}
```

- **Repositories.** One key per Git repository, with `path` relative to the manual's folder. In a
  workspace, each nested repository gets its own key, and the workspace itself is a repository too
  when sections cite its CLAUDE.md, rules or docs. Use a readable key when the folder name is
  misspelt (`website` for `Clubmatch-webiste`).
- **Sources** are `<repo>:<pattern>`. `*` and `?` stay inside one folder, `**` crosses folders, and a
  trailing `/` means everything under that folder (`src/*/models/` works). Keep them tight: a section
  that lists `src/` goes stale on every commit. For a product manual, list the backend handlers that
  hold the rules plus each client's folder for that area's screens; leave shared UI component folders
  out, since they touch every section. When one file holds every screen (a single-page dashboard),
  list it on each screen section and accept that `check` flags them together; re-read them together.
- **Only files Git tracks can be sources**, because only they show up in a diff. A gitignored or
  untracked doc can be cited in the page's text, not listed here; `validate` says when this happens.
- **`[]`** marks a snapshot (a worked example, a recorded run) that no code change makes stale.
- **`"summary"`** marks a section that sums up the others (start here, open points, glossary, sharp
  edges). `check` lists these for a re-read whenever anything changed. A limits section is not a
  summary: give it the files that hold its constants, so a changed number shows up in the diff.
- **`ignore`** adds to the built-in list of files that never count as uncovered (tests, lock files,
  translation catalogues, native build folders, images, CI config).
- **Visible stamps.** Each repository needs a `<span data-manual="commit:<key>">` and the page needs
  at least one `<span data-manual="date">` (add `data-format="short"` for "Dec 2026" in a narrow
  place). Put them at least in the sidebar subtitle and the footer, and use spans (not plain text)
  wherever else the page names its commit or date, since `stamp` rewrites only spans.

## Create

Do the reading once and write both manuals from it. Most facts feed both, seen from two sides.

1. **Pick each manual's sections** from `references/manual-types.md`. Drop what is thin for this
   project; add a section for any subsystem the lists do not name.
2. **Read before writing.** README, CLAUDE.md, design docs and entry points first. For more than a
   small codebase, send read-only `sonnet-scout` subagents one area each and spot-check their main
   claims in the code yourself before you write them down. For the developer manual, ask scouts for
   how each area works; for the product manual, ask for what a user meets (labels, buttons,
   confirmations, limits, error text), each with `file:line`, and nothing about internals. Ask each
   scout also for every statement in the project's own docs for its area that the code contradicts,
   with both locations; these feed the developer manual's sharp-edges section. A UI
   file too big to read whole: grep it for headings, tab names and button labels first, then read
   the render functions those point to.
3. **Check every claim against the code.** Where a doc and the code disagree, the code wins, and the
   developer manual says so in its sharp-edges section. Numbers (limits, timeouts, retries, fees,
   defaults) come from constants in the code. A value set by environment configuration or a schedule
   held outside the repositories is written as such, never as a fixed fact.
4. **Find a worked example** for the developer manual: a real record (a run, a request, a ticket's
   path through the system) read end to end. The product manual's example is its "first piece of
   work" section; it links to the developer manual's example rather than retelling it.
5. **Write both pages** from `assets/template.html`, keeping its CSS and script, and run the writing
   checker as soon as the text is written. The product manual describes what a user sees and does,
   screen by screen or command by command, and names the role that can do it; it mentions code only
   where a reader needs a name to search for. Repeat a number in both manuals when the user meets it
   on screen; for the reason behind it, link to the developer manual.
6. **Add the sources block**: `init` with every repository, then fill each section's sources with
   the Edit tool, and add the visible stamps.
7. **Finish each page:** `validate`, the writing checker, `render.py` (read every piece; fix
   overlapping diagram labels and empty sections), then `stamp`. Report both paths.

## Update

Run this for both manuals. A change usually touches both from different sides (a new setting is a
code path in one and a screen in the other), so do the reading once and apply it to both.

A page written before the code existed (from scope documents or a prototype, describing plans
rather than code) is not diffed: rewrite it from the code with Create's reading steps, keep its open
points and confidentiality notices, and say in the report that it was rewritten.

1. **A page with no sources block** needs one first:
   - Run `init` with every repository the page covers. It records the commit the page names when you
     pass it with `--commit KEY=SHA`; for the others it takes the last first-parent commit before
     the manual's own first commit in Git. Check the rule: where the page names a commit, `init`
     without `--commit` should pick that same one. Say in the report how each baseline was chosen.
   - Map each section's sources and add the visible stamps, then `validate`.
2. **Run `check`.** If `upToDate` is true, say so and stop: never stamp a page nobody re-read.
3. **Choose how to re-read.**
   - *Close behind* (a few dozen first-parent commits, a few stale sections): for each stale section,
     read its files' diffs (`git diff <recorded> HEAD -- <files>`) and the section, and fix what the
     change made wrong or incomplete.
   - *Far behind* (`check` gives `advice`, or most sections are stale): a diff read is impossible at
     this size. Re-verify instead: one `sonnet-scout` per section or group of sections, using the
     scout brief below, then spot-check their main claims yourself.
4. **Edit with care.** Leave correct text alone so reviewers can see what moved. Fix errors that were
   already there at the recorded commit too, and list them separately in the report.
5. **Uncovered files.** Read `byFolder`. Most of it is noise. A folder that adds a subsystem, command,
   screen or setting gets a sources entry on an existing section, or a new section with a contents
   link and a sources entry. Add lasting noise folders to `ignore`.
6. **Re-read the summary sections** in full against the code, whatever the diff says: they sum up
   everything, so a change anywhere can make them wrong.
7. **Finish each page:** `validate`, the writing checker, `render.py`, then `stamp`, then `check`
   (expect `upToDate: true`). Report per manual: baselines and new commits, each changed section and
   why in one line, errors found that predate the baseline, and claims carried over without
   re-reading the code.

### Scout brief

Give each scout the repository paths, the recorded commit and HEAD for each, the section's text (or
its line range in the page), the relevant first-parent log (`git log --first-parent --oneline
<recorded>..HEAD -- <section's sources>`), and ask for three lists with `file:line` for every item:
**wrong** (a statement the code at HEAD contradicts), **missing** (behaviour at HEAD the section should
cover), **confirmed** (statements checked and still true). Ask for facts, not prose, and tell it to
leave out account ids, profile names, bucket names, hostnames and keys it comes across.

## Check

Run `check` on both manuals and report, per manual: recorded commits, HEADs, first-parent commits
behind, stale sections with their files, summary sections due a re-read, and uncovered folders worth
a section. Change nothing.

## Page rules

- Start with the point. The lead paragraph says what the system is, who the manual is for, links the
  other manual of the pair, and gives the commit and date it was checked at, with "where this page
  and the code disagree, the code is right".
- "Start here" holds ten numbered facts that explain most of the system's behaviour.
- Each section opens with one muted `why` line. Use `ul.rules` / `ol.rules` for lists and tables for
  comparisons, since the search box filters list items and table rows.
- Use `.key` for the one thing a section's reader must not miss and `.note` for a warning.
- Draw an SVG diagram where a flow or a structure has three or more parts, using the classes the
  template's comment lists so it follows light and dark mode.
- Name each concept once and keep that name. Say what is not built as plainly as what is.
- Leave out credentials, tokens, private hostnames, cloud account ids, profile names, bucket and
  distribution ids, customer data and requirement text.

## Keeping manuals current without being asked

This skill only runs when invoked. To keep the manuals current on their own, the person can add a
scheduled task that runs check mode weekly and update mode when it reports stale sections, or a line
in the repository's CLAUDE.md asking agents to run update mode after changing a subsystem the manuals
cover. Offer this once after creating manuals; set it up only if they agree.

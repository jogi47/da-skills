---
name: session-report
description: At the end of a session, write one HTML page of everything the session achieved, built only from past history. It covers the whole chain - every session this one was handed over from, and every child, hand-off and fork under them - and centres on behaviour a user sees, before and now, with screenshots in a click-through slideshow. Collects every screenshot from the transcripts into a kept folder. Runs nothing - no servers, test sessions, builds or tests. Run it again in the same session to bring the page up to date. Manual use only, through /session-report.
argument-hint: "Optional: a session id (local_... or transcript uuid); blank = this session"
disable-model-invocation: true
---

# Session report

Write one page that tells the user what changed for the people who use the product, across this
session and every session connected to it, with the screenshots that show it. The evidence is the
history only: transcripts, the app's session records, files and git state on disk.

## 0. Hard limits

- **Run nothing.** No dev servers, test sessions, `agent-test`, `iwx`, simulators, emulators, builds,
  test suites, previews or browser checks. If something was never checked in the history, the report
  says so; you do not check it now.
- **Read-only everywhere except the report folder.** No git writes (commit, stash, switch, push), no
  edits to code, docs, plans, tickets or memory. Read-only git (`log`, `show`, `status`, `branch`,
  `diff`) is fine.
- **Never publish** the page (artifact, ticket, chat post) unless the user asks for that publication.
- **Never put a password, token or personal data on the page.** Look at a screenshot before you use
  it; a shot showing a credential or a real person's details goes in `hide_shots`.
- The workspace's own rule files win over this skill where they are stricter.

## 1. Collect

From the workspace folder (the session's starting folder):

```bash
python3 <this skill>/scripts/collect.py            # this session, from the environment
python3 <this skill>/scripts/collect.py --session local_...   # another session
```

It prints the report folder: `<workspace>/tmp/keep/session-report/<id8>-<slug>/`, keyed by the
first session in the chain, so a second run in the same chain finds the same folder. `tmp/keep/` is
never cleaned automatically, so the screenshots stay. If the workspace is not a git repo or `tmp/` is
not ignored, check with `git check-ignore -q tmp/keep` and tell the user if the folder would be
tracked; do not edit `.gitignore` yourself.

How it finds the chain (Claude desktop app session records):

- **Up:** from the named session, through hand-offs (a session started from another and detached, or
  whose brief says it continues handed-off work) and user forks, to the first session.
- **Down:** from that first session, every child, hand-off and fork, recursively.
- A session that is only a child of a coordinator stays alone: its parent and siblings are not
  pulled in. To report the whole family, run it from the parent.
- Each session's transcripts and its sub-agent transcripts are read. Outside the desktop app (plain
  CLI), only the named transcript and its sub-agents are read.

It writes `evidence.json`, `digest.md` and `shots/` (every screenshot, once, named by content hash:
tool screenshots, images the user pasted, image files named in tool calls). It prints whether
`report.json` already exists.

## 2. Read the evidence

1. Read `digest.md` in full, in chunks. It has, per session: the user's prompts, what Claude said,
   wrap-up recaps, child reports, files edited, commits, PRs and artifacts, notable commands, and a
   line per screenshot with what Claude said right after taking it.
2. Work out what was **asked**, what was **built**, what was **checked** and what was **left**. The
   last recap of each session and the children's reports are the best summaries; the prompts tell
   you what the user wanted; the timeline tells you when something was undone or replaced. The latest
   state wins.
3. Confirm what the history says about code with read-only git where it matters: does the commit
   exist, is it on the branch named, is the work committed or still uncommitted, was it pushed. Report
   what you see; never "fix" it.
4. Plan docs, feature-map entries and tickets named in the history may be read for the user-level
   wording (screen names, labels, roles).

## 3. Choose screenshots

Screenshots matter most to the user. Spend the effort here.

- For every change, look (Read the image) at the candidate shots: the ones the digest places near that
  work, and the ones whose "Claude then said" line describes it. Choose the shots that show the
  behaviour. A **before** shot shows the old behaviour or the bug; an **after** shot shows the new
  behaviour on the screen a user meets.
- A before shot exists only if the history took one (often while reproducing the bug or at the start
  of the work). If there is none, leave `shots_before` empty: the page says so. Never pass off an
  after shot as a before shot.
- Write a caption in `captions` for every shot you use: what screen, which role, what to notice.
- Hide blank, broken, duplicate and near-duplicate shots, and any with credentials or personal data,
  through `hide_shots`. Everything else stays under "All other screenshots", so hide only what is
  noise.
- With hundreds of shots, look at the ones nearest each change first; you do not need to open every
  shot, only every shot you place in a change.

## 4. Write report.json

Format and every field: `references/report-format.md`. The essentials:

- **One entry in `changes` per user-visible behaviour change**, most important first. Write `before`
  and `after` as what a person saw or could do, in the product's words (screen names, button labels,
  roles). No code, file names or class names there; those go in `refs` at most.
- **Status from the evidence only:** `done` means built and seen working in the history; built but
  never run is `not-verified`; asked for or started but not built is `not-done`. Do not round up.
- Work with no effect users see (tooling, docs, tests, refactors, plans) goes in `other`, one line
  each. Anything unfinished, parked, failing or waiting on someone goes in `open`.
- If the user's workspace has a writing-rules skill (for example `~/.claude/skills/writing-standard/SKILL.md`; read the file, since
  it is manual and the Skill tool cannot load it), follow it
  for every sentence on the page.

**Second run in the same chain** (`report.json` exists): read it, then bring it up to date with the
new evidence: change statuses, add or remove changes, swap screenshots. Write it as the current state
only. No "updated", "previously", "now also" or change log on the page.

## 5. Render and check

```bash
python3 <this skill>/scripts/render.py <report folder>
```

It validates `report.json` (fields, statuses, every screenshot id) and writes `index.html` next to it,
loading shots from `shots/` by relative path. Fix every error it prints and run it again. If a
writing checker exists (for example `~/.claude/skills/writing-standard/scripts/check_writing.py`), run it on
`index.html`, fix what it finds in `report.json` and render again.

## 6. Reply

Short: the page path as a link, the count of changes by status, the number of screenshots used, and
any gap that matters (a change with no screenshot, a session whose transcript was missing, work not
committed). In the Claude desktop app, also send `index.html` to the user with `display: "render"`
where a file-sending tool exists. Do not offer to run checks for the gaps.

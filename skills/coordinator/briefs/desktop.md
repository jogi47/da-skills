# Session brief template (Claude desktop app, Claude Code sessions)

Fill every section; write "none" rather than leaving one out. The session has seen none of the
coordinator's conversation, so name files by absolute path and state facts, not references to earlier
discussion.

Use it only for a fresh session. A follow-up to an existing session that already has the context goes
by `SendMessage` with just the delta: what changed, the findings file or plan section, done-when, and
any hold added since its brief.

Start settings (passed to `start_session`, not written into the brief):
- `context: "fresh"`, with `background` of at least 80 characters.
- `model`: the current Sonnet id; `effort: "medium"`. Change only when the user names another for this task.
- `permission_mode`: omit, so the session inherits the coordinator's. Never pass a higher one.
- Where it works: `use_worktree` omitted (main checkout) from a workspace folder that is its own repo;
  `cwd` only when the user named the repo for this task (see `../hosts/desktop.md`, Worktrees).

```
## Goal
One or two sentences: what must be true when you finish.

## Context
What this is part of and why. Decisions already made, anything ruled out.
Paths or links to the plan, ticket and PR (read them; they are not copied here).

## Repo and where you work
Repo: <absolute path>. Before anything else, open its CLAUDE.md and CLAUDE.local.md (if present)
with the Read tool. Repo rules and skills load only once a file in that repo has been read, so do this
even if you think you know the rules. Prefix every shell command with `cd <repo> &&` (or use
`git -C <repo>`), since each command starts back in the folder the session opened in.
Where: <main checkout | your own worktree at <path>>, branch claude/<topic>-<slice> cut from
origin/claude/<topic>-int (the coordinator's integration branch) with --no-track:
`git -C <repo> fetch origin`, then
`git -C <repo> switch --no-track -c claude/<topic>-<slice> origin/claude/<topic>-int`.
Other writers at the same time: <none | which files they own>.
Device or browser host you own: <none | the simulator, emulator serial, local server or browser host
this session may drive; use your own browser tab and touch no other>.

## Limits
- Follow the workspace's permission rules (<path to CLAUDE.md section>). In short: <what this session
  may do without asking, for example commit and push its own task branch; what it must not do, for
  example open a PR, push a shared branch, write a shared database, trigger a pipeline>.
- Commit and push your own branch claude/<topic>-<slice> yourself, as often as the work needs, without
  handing it to the coordinator: `git -C <repo> add <paths>`, then `git -C <repo> commit ...`, then
  `git -C <repo> push origin claude/<topic>-<slice>`, each in a call of its own, never chained with
  edits or scripts. Every branch you create starts with claude/; never commit to one that does not.
- Never open a PR, and never push to, merge into or rebase the integration branch
  claude/<topic>-int; the coordinator merges your pushed branch. If it reports a conflict,
  <the profile's conflict step; by default: merge origin/claude/<topic>-int into your own branch>,
  resolve, rerun your targeted checks and push.
- Holds on this area: <none | the hold, for example "do not run script X on any shared DB">.
- Never copy secrets or personal data into files or your report.
<For a review or investigation: read-only. Edit nothing and run nothing that changes state.>

## Files or area you own
- <absolute path or directory>
Touch nothing else. If another file needs changing, stop and say which and why.

## Steps
1. ...
Skills to load: <name, or none>

## Checks while you work
Run only what your change can reach until the commit you report:
- unit tests: <the repo's scoped command, for example `test-affected <repo> --slice`>, and the one
  failing test until it passes;
- static analysis and lint on the changed files only (whole-repo analysis repeats the same old
  findings and tells you nothing new);
- end-to-end or API scenarios: only the ones that cover your change (<for example `cmx impact`, then
  `cmx replay <scenario>`>).
Run every full suite once, on the commit you report: <the full commands>. A second full run on the
same commit, or a full run after each small fix, wastes minutes and machine time that other sessions
share. If a fix round follows, run its targeted checks, then the full suites once more at its end.

## Done when
- <checkable condition>
- <command to run and the expected result>

## Report back (short)
Write anything long to <file or plan section> and give its path.
- Branch and head SHA you worked on or reviewed.
- Files changed, one line each.
- Commands run and their results; quote errors exactly.
- What you did not do or could not check, and why (a blocked command or missing access: say exactly
  which, so the coordinator can get it unblocked).
- What you left running (local API, simulator, dev server, background job), or "nothing".
- If you stop while a background job is still running, say "waiting on <job>", not "done".
- Questions left for the coordinator.
<For a review: findings with file, line, severity and a concrete failure case.>
```

## Standby brief (reviewers, runtime testers, gate sessions)

For sessions started up front (`../hosts/desktop.md`, Starting sessions only in a user turn). Fill it
like the full template, with these differences:

- **Goal:** "You are the <reviewer | runtime tester | gate checks | final reviewer> for <slice or
  batch>. Wait for a message from the coordinator before doing the work."
- **Steps:** 1. Read the repo rules, the plan path and the common review or test file now. 2. End your
  turn with one line: "Ready, waiting for the SHA." 3. When the coordinator's message arrives, it gives
  the branch, the SHA or commit range (for the re-review, the commits since your first review) and the
  output file. Do the work then, on exactly that scope.
- **Limits:** read-only, as for any review or test. Never start on your own and never review a SHA you
  were not sent. A reviewer handles its slice's review and its one re-review, with a final verdict; any
  other standby session handles one message only.
- **Done when** and **Report back:** as the full template, filled in from the coordinator's message.

The wake-up message, sent with `SendMessage`, carries only the scope (branch, SHA or range), the
previous findings file if any, decisions made since the batch began, and the output file path.

A runtime check on a shared environment (after a deploy) points the tester at the project's own guide for that
environment when it has one, instead of restating its rules, and names the deployed commits. The tester confirms the
environment runs those commits before its first click; a local build pointed at the shared API is not a result there.

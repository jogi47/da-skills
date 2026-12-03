# Host: Claude desktop app (Code tab)

Read with `../SKILL.md`. Where they differ, this file wins. Here a child is a Claude Code session.

## Tools

The session tools may be deferred. Load them with one `ToolSearch` call:
`select:mcp__ccd_session__start_session,mcp__ccd_session_mgmt__list_sessions,mcp__ccd_session_mgmt__list_events,mcp__ccd_session_mgmt__archive_session,SendMessage`

| Need | Tool |
|---|---|
| List this workspace's children | `list_sessions`; keep only sessions whose project folder is this workspace |
| This coordinator's own id | `$CLAUDE_CODE_HOST_SESSION_ID` (the `local_…` id), or `$CLAUDE_CODE_SESSION_ID` if that is empty |
| Which children are yours | sessions this coordinator started, as recorded in its ledger |
| Start a child | `start_session` with a full brief (settings below) |
| Follow-up to an idle child | `SendMessage` with `to` set to its `local_…` session id and only the delta |
| Read a child | `list_events`, latest few, paged |
| Archive a child | `archive_session`, only on the user's yes |

Use only visible sessions the user can open; never hidden Agent-tool subagents. Link a session in a
reply by its `local_…` id.

## Child settings

- `context: "fresh"`, with `background` of at least 80 characters, and a complete brief from
  `../briefs/desktop.md`.
- `model`: the current Sonnet id; `effort: "medium"`. Change only when the user names another model or
  effort for that task.
- `permission_mode`: omit, so the child inherits yours. Never pass a higher one.

## Starting sessions only in a user turn

The app refuses `start_session` in a turn that a background task, another session's report or a
`<side-sessions-event>` started; only a turn the user's own message started may start a session. In any
other turn a start becomes a proposal card that waits for the user's click. Most reviewer, runtime-test
and gate starts fall in those turns, so without planning ahead the user clicks a card for each one. On
3 December 2026 a five-slice batch needed eight such clicks.

So start every session the batch will need while the user is present, in the turn that starts the batch:

- **Builders** with their full brief, as usual.
- **Standby sessions** for every later step: one first-round reviewer and one re-reviewer per slice (or
  per group of small slices that share a reviewer), one runtime tester, and the gate pair (full checks
  and the final whole-branch review). Each gets the standby brief from `../briefs/desktop.md`: it reads
  the rules, says it is ready, and does nothing more until the coordinator messages it a SHA and scope.
- Later, in any turn, wake a standby session with `SendMessage`, which the app allows in every turn.
  Each standby session is used for one round only and never reused, so the budget of two review rounds
  per slice (`../SKILL.md` section 6) and the rule that a reviewer is never the worker both hold.
- A slice that needs no re-review leaves its re-reviewer unused; offer to archive it with the others at
  the end.
- New scope that arrives mid-batch (a rule the user adds) has its first review folded into the slice's
  re-review where the timing allows. Start an extra session for it only in a turn the user started, or
  say plainly that it will need one card.

The batch preview (`../SKILL.md` section 8) lists every session, builders and standby, so the user's one
yes covers all of them.

## Integration worktree setup

A new integration worktree has no `node_modules` and no built workspace packages, so its commit hooks
fail (lint without built types reports every import as `any`, and commitlint is missing). Before the
first merge, run `pnpm install` and build the shared packages there, with the repo's Node version on
`PATH`.

## Ledger

`tmp/skills/coordinator/desktop-<id>.md`, with the id from the environment as above. It survives compaction
because it comes from the environment. Cleanup touches only other `desktop-*` files; `t3-*` files belong
to coordinators in T3 Code.

## Worktrees

- `use_worktree` branches the repo the session starts in. If the workspace folder is its own git repo
  with the product repos nested inside, never pass `use_worktree: true` from the workspace folder.
- `start_session` accepts `cwd` only when the user named that repo or folder in their own words for
  this task. When they did, a writing child may start with `cwd` set to the product repo, and then in
  its own worktree there if parallel writers need it.
- When they did not, the default is the product repo's main checkout, reached from the workspace
  folder (`use_worktree` omitted), with one writer at a time per repo. If two writers on one repo are
  needed at once, ask the user to name the repo so `cwd` can be used.

## Integration branch

The commands for `../SKILL.md` section 9. Run each from the workspace folder with `git -C`, no `cd`.
Worktree commands and `git push` run outside the sandbox, each alone in its call (no pipe, no `&&`).
On `claude/*` branches, in a workspace that frees them, your merges and pushes of the integration branch
and the children's commits and pushes of their own branches run without a prompt; keep each such git
step in its own call so the workspace's hook can read all of it.

- Create: `git -C <repo> fetch origin`, then
  `git -C <repo> worktree add --no-track -b claude/<topic>-int <workspace>/tmp/worktrees/<topic>/<repo> origin/<base>`,
  then `git -C <worktree> push origin claude/<topic>-int`. Never `-u`.
- A child working in the repo's main checkout cuts its branch with
  `git -C <repo> fetch origin` and
  `git -C <repo> switch --no-track -c claude/<topic>-<slice> origin/claude/<topic>-int`. It cannot check
  out the integration branch itself, because your worktree holds it.
- Merge a child: `git -C <worktree> fetch origin`, then
  `git -C <worktree> merge --no-ff origin/claude/<topic>-<slice>`, then
  `git -C <worktree> push origin claude/<topic>-int`. On a conflict, `git -C <worktree> merge --abort`.
- Before each merge, confirm `git -C <worktree> branch --show-current` is the integration branch and
  `git -C <worktree> status --short` is empty.

## Pull requests

Open the integration PR as a draft with `gh pr create --repo <owner/repo> --draft --base <base>
--head claude/<topic>-int --body-file <file>` (body file under `tmp/tasks/<topic>/`). A PR you opened
needs nothing further from the host; report its link and state as `../SKILL.md` section 10 says.

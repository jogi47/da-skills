# Host: Claude desktop app (Code tab)

Read with `../SKILL.md`. Where they differ, this file wins. Here a child is a Claude Code session the
user can open and watch.

## Tools

The session tools may be deferred. Load them with one `ToolSearch` call:
`select:mcp__ccd_session__start_session,mcp__ccd_session_mgmt__list_sessions,mcp__ccd_session_mgmt__list_events,mcp__ccd_session_mgmt__stop_session,mcp__ccd_session_mgmt__archive_session,SendMessage`

| Need | Tool |
|---|---|
| Start a child | `start_session`, `initiation: "user_asked"` (the user asked for the hunt), with the full brief |
| Follow-up to an idle child | `SendMessage` with `to` set to its `local_…` id and only the delta |
| Read a child | `list_events`, latest few, paged |
| List the children | `list_sessions` with `linked: true` |
| Stop or archive a child | `stop_session` when the hunt is over; `archive_session` only on the user's yes |

Use only visible sessions. Never hidden Agent-tool subagents for hunting or confirming. Link each child
in a reply by its `local_…` id.

The app starts a child only on a turn that the user's own message began. On a turn that a finished
background task, a side-session event or another session's message began, `start_session` is refused.
So start a stack in the foreground, or start children in the same user turn that asked for them; if a
stack is only ready on a background turn, end that turn with one question ("Start the hunters?") rather
than a proposal card. A proposal card the user clicks starts its own session: find it with
`list_sessions` (`linked: true`) instead of calling `start_session` with its `proposal_id`.

## Child settings

- `context: "fresh"`, a `background` of at least 80 characters, and the filled brief.
- `model`: the current Sonnet id, unless the user names another.
- `effort`: omit. Never raise it.
- `permission_mode`: omit, so the child inherits yours. Never pass a higher one.
- `use_worktree`: omit. Hunters write nothing in any repo; they share the main checkout read-only and
  write only into the run folder.

## Browser and devices

Tools per surface: `../SKILL.md` section 2a.

- Every child session has the in-app browser tools. The browser pane may be shared, so a child works in
  its own tab (`tabs_create` first, its `tabId` on every call) and never touches another tab.
- Tabs on the same origin share cookies, so two children signed in as different roles on the same URL
  sign each other out. Give parallel browser children separate hosts (an isolated test session's
  per-runner URLs) or run them one after another.
- The iOS simulator and Android emulator belong to one child at a time; the ledger says which.

## Ledger

`<run folder>/ledger.md`. Its first line holds this lead's session id (`$CLAUDE_CODE_HOST_SESSION_ID`,
or `$CLAUDE_CODE_SESSION_ID` if that is empty) so a compaction summary carries it.

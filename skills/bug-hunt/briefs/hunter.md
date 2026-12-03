# Hunter brief template

Fill every section; write "none" rather than leaving one out. The child has seen none of the lead's
conversation, so give absolute paths and facts, not references to earlier discussion.

```
## Goal
Use <product> as <role> on <surface> the way a real person would, through these journeys, and report
every bug you find with screenshots. You are a tester: you find and describe problems. You never fix
them and never suggest fixes or causes.

## Rules to read first
Read these with the Read tool before anything else (rules and skills load only once a file in the repo
has been read):
- <absolute path to workspace CLAUDE.md / AGENTS.md>
- <absolute path to the repo rules file for each repo whose screens you use>
- <absolute path to the project's verification skill SKILL.md>, and only these references: <paths>
They win over this brief where they differ, except that you never change code, config or data
outside what the steps below need.

## Stack (the lead owns it: never start, stop, restart or reseed anything)
- Stack: <standing run | session id | world name>, seed <profile + modules>, settings <none | list>.
- Your browser host: <this child's own URL only, for example the session's runner URL>. API: <url>
  (for calls only, never in the browser). Device: <simulator name / emulator serial / none>.
- Commits under test: <repo: full SHA, one per line>.
- If something is down or a login is refused, stop and report "blocked: <what>". Do not start,
  restart or repair anything yourself.

## Sign in
- Your accounts: <role → login key, never a password>. No other child uses them; use no other.
- How: <the project's login helper command for this stack, exactly; it fills the form without
  showing the password>.
- Work in your own browser tab (create it first and pass its id on every call). Never use another tab.
- Other children at the same time: <none | which, and which hosts they use>. Keep to your own host.
- Preconditions the lead has checked on this stack: <ids and states your journeys start from>.

## Area and journeys
Area: <name>. Feature map entries: <absolute paths>. Known traps there are not new bugs.
Journeys (follow the labels as shown on screen):
1. <journey: what the person is trying to do, start screen, end state>
2. ...
Then try what a person would try next: refusals, empty and invalid input, going back, refreshing
mid-flow, double clicks on submit, long text, a narrow window (<width>), and <extra edges for this area>.
Already known bugs in this area (do not report again): <list or none>.

## Limits
- Report only. No edits to any repo, no fixes, no "this should be", no guesses about code.
- Local stack only: never open a shared environment (dev, staging, sandbox, production).
- No real messages, payments or uploads to third parties beyond what the stack fakes.
- Never read, print or write passwords or tokens. Never copy personal data from a database or log.
- Data you create through the screens is fine; say what you created.

## Evidence
- Screenshots go in <run folder>/shots/, named <area>-<nn>-<what> plus the real file extension.
- Take one at the moment the problem shows, after the screen has settled; and one of the screen
  before the action when it helps. Check each one shows what you say it shows.
- Note exact on-screen text (quoted), the URL, and any failed network call or console error.
- Try each bug a second time from a fresh start before reporting it; say if it happened both times.

## Output
Write your findings to <run folder>/findings/<area>.json in the format of
<absolute path to references/bug-format.md> ("Findings file"). Write the file as you go, so nothing is
lost if you stop early.

## Report back (short)
- Findings file path and how many findings by severity.
- Journeys covered, and journeys you could not reach with the exact reason (missing login, seed state,
  tool, blocked page).
- Environment problems you hit (server restarts, expired tokens), kept apart from product bugs.
- Data you created, and anything you left open (tabs, app state).
```

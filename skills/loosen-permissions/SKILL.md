---
name: loosen-permissions
description: Give agents more room and more speed in one project or workspace, without side effects. Reads the project's past Claude Code sessions and finds every place an agent stopped for permission (a prompt the user answered, or a call the auto-mode classifier, a hook or a safety check refused) and every call that waited on an auto-mode classifier check it always passes. Sorts each into free it, narrow it, keep it or not a settings problem, checks the proposals against the user's auto-mode trust settings (environment, allow, soft_deny, hard_deny), and after one go-ahead rewrites the project's Claude permission settings, the OpenCode rules made from them and, where a rule cannot express it, the auto-mode trust text, with tests, docs and a ledger so the next run only looks at what is new. Run it periodically, from the project folder.
disable-model-invocation: true
---

# Loosen permissions

Every stop for permission costs the user a click and costs the agent its flow. Most stops are for
things the user approves every time. In auto mode there is a second, quieter cost: every call that no
rule allows waits for a classifier model call before it runs, thousands of times a week, even when the
answer is always yes. This skill finds both in the project's own history and removes the ones that can
go without risk, so agents work more on their own, and faster, with each run.

The aim is the most freedom with no side effects. A stop stays when the action reaches other people or
shared systems, cannot be undone, touches secrets or production, or when the user's answers show they
really decide case by case. Everything else is a candidate.

Run it from the project or workspace root. It works for any project; nothing here is specific to one.

## How permissions work (read before proposing anything)

**Claude Code**

- Rules live in `permissions.allow`, `ask` and `deny` of `~/.claude/settings.json` (user),
  `<project>/.claude/settings.json` (shared) and `<project>/.claude/settings.local.json` (personal).
  **deny beats ask beats allow**, across all files. An allow entry can never override an ask entry; to
  free something an ask entry covers, remove or narrow that ask entry.
- `Bash(cmd *)` matches by glob: `*` matches anything, spaces included, and `Bash(x:*)` means
  `Bash(x *)`. A compound command (`a && b | c`) is allowed only when every part is allowed, and a
  command too complex to parse always prompts (`bashMiss:too-complex`); the fix there is a script file
  or a simpler command, not a rule.
- Tools are matched by name: `Artifact`, `mcp__server__tool`, `mcp__server__*`, or `mcp__server`
  for every tool of that server.
- An allow rule also skips the **auto-mode classifier**. That is what makes it useful in auto mode, and
  also what makes it dangerous: after the rule, nothing reads the chat before the call runs. Allow only
  what is fine to run whenever an agent wants to, or what the user's written rules already restrict
  (for example "push only when I say so in chat") and the user has said they trust agents to follow.
- With the sandbox on and `autoAllowBashIfSandboxed`, sandboxed commands run without prompts. Commands
  in `sandbox.excludedCommands` and calls with `dangerouslyDisableSandbox` lose that and go through the
  rules, so they are where Bash prompts usually come from.
- Read-only commands Claude Code already allows (`cat`, `ls`, `grep`, `git status`, `gh pr view`,
  `docker ps` and the like) need no rule. Do not add one.
- Safety checks (paths under `~/.claude`, settings files, some shell constructs) and hooks cannot be
  turned off by an allow rule. Report them; do not try to get around them.

**Auto mode**

- In auto mode a call that no allow rule matches goes to a classifier model, which reads the chat and
  decides. That adds a model round trip to the call, so even read-only work (`git status`, `npm test`,
  browser reads) is slower than it needs to be. In auto mode, rules are worth adding even for commands
  Claude Code treats as read-only in other modes; the scan shows which ones actually waited.
- The classifier is steered by the `autoMode` block of the user's `~/.claude/settings.json`: plain
  sentences in `environment` (the circle of trust: which hosts, environments, files and accounts are
  test or local and may be used freely), `allow` (actions the classifier should let through),
  `soft_deny` (actions to refuse unless the user asked in chat) and `hard_deny` (never). Each list
  starts with `"$defaults"`, which keeps the built-in rules; never remove it.
- **An allow rule is decided before the classifier, so the classifier, and every `soft_deny` and
  `hard_deny` sentence, is never consulted for a call the rule covers.** Before proposing an allow
  rule, check it against every `soft_deny` and `hard_deny` line. If it covers something a line forbids
  or limits ("never git add, commit or push unless the user asked in chat"), either leave that action
  to the classifier, or ask the user whether the rule should change and change the sentence too, so
  the written rules and the settings agree.
- Some trust cannot be written as a permission rule: a browser or MCP tool cannot be scoped to a host,
  and the classifier is the only thing that tells a local test page from a live site. For those, the
  fix for repeated wrong blocks is a clearer `environment` or `allow` sentence (name the hosts, ports,
  accounts and files that are safe), not an allow rule on the tool.
- When the classifier is down, it refuses (`auto-mode:unavailable` in the scan). Allow rules keep
  routine work going through those outages.

**OpenCode**

- OpenCode allows every tool by default. It stops only where its `permission` config says `ask` or
  `deny` (in `opencode.json`, the project's or `~/.config/opencode/opencode.json`). So freeing an
  action in OpenCode means removing or narrowing an `ask`; allow entries change nothing there.
- Some projects generate `opencode.json` from Claude's settings (look for a sync script, for example
  `scripts/agent-policy/sync.py`, and a note in the project's CLAUDE.md or README). Then edit Claude's
  settings only and run the generator. Never hand-edit a generated file.
- `opencode.json` and `.mcp.json` often hold credentials and may be blocked from reading. Do not read,
  print or paste them. Read the generator's source or its tests to learn what it writes.
- Claude transcripts are the only history this skill reads. OpenCode sessions are not scanned.

## Steps

### 1. Learn the project's rules

Read, before anything else:

- the project's `CLAUDE.md` (and each repo's `CLAUDE.local.md` if it has repos inside), especially any
  "ask every time", "never" or "non-negotiable" list. **Anything the project's rules say must stop
  for the user stays a stop** unless the user changes that rule in this conversation;
- every settings file listed above, and the project's sandbox settings;
- the `autoMode` block of `~/.claude/settings.json` (and any in the project's settings): the trusted
  hosts and environments in `environment`, and every `soft_deny` and `hard_deny` line, which proposed
  allow rules must not undercut. Do not print values the user keeps there besides the sentences;
- how the settings are kept: a generator, copies in sub-repos, tests that pin which commands must ask
  (search for `MUST_ASK`, `test-settings`, `test_settings` or similar), and docs that describe the
  rules (an enforcement table, a sandbox explainer);
- the ledger from the last run, if there is one (step 6 says where).

### 2. Scan the history

```sh
python3 <this-skill>/scripts/scan_prompts.py --project . --ledger <ledger> --json <scratch>/scan.json
```

Options: `--since YYYY-MM-DD` to look only at sessions since the last run (the ledger's `last_run`),
`--limit N` (default 600 most recent transcripts), `--min N` to hide rare rows, `--examples N`.

It reads every transcript folder for the project, its sub-folders and worktrees, and prints two tables:

- **PROMPTED**: calls the user answered at a prompt, with yes and no counts. `why it stopped` gives the
  reason Claude Code recorded (`rule:projectSettings` means an ask rule; `bashMiss` means no rule
  matched; `too-complex` means the command could not be parsed).
- **BLOCKED**: calls refused without a prompt: `classifier` (auto mode said no;
  `auto-mode:unavailable` means the classifier was down and refused by default), `safetyCheck`,
  `hook` or `rule`.

- **AUTO_OK**: calls the classifier let through that today's settings would still send to it, most
  frequent first (`--top N`, default 40). These are the latency candidates: each row is a model round
  trip saved per call once a rule covers it.

`settings now` shows what today's settings would do with the same call: if it already says `allow`, an
earlier change fixed it and the row needs nothing. It does not know Claude Code's built-in read-only
list, so `none` on `git status` means "no rule", not "prompts". `ledger` shows an earlier decision. The script
redacts obvious secrets and long ids in examples, but treat examples as private: summarise them, do not
paste them anywhere shared.

Open the examples for every row you might change and read what the calls really did before deciding.
A signature is a guess at the part that caused the stop; check it against the full command.

### 3. Sort every row

Put each row in one of four groups.

**Free it** (add an allow entry, or remove an ask entry) when all of these hold:

- the user said yes every time, or nearly (a single no that was about timing, not the action, is fine),
  across more than one session; or the classifier blocked an action the user's rules plainly allow;
- the action stays on this machine, or in the agent's own branch, session, test environment or page;
- it can be undone, or it only creates, reads or tidies up things the agent itself made;
- it neither reads nor prints secrets;
- no project rule says it must stop.

Typical examples: stopping or cleaning the agent's own test sessions; app housekeeping (archiving
sessions, linking a PR to a session, publishing a private page); staging files; the project's own
fixed helper scripts and test, lint and build commands named exactly; read-only calls to ticket
systems, CI and cloud status; pushes, when the user has said agents push only on their word in chat
and they do not want a prompt on top.

**Speed it up** (AUTO_OK rows): add an allow rule for a call the classifier passes every time when
the same tests as "free it" hold and no `soft_deny` or `hard_deny` line limits it. Good targets, by
what the scan usually shows:

- read-only git and GitHub: `git status`, `log`, `diff`, `show`, `branch`, `grep`, `fetch`, also as
  `git -C * <sub>`; `gh pr view`, `gh pr list`, `gh pr checks`, `gh run view`, `gh run list`;
- the project's test, lint, type-check and analyse commands, each named exactly (`npm test`,
  `npx eslint *`, `npx tsc --noEmit*`, `fvm flutter test*`, `fvm flutter analyze*`), never a task
  runner wildcard;
- the project's own fixed CLIs and checker scripts by exact path (`node tools/cmx/bin/cmx.js *`,
  `python3 ~/.claude/skills/<skill>/scripts/<script>.py *`);
- local-only probes: `lsof *`, `curl -s http://localhost*`, `curl -s http://127.0.0.1*`;
- app and agent tools that only read or stay on this machine: `Agent`, `SendMessage`, browser
  `preview_start`, `preview_stop`, `preview_list`, `tabs_*`, `read_page`, `get_page_text`, `find`,
  `read_console_messages`, `read_network_requests`, simulator screenshots.

Leave to the classifier, however often it says yes: interpreter heredocs and `-c`/`-e` code
(`python3 <<EOF`, `node -e`), `docker exec`, `ssh`, browser `computer`, `navigate`, `form_input` and
`javascript_tool` (they reach any site), `git add`, `commit` and `push` while a `soft_deny` line limits
them, and anything that writes outside the project. When ad hoc interpreter code dominates the table,
the fix is a script file the agents reuse, allowed by its exact path; say which repeated snippets
deserve one.

**Narrow it** when part of an ask entry is routine and part is not. Replace the broad ask with asks for
the risky forms only, so the routine forms fall through to an allow entry. Example: `agent-test host *`
became asks for `host add`, `remove`, `bootstrap` and `unsync`, freeing `host list`, `dev` and `sync`.
Check that the narrower patterns still catch every risky spelling (a flag written first, `-C <dir>`,
short and long flags: `git push -f origin x` is not matched by `git push * -f*`).

**Keep it** when any of these hold, however often the user said yes:

- it writes to a shared or production database, or any database the project marks as needing a chat
  instruction (a dev-write server that prompts on every call stays that way);
- it touches production, triggers or cancels a pipeline, build, deploy or store release, merges a PR,
  sends a message, posts a comment or changes a ticket;
- it destroys work git cannot bring back: force push, deleting a remote branch, `reset --hard`,
  `restore`, `checkout --`, `clean`, broad `rm`;
- it reads, prints or changes secrets, keys, credential files or cloud secret stores (including cloud
  `describe` or `list` calls that print environment variables);
- it runs arbitrary code: a wildcard on an interpreter, a shell, a package runner or a task runner
  (`python3 *`, `node *`, `bash *`, `npx *`, `npm run *`, `make *`, `docker exec *`, `ssh *`,
  `gh api *`). Exact, named commands are fine; wildcards are not;
- it drives a browser on sites other than the project's local or test hosts, or types into forms;
- it changes permission settings, hooks, the sandbox or the permission mode;
- the user said no more than once, or the yes/no pattern shows a real case-by-case decision.

**Teach the classifier** when it blocks or slows something inside the circle of trust that no rule can
express: a dev or staging host, a test-login file, a local port, a worker machine. Propose one plain
sentence for `autoMode.environment` (what the place is and that it is safe for testing) or
`autoMode.allow` (the action that is fine there), naming hosts and files exactly. Never widen trust to
production, live payment or messaging services, or anything a `hard_deny` line names.

**Not a settings problem**: safety checks and hooks (report them; they are working as intended or need
their own fix), commands too complex to parse (suggest a script file), classifier blocks that were
right (the user had not asked), and stops caused by the agent working in the wrong place (writing
outside the project, reading another project's files). Say what would fix each, briefly.

Also check the rules already in place: list any existing allow rule that covers an action a
`soft_deny` or `hard_deny` line limits, so the user can choose which one should win.

### 4. Propose, then wait for one go-ahead

Changing permission settings widens what agents can do without the user, so the user approves the list
first. Show one table:

| Change | Where | Evidence | Why it is safe | What still stops |

Group by change, most stops removed first, then the speed-ups by classifier calls saved, then the
auto-mode sentences. Under it, list the kept rows and the not-a-settings-problem
rows with one line each, so the user can overrule. Ask once for the whole list; the user may strike
rows. Do not apply anything before the answer.

### 5. Apply

- Edit the source settings file the project uses (usually `<project>/.claude/settings.json`; never a
  generated copy). Add allow entries; remove or narrow ask entries. **Never** remove a deny entry, a
  hook, a sandbox restriction, or a server-level ask that the project's rules require, and never turn
  on a bypass or skip-permissions mode.
- Put tool-level entries that every project shares (session and PR housekeeping, `Artifact`) in each
  project's settings as found, not in the user's global settings, unless the user asks for global.
- Auto-mode sentences go in the `autoMode` block of `~/.claude/settings.json`, next to the user's
  existing ones, keeping `"$defaults"` first in each list. Edit only the sentences the user approved.
  When a freed action contradicts a `soft_deny` line the user agreed to change, update that line in
  the same run.
- Run the generator if the project has one, so OpenCode and any repo copies follow.
- Update tests that pin the rules: move freed commands from the must-ask list to the must-not-ask list,
  and add a must-ask case for every risky form a narrowed rule must still catch.
- Update the docs that describe the rules (an enforcement table, a sandbox explainer) so they say how
  each changed rule is now enforced, for example "judgment only, by the user's choice on <date>".
- Settings files may be write-protected by the sandbox; edit them with the file-edit tool and run a
  generator outside the sandbox only when the project says so.

### 6. Record the ledger

Keep one JSON file between runs: `<project>/tmp/skills/loosen-permissions/ledger.json` when the project
has a gitignored `tmp/`; otherwise ask the user once where to keep it.

```json
{
  "last_run": "2026-11-29",
  "decisions": {
    "agent-test stop": {"decision": "freed", "date": "2026-11-29", "change": "removed ask Bash(agent-test stop * --discard*)", "evidence": "41 yes, 0 no, 18 sessions"},
    "mcp__mongodb-dev-write__update-many": {"decision": "kept", "date": "2026-11-29", "reason": "project rule: dev writes ask every time"}
  }
}
```

Keys are the scan's signatures. A row the ledger already holds as `kept` is proposed again only with
new evidence (more stops since that date, or a changed project rule), and you say what is new.

### 7. Verify and report

- Run the project's settings tests, the generator's check mode and any OpenCode load check it has.
- Re-run the scan: freed rows should show `allow` (or no ask) under `settings now`.
- Report: what is now free and where (Claude, OpenCode, which projects), what still stops and why,
  anything the user must do (restart Claude and OpenCode to load the settings), and how to undo it
  (revert the settings commit and re-run the generator).
- Commit only when the user asks or the project's rules allow it, and only the files this run changed.

## Notes

- Sessions are read from `~/.claude/projects/<sanitised path>*`. Sessions started inside a repo of a
  workspace are included when the repo sits inside the workspace folder; sessions in a worktree outside
  it are not (pass `--project` for each place if needed).
- A run on a fresh project with little history finds little. Run it again after a week or two of work.
- The built-in `/fewer-permission-prompts` only adds read-only allow entries. This skill goes further:
  it removes and narrows ask entries, frees reversible write actions, and keeps OpenCode in step.

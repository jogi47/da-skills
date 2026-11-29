---
name: loosen-permissions
description: Give agents more room and more speed in one project or workspace, without side effects. Reads the project's past Claude Code sessions and finds every place an agent stopped for permission (a prompt the user answered, or a call the auto-mode classifier, a hook or a safety check refused) and every call that waited on an auto-mode classifier check it always passes. Sorts each into free it, speed it up, narrow it, teach the classifier, keep it or not a settings problem, checks the proposals and the rules already in place against the project's own rules and the user's auto-mode trust settings (environment, allow, soft_deny, hard_deny), and after one go-ahead rewrites the project's Claude permission settings, the OpenCode rules made from them and, where a rule cannot express it, the auto-mode trust text, with tests, docs and a ledger so the next run only looks at what is new. Run it periodically, from the project folder.
disable-model-invocation: true
---

# Loosen permissions

Every stop for permission costs the user a click and costs the agent its flow. Most stops are for
things the user approves every time. In auto mode there is a second, quieter cost: every call that no
rule allows waits for a classifier model call before it runs, tens of thousands of times a month,
even when the answer is always yes. This skill finds both in the project's own history and removes the
ones that can go without risk, so agents work more on their own, and faster, with each run.

The aim is the most freedom with no side effects. A stop stays when the action reaches other people or
shared systems, cannot be undone, touches secrets or production, or when the user's answers show they
really decide case by case. Everything else is a candidate.

Run it from the project or workspace root. It works for any project; nothing here is specific to one.

## How permissions work (read before proposing anything)

**Claude Code rules**

- Rules live in `permissions.allow`, `ask` and `deny` of `~/.claude/settings.json` (user),
  `<project>/.claude/settings.json` (shared) and `<project>/.claude/settings.local.json` (personal).
  **deny beats ask beats allow**, across all files. An allow entry can never override an ask entry; to
  free something an ask entry covers, remove or narrow that ask entry.
- `Bash(cmd *)` matches by glob: `*` matches anything, spaces included, and `Bash(x:*)` means
  `Bash(x *)`. `Bash(npm test)` matches only exactly `npm test`, not `npm test 2>&1`.
- A compound command (`a && b | c`) is allowed only when every part is allowed. A leading `VAR=x`
  (`CI=true npm test`, `PATH=… npx vitest`) or `timeout 60` is part of the text a rule must match, so
  it defeats a rule written for the bare command. A command too complex to parse always asks
  (`bashMiss:too-complex`); the fix there is a script file or a simpler command, not a rule.
- Tools are matched by name: `Artifact`, `Agent`, `mcp__server__tool`, `mcp__server__*`, or
  `mcp__server` for every tool of that server. A tool rule cannot be limited to one action or one
  argument: allowing `Artifact` allows `delete`, and allowing a browser or simulator tool allows every
  site or app it can reach.
- With the sandbox on and `autoAllowBashIfSandboxed`, sandboxed commands skip the prompt in the
  default mode. Commands in `sandbox.excludedCommands` and calls with `dangerouslyDisableSandbox` go
  through the rules, which is where most Bash prompts come from.
- Safety checks (paths under `~/.claude`, settings files, some shell constructs) and hooks cannot be
  turned off by an allow rule. Report them; do not try to get around them.

**Auto mode**

- In auto mode every call no allow rule matches goes to a classifier model, which reads the chat and
  decides. That adds a model round trip to each call. It happens even for sandboxed commands and for
  commands Claude Code treats as read-only in other modes (`cat`, `rg`, `git status`): the scan shows
  tens of thousands of them. **In auto mode, allow rules for safe read-only commands are worth
  adding**, even though the default mode would not prompt for them.
- The classifier is steered by the `autoMode` block of the user's `~/.claude/settings.json`: plain
  sentences in `environment` (the circle of trust: which hosts, environments, files and accounts are
  test or local and may be used freely), `allow` (actions the classifier should let through),
  `soft_deny` (refuse unless the user asked in chat) and `hard_deny` (never). Each list starts with
  `"$defaults"`, which keeps the built-in rules; never remove it.
- **An allow rule is decided before the classifier, so the classifier, and every `soft_deny` and
  `hard_deny` sentence, is never consulted for a call the rule covers.** An allow rule on `cat *` lets
  an agent print a credential file a `hard_deny` line protects, unless a hook or a `Read` deny entry
  blocks it.
- Some trust cannot be written as a permission rule: a browser or MCP tool cannot be scoped to a host,
  and the classifier is the only thing that tells a local test page from a live site. For those, the
  fix for repeated wrong blocks is a clearer `environment` or `allow` sentence, not an allow rule.
- `classifier:auto-mode:unavailable` has two causes, and the scan's `cd gap` column separates them.
  Most often the call started with `cd` and the shell had moved since the classifier reviewed it
  ("reviewed this call without its leading cd"); that is not a judgment, and the fix is no leading `cd`
  (use `git -C`, absolute paths) or a rule for the command. Otherwise the classifier gave no verdict and
  the call should simply be retried. Allow rules keep routine work going through both.
- The classifier's refusal category (`destructive_or_unwanted_actions`, `credential_materialization`,
  `production_reads`, `unauthorized_access`, `unsanctioned_communication`, `undermining_oversight`)
  shows in the BLOCKED table. A block in those categories is usually right.

**OpenCode**

- OpenCode allows every tool by default. It stops only where its `permission` config says `ask` or
  `deny` (in `opencode.json`, the project's or `~/.config/opencode/opencode.json`). So freeing an
  action in OpenCode means removing or narrowing an `ask`; allow entries change nothing there.
- Some projects generate `opencode.json` from Claude's settings. Look for a sync or generator script
  (for example `scripts/agent-policy/sync.py`) named in the project's CLAUDE.md or README. Then edit
  Claude's settings only and run the generator. Never hand-edit a generated file.
- `opencode.json` and `.mcp.json` often hold credentials and may be blocked from reading. Do not read,
  print or paste them. Read the generator's source or its tests to learn what it writes.
- Claude transcripts are the only history this skill reads. OpenCode sessions are not scanned.

## Steps

### 1. Learn the project's rules

Read, before anything else:

- the project's `CLAUDE.md` (and each repo's `CLAUDE.local.md` if it has repos inside), especially any
  "ask every time", "never" or "non-negotiable" list;
- every settings file listed above, and the project's sandbox settings;
- the `autoMode` block of `~/.claude/settings.json`: the trusted hosts in `environment` and every
  `soft_deny` and `hard_deny` line. Print only that block, never the whole file;
- how the settings are kept: a generator, copies in sub-repos, and the tests that pin which commands
  must ask or must not (search for `test_settings`, `test-settings`, `MUST_ASK`, `CASES`), and the docs
  that describe the rules (an enforcement table, a sandbox explainer). Note each one; step 5 updates
  all of them;
- which hooks guard reads and deletes (an `.env` guard, a dangerous-git guard) and exactly which files
  and commands they cover;
- the ledger from the last run, if there is one (step 6 says where; a first run has none).

### 2. Scan the history

```sh
S=<this-skill>/scripts/scan_prompts.py
python3 $S --project . --ledger <ledger> --dump <scratch>/calls.jsonl > <scratch>/scan.md
```

A full scan reads every transcript and takes about half a minute on a busy project. `--dump` saves the
parsed calls; after that, use `--load <scratch>/calls.jsonl` for every further look. Other options:
`--since YYYY-MM-DD` (calls since the ledger's `last_run`), `--min N` (hide rare PROMPTED and BLOCKED
rows), `--top N` (AUTO_OK rows), `--examples N`, `--any-cwd` (also count calls made outside the
project folder; off by default so other projects and skill-authoring sessions do not leak in).

The report has three tables and a list:

- **PROMPTED**: calls the user answered at a prompt, with yes and no counts.
- **BLOCKED**: calls refused without a prompt, with the classifier's category or the rule, hook or
  safety check, and the `cd gap` count.
- **AUTO_OK**: calls the classifier passed that today's settings would still send to it, sorted by
  `sole`.
- **Inline code repeated most**: the interpreter snippets agents retype, candidates for a script file.

Columns: `n` counts calls whose stop or classifier check the signature took part in; **`sole` counts
calls where that signature was the only part not covered, which is what one rule on it would free.
Rank by `sole`.** `settings now` gives today's verdict: `allow` (fixed), `ask`/`deny` (a rule still
stops it), `builtin` (plain reads and shell plumbing only, which auto mode still classifies) or `none`.
`status` shows `fixed`, the ledger decision, and `stop rule gone n`: the call was stopped by a rule that
no longer applies, so the signature is a guess from today's rules. Do not propose anything from such a
row without reading its calls. `[unsandboxed a/b]` counts the calls that ran outside the sandbox.

Before proposing a rule, drill down: `python3 $S --load <scratch>/calls.jsonl --sig '<signature>'`
lists every form the command took, how often, today's verdict and whether it was the sole blocker.
Write the rule to cover the forms that matter (`npm test*` rather than `npm test`, a separate rule for a
`CI=true` prefix), or tell agents to drop the prefix.

Examples are redacted for obvious secrets but can still hold credentials or personal data (a script
that prints a password field). Summarise them; never paste them into the proposal, a doc or a commit.

### 3. Sort every row

Check in this order; the first match decides.

1. **Project rule says stop**: anything the project's rules say must ask, must not happen, or needs the
   user's word in chat stays a stop, however often the user said yes, unless the user changes that rule
   in this conversation. (Every dev-database write and every `rm` in the trial was a yes; both are still
   project rules.)
2. **Keep it** when any of these hold:
   - it writes to a shared or production database, touches production, triggers or cancels a pipeline,
     build, deploy or store release, merges a PR, sends a message, posts a comment or changes a ticket;
   - it destroys work git cannot bring back: force push, deleting a remote branch, `reset --hard`,
     `restore`, `checkout --`, `clean`, broad `rm`, `find … -delete` or `-exec rm`;
   - it reads, prints or changes secrets, keys, credential files or cloud secret stores (including cloud
     `describe` or `list` calls that print environment variables);
   - it runs arbitrary code: a wildcard on an interpreter, a shell, a package or task runner, `awk`,
     `docker exec` into an unnamed container, `ssh`, `gh api *`, `az devops invoke`;
   - it drives a browser or simulator that can reach anything other than local or test hosts
     (`computer`, `navigate`, `form_input`, `javascript_tool`, `preview_start` with a `url`, simulator
     `control`), since a tool rule cannot be limited to safe uses;
   - it changes permission settings, hooks, the sandbox or the permission mode;
   - the user said no more than once, or the pattern shows a real case-by-case decision.
3. **Free it** (add an allow entry, or remove an ask entry) when all of these hold:
   - the user said yes every time, or nearly (one no about timing, not the action, is fine), across
     more than one session; or the classifier blocked an action the project's rules plainly allow;
   - it stays on this machine, or in the agent's own branch, session, test environment or page;
   - it can be undone, or only creates, reads or tidies things the agent itself made;
   - it neither reads nor prints secrets;
   - no `soft_deny` or `hard_deny` line limits it, or the user agrees to change that line in the same
     change (step 5).
4. **Speed it up** (AUTO_OK rows, by `sole`): an allow rule for a call the classifier always passes,
   under the same tests as "free it". Usual targets:
   - read-only git and GitHub: `git status*`, `log*`, `diff*`, `show*`, `grep*`, `fetch *`, branch
     listing forms only (`git branch --show-current`, `-a*`, `-r*`, `-vv*`, `--list*`, since `branch`
     also creates and deletes), the same as `git -C * <sub>*`; `gh pr view *`, `list *`, `checks *`,
     `diff *`, `gh run view *`, `list *`;
   - the project's test, lint, type-check and analyse commands with a trailing `*`, named exactly
     (`npm test*`, `npx eslint *`, `npx tsc --noEmit*`, `fvm flutter test*`, `fvm flutter analyze*`),
     never a task-runner wildcard such as `npm run *`; a named script (`npm run cmx *`) is fine when it
     is the same tool as an already-allowed command;
   - the project's own fixed CLIs and checker scripts by exact path;
   - `docker exec <exact local container> <exact client> *` (for example a local database shell) when
     the project's rules call that local database the agents' playground;
   - plain reads (`ls *`, `wc *`, `rg *`, `grep *`, `head *`, `tail *`, `sed -n *`, `cat *`) **only
     when** a hook or `Read`/`Bash` deny entries already block every credential and env file the
     `hard_deny` lines protect. List the files the hook misses; propose extending the hook first, and
     free only `ls *` and `wc *` until then;
   - local or session-only tools: `Agent`, `SendMessage`, browser `preview_stop`, `preview_list`,
     `preview_logs`, `tabs_context`, `read_page`, `get_page_text`, `find`, `read_console_messages`,
     `read_network_requests`.
   For interpreter code (`python3 -`, `python3 -c`, `node -e`) use the repeated-inline-code list:
   propose a script file for each snippet that recurs, allowed by its exact path, and note which ones
   read secrets (those stay with the classifier). Snippets shaped like `p='<file>'; s=open(p).read()`
   followed by a replace are agents editing files through an interpreter instead of the file-edit
   tool. That is an instruction problem, not a permission one: propose a line in the user's or
   project's agent rules ("edit files with the edit tool, never with python string replaces"), since
   each such call costs a classifier check that an edit-tool call does not.
5. **Narrow it** when part of an ask entry is routine and part is not: replace the broad ask with asks
   for the risky forms only. Check the narrow patterns catch every risky spelling (flag first or last,
   `-C <dir>`, short and long flags: `git push -f origin x` is not matched by `git push * -f*`). When an
   ask cannot be split by glob (`rm *` mixes the agent's own scratch files with real deletions), do not
   loosen it: fix the source (`python3 -B` so no `__pycache__` needs deleting, a cleanup helper the
   project allows) or accept the prompt.
6. **Teach the classifier** when it blocks or slows something inside the circle of trust that no rule
   can express: a dev or staging host, a test-login file, local ports, agent test sessions on
   `*.localhost` with random ports, a worker machine. Propose one plain sentence for
   `autoMode.environment` or `autoMode.allow`, naming hosts, ports and files exactly. Never widen trust
   to production, live payment or messaging services, or anything a `hard_deny` line names. Only
   propose it with evidence (repeated blocks or tens of browser calls on those hosts), and say how
   thin the evidence is.
7. **Not a settings problem**: safety checks and hooks, cd-gap blocks (no leading `cd`), commands too
   complex to parse (script file), and blocks that were right (the user had not asked, a secret was
   about to be printed, a destructive command). Say what would fix each, briefly.

**Audit what is already allowed.** Every run, also list existing rules that are broader than they
look, with a narrower replacement:

- allow rules that cover an action a `soft_deny` or `hard_deny` line limits (for example `git push *`
  and `git add *` against "never add, commit or push unless the user asked in chat"), or an action the
  project's rules list as ask-every-time;
- allow rules that hide deletes or code execution: `find *` (allows `-delete`, `-exec`), `awk *`
  (`system()`), `npm install*` (lifecycle scripts), `mkdir *`, `curl *localhost*` (matches any URL
  with the word in it; prefer `curl -s http://localhost:*` forms);
- read rules (`cat *` and friends) in a project with no hook or deny entry protecting its credential
  files;
- deny entries that block more than intended (`Bash(rm -rf /*)` also matches every absolute path).
  The skill never removes a deny entry; tell the user;
- ask lists missing a spelling the other project has (`git -C * reset --hard*`, `git -C * clean -*`);
- redundant entries under a wildcard.

### 4. Propose, then wait for one go-ahead

Changing permission settings widens what agents can do without the user, so the user approves the list
first. Show one table per project:

| Change | Where | Evidence (n, sole, yes/no) | Why it is safe | What still stops |

Order: stops removed, then speed-ups by `sole`, then classifier sentences, then audit fixes. Mark any
row that needs the user's own call (a project rule to change, a tool rule that cannot be scoped, a
`soft_deny` line to rewrite) as "needs your call" and say what each choice gets and costs. Under the
table, list kept rows and not-a-settings-problem rows one line each, so the user can overrule. Ask once
for the whole list; the user may strike rows. Apply nothing before the answer.

### 5. Apply

- Edit the source settings file the project uses (usually `<project>/.claude/settings.json`; never a
  generated copy). Add allow entries; remove or narrow ask entries. **Never** remove a deny entry, a
  hook, a sandbox restriction, or an ask the project's rules require, and never turn on a bypass or
  skip-permissions mode.
- When a freed action is one a `soft_deny` line or a project rule describes, update that sentence and
  the project's enforcement table **in the same change**, so the written rule says how it is enforced
  now (for example "judgment only, by the user's choice on <date>"). A rule whose text still claims the
  classifier enforces it is a trap for the next reader.
- Auto-mode sentences go in the `autoMode` block of `~/.claude/settings.json`, next to the user's
  existing ones, keeping `"$defaults"` first in each list. Edit only what the user approved.
- Tool rules shared by every project (session and PR housekeeping) go in each project's settings, not
  the user's global settings, unless the user asks for global.
- Run the generator if the project has one, so OpenCode and any repo copies follow.
- Update the tests found in step 1: freed commands move to the must-not-ask list, and every risky
  spelling a narrowed rule must still catch gets a must-ask case.
- Settings files may be write-protected by the sandbox; edit them with the file-edit tool, and run a
  generator outside the sandbox only when the project says so.

### 6. Record the ledger

Keep one JSON file between runs: `<project>/tmp/skills/loosen-permissions/ledger.json` when the project
has a gitignored `tmp/`; otherwise ask the user once where to keep it. The scan accepts a path that does
not exist yet.

```json
{
  "last_run": "2026-11-29",
  "decisions": {
    "agent-test stop": {"decision": "freed", "date": "2026-11-29", "change": "removed ask Bash(agent-test stop * --discard*)", "evidence": "41 yes, 0 no, 18 sessions"},
    "mcp__mongodb-dev-write__update-many": {"decision": "kept", "date": "2026-11-29", "reason": "project rule: dev writes ask every time"}
  }
}
```

Keys are the scan's signatures. A row the ledger holds as `kept` is proposed again only with new
evidence (more stops since that date, or a changed project rule), and you say what is new.

### 7. Verify and report

- Run the project's settings tests, the generator's check mode and any OpenCode load check it has.
- Re-run the scan with `--load` on the saved calls: every freed row should now show `fixed` or a
  smaller `sole`. If `sole` did not fall, the rule does not match the forms agents use (a prefix, a
  redirect, a missing `*`); fix the rule, not the report.
- Report: what is now free and where (Claude, OpenCode, auto-mode text, which projects), what still
  stops and why, anything the user must do (restart Claude and OpenCode to load the settings), and how
  to undo it (revert the settings change and re-run the generator).
- Commit only when the user asks or the project's rules allow it, and only the files this run changed.

## Notes

- Sessions are read from `~/.claude/projects/<sanitised path>*`, and only calls whose working folder is
  inside the project are counted. Run once per project; a workspace with repos inside counts them.
- The scan's rule matching is an approximation of Claude Code's (globs on each part of a command). The
  re-scan in step 7 is the real check.
- A run on a fresh project with little history finds little. Run it again after a week or two of work.
- The built-in `/fewer-permission-prompts` only adds read-only allow entries for the default mode. This
  skill also removes and narrows ask entries, cuts auto-mode classifier calls, audits existing rules,
  and keeps OpenCode and the auto-mode text in step.

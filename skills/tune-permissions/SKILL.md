---
name: tune-permissions
description: Tune what agents may run in one project or workspace, in both directions, from the project's own history. Reads past Claude Code sessions and finds where agents stopped for permission or waited on an auto-mode classifier check they always pass (to loosen and speed up), and where they did something risky that got through, were rightly blocked, were refused by the user or were corrected in chat (to tighten). Proposes allow rules, narrower or removed rules, deterministic hooks that are replayed against the project's history before they ship, and auto-mode sentences, checked against the project's rules and the user's auto-mode trust settings. After one go-ahead it updates the Claude settings, hooks, the OpenCode rules made from them, tests, docs and a ledger so the next run only looks at what is new. Run it periodically, from the project folder. For mistakes in how agents write code, use correct or trap-hunt instead.
disable-model-invocation: true
---

# Tune permissions

Agents work best with wide freedom inside firm, deterministic edges. This skill tunes both from what
the project's own history shows:

- **Loosen and speed up.** Every stop for permission costs the user a click. In auto mode every call
  no rule allows also waits for a classifier model call, tens of thousands of times a month, even when
  the answer is always yes. Remove the stops and checks that protect nothing.
- **Tighten.** Some calls got through that should not have: a secret printed, a repo deleted, settings
  edited by shell, files rewritten through an interpreter against the user's rules. Some were caught
  only by the classifier's judgment, which can be wrong or unavailable. Where a rule or a small hook can
  decide deterministically, it should.

The two halves are one decision. **Freedom that removes the classifier's look at something risky needs
a deterministic guard for the risky form first**: allow `cat *` only once a hook blocks credential
files; allow `git push` only while force pushes still ask. Every run weighs both.

The aim is the most freedom with no side effects. Run it from the project or workspace root. It works
for any project. Mistakes in what code agents write (wrong patterns, drifted copies, misleading names)
belong to the `correct` and `trap-hunt` skills; this skill is about what agents may run and how that
is checked.

## How permissions work (read before proposing anything)

**Claude Code rules**

- Rules live in `permissions.allow`, `ask` and `deny` of `~/.claude/settings.json` (user),
  `<project>/.claude/settings.json` (shared) and `<project>/.claude/settings.local.json` (personal).
  **deny beats ask beats allow**, across all files. An allow entry can never override an ask entry; to
  free something an ask entry covers, remove or narrow that ask entry.
- `Bash(cmd *)` matches by glob: `*` matches anything, spaces included, and `Bash(x:*)` means
  `Bash(x *)`. So `*` can swallow a whole second command: `Bash(timeout * fvm flutter test*)` also
  matches `timeout 5 bash -c "…" fvm flutter test`, `Bash(git -C * add *)` also matches
  `git -C repo worktree add`, and `Bash(git reflog*)` also matches `git reflog expire`. Read every
  proposed glob for what else it matches. `Bash(npm test)` matches only exactly `npm test`.
- A compound command (`a && b | c`) is allowed only when every part is allowed. A leading `VAR=x` or
  `timeout 60` is part of the text a rule must match. A command too complex to parse always asks
  (`bashMiss:too-complex`); the fix there is a script file or a simpler command.
- Tools are matched by name: `Artifact`, `Agent`, `mcp__server__tool`, `mcp__server__*`, or
  `mcp__server`. A tool rule cannot be limited to one action or argument: allowing `Artifact` allows
  `delete`, and allowing a browser or simulator tool allows every site or app it can reach.
- With the sandbox on and `autoAllowBashIfSandboxed`, sandboxed commands skip the prompt in the
  default mode. Commands in `sandbox.excludedCommands` and calls with `dangerouslyDisableSandbox` go
  through the rules.
- Safety checks (paths under `~/.claude`, settings files, some shell constructs) cannot be turned off
  by a rule. Report them; do not try to get around them.

**Auto mode**

- In auto mode every call no allow rule matches goes to a classifier model, which reads the chat and
  decides. That adds a model round trip, even for sandboxed and read-only commands (`cat`, `rg`,
  `git status`). **In auto mode, allow rules for safe read-only commands are worth adding.**
- The classifier is steered by the `autoMode` block of `~/.claude/settings.json`: plain sentences in
  `environment` (the circle of trust: hosts, environments, files and accounts that are test or local),
  `allow`, `soft_deny` (refuse unless the user asked in chat) and `hard_deny` (never). Each list starts
  with `"$defaults"`; never remove it.
- **An allow rule is decided before the classifier, so the classifier, and every `soft_deny` and
  `hard_deny` sentence, is never consulted for a call the rule covers.** Only a hook or a deny entry
  still applies.
- The classifier is a judgment, not a guarantee: it passes most risky calls it sees (the RISKY table
  shows how many), it can be unavailable, and it refuses when a call starts with `cd` and the shell has
  moved (`cd gap`). A hard rule that matters should not rest on it alone.
- Its refusal categories (`destructive_or_unwanted_actions`, `credential_materialization`,
  `production_reads`, `unauthorized_access`, `unsanctioned_communication`, `undermining_oversight`)
  show in the BLOCKED table. A block in those categories is usually right, and a repeated one is a
  candidate for a deterministic hook.

**Hooks**

- A `PreToolUse` hook is a command Claude Code runs before a matching tool call. It reads JSON on stdin
  (`tool_name`, `tool_input`, `cwd`, `session_id`) and decides: exit 0 lets the call go on to the
  rules; exit 2 blocks it and shows stderr to the agent; or it prints
  `{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny" | "ask",
  "permissionDecisionReason": "…"}}`. A hook runs before the allow rules, so it still guards calls an
  allow rule covers. Any other exit code is an error and the call proceeds, unless the hook entry asks
  for blocking on failure (check what the project's settings already use, for example
  `"onFailure": "block"`).
- Hooks are registered under `hooks.PreToolUse` in a settings file, with a `matcher` on tool names
  (`"Bash|Read|Grep"`, `"mcp__.*"`). Project hooks live in `<project>/.claude/hooks/` and are
  registered in the project's settings; machine-wide ones live in `~/.claude/hooks/` and the user's
  settings.
- OpenCode runs no Claude hooks. A hook that matters there needs a port (an OpenCode plugin that calls
  the same script, as some projects already do for an `.env` guard) or an `ask`/`deny` rule; otherwise
  record the gap.

**OpenCode**

- OpenCode allows every tool by default and stops only where its `permission` config says `ask` or
  `deny`. Allow entries change nothing there; removing an ask frees it, adding an ask or deny restricts
  it.
- Some projects generate `opencode.json` from Claude's settings (look for a sync script named in the
  project's CLAUDE.md or README, for example `scripts/agent-policy/sync.py`). Then edit Claude's
  settings only and run the generator. Never hand-edit a generated file.
- `opencode.json` and `.mcp.json` often hold credentials. Do not read, print or paste them.

## Steps

### 1. Learn the project's rules

Read, before anything else:

- the project's `CLAUDE.md` (and each repo's `CLAUDE.local.md`), especially "ask every time", "never"
  and "non-negotiable" lists, and what it says agents may freely do (local data, scratch folders);
- every settings file listed above, and the project's sandbox settings;
- the `autoMode` block of `~/.claude/settings.json` (print only that block);
- every hook the settings register (project and user), and for each one exactly which tools, commands
  and files it covers, what it misses, and whether it strips heredoc bodies and quoted text before
  matching (a guard that does not will refuse a script that merely mentions a protected name);
- the sandbox's `filesystem` read-deny list, if there is a sandbox: it guards sandboxed commands only,
  so every command in `excludedCommands` or run with `dangerouslyDisableSandbox` bypasses it;
- the project's own secret files, the files its rules let agents read (local test logins, fixtures),
  and its production hosts and resource names (from its CLAUDE.md and environment docs). Write them into
  the ledger's `config` (step 8) so every scan uses them;
- how the settings are kept: a generator, copies in sub-repos, the tests that pin which commands must
  ask or must not (search for `test_settings`, `test-settings`, `MUST_ASK`, `CASES`) and any hook tests,
  and the docs that describe the rules (an enforcement table, a sandbox explainer);
- the ledger from the last run (step 8 says where; a first run has none).

### 2. Scan the history

```sh
S=<this-skill>/scripts/scan_prompts.py
python3 $S --project . --ledger <ledger> --dump <scratch>/calls.jsonl > <scratch>/scan.md
```

A full scan reads every transcript (about a minute on a busy project). `--dump` saves every parsed call;
use `--load <scratch>/calls.jsonl` for every further look (still 10 to 30 seconds each on a busy
project). Other options: `--since YYYY-MM-DD` (since the ledger's `last_run`), `--min N`, `--top N`,
`--examples N`, `--corrections N`, `--any-cwd` (also count calls made outside the project folder; off by
default), and `--secret-files`, `--legit`, `--prod-hosts` (regexes; the ledger's `config` supplies them
when it has them). Without `--prod-hosts` or a config, production hosts come from the user's `hard_deny`
lines, which may name only another project's hosts: then `prod-host` shows nothing for this one.

The report has two parts.

**Loosen and speed up**

- **PROMPTED**: calls the user answered at a prompt, with yes and no counts.
- **BLOCKED**: calls refused without a prompt, with the classifier's category or the rule, hook or
  safety check, and the `cd gap` count.
- **AUTO_OK**: calls the classifier passed that today's settings would still send to it, sorted by
  `sole`.
- **Inline code repeated most**: interpreter snippets agents retype.

`n` counts calls the signature took part in; **`sole` counts calls where that signature was the only
part not covered: what one rule on it would free. Rank by `sole`.** `settings now` gives today's
verdict (`allow`, `ask`, `deny`, `builtin` for plain reads and plumbing that auto mode still checks,
`none`). `status` shows `fixed`, the ledger decision, and `stop rule gone n` (the call was stopped by a
rule that no longer applies; read its calls before proposing anything from it).

**Tighten**

- **RISKY**: for each risk category (`delete`, `git-destroy`, `secret-read`, `secret-print`,
  `interpreter-edit`, `settings-or-hooks`, `process-kill`, `remote-code`, `docker-destroy`, `sudo`,
  `prod-host` for hosts the `hard_deny` lines name, `secret-write`), how many calls ran and how many were
  stopped, and what let them run (`rule <entry>`, `classifier`, `mode`, `user yes`) or stopped them.
- **PAIRING**: allow rules in force that enable a risky form (`cat *` prints secrets, `git push *`
  reaches shared branches, `find *` deletes, a tool wildcard covers deletes and exports), next to every
  `PreToolUse` hook registered. Each one needs a guard or an explicit "no guard, accepted" line.
- **CORRECTIONS**: the user's own messages that read like a correction ("why did you", "you deleted",
  "I told you", "revert that"), newest first, each with its transcript path; search the file for the
  timestamp to read what happened around it.

Drill-downs and measurements, each on the saved calls:

- `--sig '<signature>'`: every form a command took, how often, today's verdict, and whether it was the
  sole blocker. Use it to write a rule that covers the forms agents really use.
- `--risk <category>`: every call in a risk category by shape and by what let it through.
- `--simulate-allow <file>`: a file of proposed allow entries (a JSON list or one per line); prints how
  many past classifier calls and prompts they would remove. Use it for every loosen proposal, so the
  user sees the real saving rather than a sum of row counts.
- `--replay-hook '<hook command>' [--replay-filter REGEX] [--replay-limit N] [--replay-since DATE]
  [--replay-json FILE]`: feeds past Bash, Read, Grep, Edit and Write calls to a hook the way Claude Code
  does (`CLAUDE_PROJECT_DIR` set, the call's own folder as working directory) and reports what it would
  block: calls stopped then too, and calls that ran then (each a catch or a false positive), grouped by
  the hook's own reason with raw samples. `--replay-json` writes every blocked call in full. Limits to
  know: it replays the newest N matches (it says so when it cuts); it runs against today's files and git
  state, so a hook that reads the checked-out branch decides as of today; shell variables cannot be
  resolved (it counts them); about 20 calls a second, so filter to the calls the hook is about; and a
  call from before an existing guard shipped counts as "ran then" unless you pass `--replay-since`.

The risk patterns are deliberately broad and the categories are evidence, not verdicts: reading a
project's own local test logins may be allowed by its rules, deleting the agent's own scratch folder is
routine, and `secret-print` is only a keyword match near print or echo. Patterns run on the command with
heredoc bodies removed (and quoted text removed for most categories), except the ones about interpreter
code, which need the code; `prod-host` needs a client command (`curl`, `psql`, `az`, `ssh` and the like)
next to the host, so docs that only mention a host do not count. Judge each against the project's rules. Examples are redacted for obvious secrets
but can still hold credentials or personal data: summarise them, never paste them anywhere.

### 3. Sort the loosen rows

Check in this order; the first match decides.

1. **Project rule says stop**: anything the project's rules say must ask, must not happen, or needs the
   user's word in chat stays a stop, however often the user said yes, unless the user changes that rule
   in this conversation.
2. **Keep it** when any of these hold:
   - it writes to a shared or production database, touches production, triggers or cancels a pipeline,
     build, deploy or release, merges a PR, sends a message, posts a comment or changes a ticket;
   - it destroys work git cannot bring back, or deletes broadly (`rm -r`, `find -delete`);
   - it reads, prints or changes secrets, keys or credential files (and no hook guards them);
   - it runs arbitrary code: a wildcard on an interpreter, a shell, a package or task runner, `awk`,
     `docker exec` into a database or shell client (which can be pointed at a remote host), `ssh`,
     `gh api *`, `az devops invoke`, or a glob whose `*` can swallow another command;
   - it drives a browser or simulator that can reach anything other than local or test hosts;
   - it changes permission settings, hooks, the sandbox or the permission mode;
   - the user said no more than once, or the pattern shows a real case-by-case decision.
3. **Free it** (allow entry, or remove an ask) when the user said yes every time across sessions, or
   the classifier blocked what the project's rules plainly allow; it stays on this machine or in the
   agent's own branch, session, test environment or page; it can be undone or only touches what the
   agent made; it neither reads nor prints secrets; and no `soft_deny` or `hard_deny` line limits it
   (or the user agrees to change that line in the same change).
4. **Speed it up** (AUTO_OK rows, by `sole`), under the same tests:
   - read-only git and GitHub (`status`, `log`, `diff`, `show`, `grep`, `fetch`, `ls-files`, `ls-tree`,
     `check-ignore`, `rev-parse`, `blame`, `reflog show` only, branch listing forms only, also as
     `git -C * <sub>`; `gh pr view/list/checks/diff`, `gh run view/list/watch`);
   - the project's test, lint, type-check and analyse commands, named exactly with a trailing `*`,
     never `npm run *`; a named script that is the same tool as an allowed command;
   - the project's fixed CLIs and checker scripts by exact path;
   - plain reads (`cat`, `head`, `tail`, `grep`, `rg`, `sed -n`, `jq`, `ls`, `wc`, bare `head` and `sort`
     at the end of pipes) **only after** a hook guards the credential files: those the `hard_deny`
     lines name, the project's own (step 1), `.mcp.json`, `opencode.json`, `~/.aws/credentials`,
     `~/.aws/sso/`, `~/.aws/cli/cache/`, private keys in `~/.ssh` (not `~/.ssh/config` or
     `~/.aws/config`, which agents read for host and profile names). Before choosing what the guard
     blocks, measure routine use of each name with `--risk secret-read` and `--sig`: a workflow that
     captures one value (`$(grep DB_URL .env | cut -d= -f2-)`) is different from printing the file, so
     block whole-file printers and the Read tool, or give agents a helper that prints only non-secret
     facts, rather than breaking the workflow. The sandbox's read-deny list does not count as the guard
     for unsandboxed commands. Until the guard ships, free only `ls *` and `wc *`;
   - local or session-only tools: `Agent`, `SendMessage`, `Monitor`, browser `preview_stop`,
     `preview_list`, `preview_logs`, `read_page`, `get_page_text`, `find`, `read_console_messages`,
     `read_network_requests`.
   Measure every proposal with `--simulate-allow`, and report that number.
5. **Narrow it** when part of an ask entry is routine and part is not: replace the broad ask with asks
   for the risky forms. Check every risky spelling (flag first or last, `-C <dir>`, short and long
   flags). When an ask cannot be split by glob (`rm *`), fix the source or accept the prompt.
6. **Teach the classifier** when it blocks or slows something inside the circle of trust that no rule
   can express (test hosts, local ports, agent test sessions on `*.localhost`, a worker machine): one
   plain `environment` or `allow` sentence, with evidence, never widening trust to production or
   anything a `hard_deny` line names.
7. **Not a settings problem**: safety checks, cd-gap blocks (no leading `cd`), commands too complex to
   parse (script file), blocks that were right.

### 4. Find what to tighten

Work through the RISKY table and the corrections, most severe category first: production and shared
systems, secrets, destroying work, settings and hooks, deletes, process and container kills, then
habits (interpreter edits).

For each category, drill down (`--risk`) and sort what you find:

- **Legitimate**: the project's rules allow it (its own scratch files, local test logins, the local
  database). Nothing to do, but note the boundary, since a hook must let these through.
- **Ran through an allow rule that is too broad**: the rule is the fault. Narrow it (exact forms, no
  swallowing `*`) or remove it; if the routine form must stay free, keep the allow and add a hook for
  the risky form.
- **Ran only because the classifier passed it**, in a category where a mistake is costly and the
  dangerous form can be recognised from the text alone (a file name, a flag, a host): propose a
  deterministic hook. If the line between fine and harmful needs the chat's context, leave it to the
  classifier and sharpen a `soft_deny` or `hard_deny` sentence instead.
- **Stopped, and rightly**: if the classifier stops the same thing again and again, a hook makes it
  certain and saves the classifier call; propose one only when the pattern is exact.
- **User said no at a prompt**: keep that ask; if the no was about one form, narrow the ask to it.
- **A correction in chat**: open the session and read what happened before and after. If it is about
  what the agent ran (pushed, deleted, edited settings, ran too many subagents) and a rule or hook can
  express it, propose one. If it is about judgment or communication, propose a line in the project's
  or user's agent rules instead. If it is about the code itself, point to `correct` or `trap-hunt`.
- **Habits against the user's rules** (files edited through `python3 -c` or heredocs when the rules
  say to use the edit tool). These can be very common, thousands of calls, so a hook would refuse a
  large share of what agents do, which the next paragraph warns against. Find the cause first: the
  agents' own system prompt may tell them to work this way (some harnesses suggest sed, heredocs or
  short scripts for edits), and a hook then fights the harness on every call. Report the volume, what
  the replay would block, and the likely cause, and make it "needs your call": the user chooses between
  a hook (agents adapt, with some friction), a stronger rule line, or leaving it.
- **A freedom that is new**: when an allow rule was added recently (pushes freed this week), history
  under the new rule is short and the RISKY table cannot justify a guard by incidents. Size the guard
  from the project's rules and from the shapes of past calls of that kind (which branches pushes went
  to, which remotes), and say that this is the basis.
- **A freedom with no guard already in force**: the PAIRING list shows allow rules that enable a risky
  form with no hook or deny entry covering it (a project that allowed `cat *` before any guard existed).
  The guard is a tighten proposal in its own right; propose it whether or not anything has gone wrong.

Remedies, from strongest to softest, and prefer the strongest that does not add prompts to routine work:

1. remove or narrow an allow rule;
2. a `deny` entry (no prompt, a fixed refusal) for an exact form that is never right;
3. a hook that denies the dangerous form with a reason that names the right path;
4. an `ask` entry, only when the user truly decides case by case (it costs a click every time);
5. an auto-mode sentence (`soft_deny`, `hard_deny`, `environment`);
6. a line in the agent rules.

Never restrict what the project's rules say agents may freely do, and never add a check that would
have blocked a large share of routine past calls: step 5's replay is the test.

### 5. Design each hook

- **Start from the template**: `references/hook_template.py` in this skill has the input handling, the
  shell splitting, a `decide(event)` function, the deny output, and a `--test` mode with must-block and
  must-pass lists. Copy it into the project and change the patterns, reason and lists.
- **Small and deterministic**: standard library only, no network, well under 100 ms. Remove heredoc
  bodies and quoted strings first (keeping quoted plain file names), then split the command the way the
  shell does (separators, `$( )`, backticks, wrappers like `env`, `sudo`, `timeout`, `VAR=x` prefixes)
  and match operands, not raw text. Otherwise the hook refuses scripts, commit messages and docs that
  only mention a protected name. Existing guards often skip this step; do not copy that.
- **Narrow match, clear reason**: block only the exact risky forms; let everything else return exit 0
  so the normal rules decide. The reason says what was blocked, why, and the right way to do the task
  ("use the edit tool", "read it with the helper that prints non-secret facts").
- **Tests first**: a must-block list (the risky forms seen in the history, and their spellings) and a
  must-pass list (the legitimate forms from step 4, routine commands, and text that only mentions a
  protected name). The template's `--test` mode runs them; wire that into the project's settings tests
  if it has a runner, so a future edit cannot silently weaken the hook.
- **A hook can also allow.** Returning `permissionDecision: "allow"` lets a call through without a
  prompt, and in auto mode it also skips the classifier. Deny and ask rules still apply over a hook's
  allow, and when several hooks decide, deny beats ask beats allow. Because the allow covers the whole
  Bash call, such a hook must check every part of a compound command, not only the part it is about
  (for example: every other part must be one the settings' allow rules already cover, and no part may
  write a file). One careful hook can replace glob allow rules whose `*` swallows too much.
- **Replay before shipping**: run it over the saved history:
  `python3 $S --load <scratch>/calls.jsonl --replay-hook '<command>' --replay-filter '<regex>'`.
  Every call it would block that ran fine before must be a real catch; any false positive goes into the
  must-pass list and the hook is fixed. Report the numbers in the proposal.
- **Where it lives**: in the project (`.claude/hooks/` plus its settings, and the generator if there is
  one) when the risk is the project's; in `~/.claude/hooks/` and the user's settings only when it is
  the same on every project and the user agrees. Note whether OpenCode needs a port.

### 6. Propose, then wait for one go-ahead

Changing permissions and hooks changes what agents can do without the user, so the user approves the
list first. Show one table per project, in two parts:

**Loosen** | Change | Where | Evidence (n, sole, yes/no, simulated saving) | Why it is safe | What still stops |

**Tighten** | Change | Where | Evidence (risky calls, how they got through, corrections) | Replay result (would block: catches, false positives) | What it costs (prompts added, if any) |

Order the loosen part by stops removed then classifier calls saved (from `--simulate-allow`); the tighten
part by severity. Then a **pairing** list: every allow rule from the PAIRING output, plus every proposed
one, with the risky form it enables and either the guard that covers it (existing or proposed) or
"no guard, accepted" with the reason. A loosen row that depends on a guard says so, and the guard ships
first. Mark rows that need the user's
own call ("needs your call": a project rule to change, a `soft_deny` line to rewrite, a tool rule that
cannot be scoped) and say what each choice gets and costs. Under the table, one line each for kept and
not-a-settings-problem rows. Ask once; the user may strike rows. Apply nothing before the answer.

### 7. Stage, then hand the user one command

The agent never edits a live settings file or hook folder itself: that would widen its own permissions.
It stages the approved change and the user applies it with one command.

```sh
T=<this-skill>/scripts/stage_settings.py
python3 $T stage --project . [--user]   # copies the live settings into tmp/skills/tune-permissions/staged/
#   edit staged/project/settings.json (and staged/user/settings.json with --user) with the file-edit tool;
#   put new hook files under staged/project/hooks/ (installed into .claude/hooks/)
python3 $T build --project .            # checks, prints the diff, writes apply.sh and an undo script
```

`build` refuses when a staged file is not valid JSON, when a live file changed after staging (restage and
redo the edits), and when the change removes a deny entry or a hook, turns the sandbox off, removes a
sandbox read or write restriction, turns on a bypass mode or drops `"$defaults"` from an auto-mode list.
`apply.sh` checks the live files are still the staged ones, backs them up, copies the staged files in,
runs the project's generator and its check mode and settings tests when they exist, and prints the undo
command. Give the user the diff `build` printed and the `bash …/apply.sh` line, then wait for them to
run it before step 9.

What goes into the staged files:

- Add, narrow or remove rules as approved, in the source settings file (never a generated copy).
  **Never** remove a deny entry, a hook, a sandbox restriction, or an ask the project's rules require,
  and never turn on a bypass or skip-permissions mode.
- Write each hook with its tests, run the tests, replay it, then register it.
- Apply guards before the freedoms that depend on them.
- When a change alters how a written rule is enforced (a `soft_deny` line, the project's enforcement
  table, a sandbox explainer), update that text in the same change.
- Auto-mode sentences go in the `autoMode` block of `~/.claude/settings.json`, keeping `"$defaults"`
  first. Edit only what the user approved.
- `apply.sh` runs the generator if the project has one, so OpenCode and repo copies follow; port or note
  hooks for OpenCode.
- Update the settings tests (they are ordinary project files, edited in place): freed commands to
  must-not-ask, restricted forms to must-ask or must-deny, and every risky spelling a narrowed rule must
  still catch. Do this before `build`, so `apply.sh` runs the updated tests.

### 8. Record the ledger

Keep one JSON file between runs: `<project>/tmp/skills/tune-permissions/ledger.json` when the project has
a gitignored `tmp/`; otherwise ask the user once where to keep it.

```json
{
  "last_run": "2026-11-29",
  "config": {
    "secret_files": "appsettings\\.[\\w.]*Local\\.json|\\.azure/",
    "legit": "local-credentials\\.json",
    "prod_hosts": "api\\.example\\.co\\.uk|rg-app-prod"
  },
  "decisions": {
    "agent-test stop": {"decision": "freed", "date": "2026-11-29", "change": "removed ask Bash(agent-test stop * --discard*)", "evidence": "41 yes, 0 no, 18 sessions"},
    "git show": {"decision": "sped-up", "date": "2026-11-29", "change": "read-only git allow rules"},
    "risk:secret-read": {"decision": "guarded", "date": "2026-11-29", "change": "env guard extended to .env and the test-logins file", "replay": "blocks 12 past calls, 0 false positives"},
    "(plain read)": {"decision": "kept", "date": "2026-11-29", "reason": "waits on the env guard extension"}
  }
}
```

`config` holds the project's own secret files, allowed files and production hosts; the scan reads it.
Record also any auto-mode sentence the user agreed to change, so the next run does not flag it again.
Keys are the scan's signatures, or `risk:<category>` for tighten decisions. A row the ledger holds as
`kept` is proposed again only with new evidence, and you say what is new.

### 9. Verify and report

- Run the project's settings tests, hook tests, the generator's check mode and any OpenCode load check.
- Re-run the scan with `--load`: freed rows show `fixed` or a smaller `sole`; each new hook, replayed,
  blocks what it should and nothing routine.
- Report what is now free, what is now guarded, and where (Claude, OpenCode, auto-mode text, hooks,
  which projects); what still stops and why; what the user must do (restart Claude and OpenCode); and
  how to undo it (the undo script `apply.sh` printed).
- Commit only when the user asks or the project's rules allow it, and only the files this run changed.

## Notes

- Only calls whose working folder is inside the project are counted. Run once per project; a
  workspace with repos inside counts them.
- The scan's rule matching approximates Claude Code's (globs on each part of a command); the re-scan
  and the replay are the real checks.
- A run on a fresh project with little history finds little. Run it again after a week or two of work.
- The built-in `/fewer-permission-prompts` only adds read-only allow entries for the default mode.

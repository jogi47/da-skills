---
name: opencode-parity
description: "Make OpenCode (as run inside T3 Code) obey the same instructions and safety rules as Claude Code in a project. Claude's own files stay the only ones a person edits; OpenCode's machine-local config is made from them. Audits every layer (instruction files at each level, CLAUDE.local.md, .claude/rules, @imports, ask and deny rules, PreToolUse hooks, MCP servers, manual and switched-off skills, Claude-only wording), writes the project's opencode.json and a plugin that runs Claude's own hooks for OpenCode, then proves it with OpenCode's config listing, a live instruction probe and a blocked-command test. For a project that already generates its OpenCode config (ClubMatch), it reports the gaps for that generator instead. Use for /opencode-parity, when a project starts being worked on from T3 with OpenCode, and after changing a project's CLAUDE files, settings, hooks, MCP servers or skills."
disable-model-invocation: true
argument-hint: "Optional: a project folder (blank = the current folder)"
---

# OpenCode parity

Claude Code is the primary agent; OpenCode, run inside T3 Code, works in the same projects. Both must
follow the same rules. OpenCode reads some Claude files by itself (every `CLAUDE.md`, the global
`~/.claude/CLAUDE.md`, the skills in `~/.claude/skills`) and ignores the rest: `CLAUDE.local.md`,
`.claude/rules`, `@imports`, `.claude/settings.json` (ask, deny and hooks), `.mcp.json` and the
`disable-model-invocation` switch. This skill finds every such gap and closes it from Claude's files.

[references/how-opencode-loads.md](references/how-opencode-loads.md) holds what OpenCode loads and how
each fact was checked. [references/projects.md](references/projects.md) holds what each known project
needs. Read both before step 2.

## Rules

- **Claude's files are the source.** Never write a rule only into OpenCode's files. If OpenCode needs a
  rule Claude lacks, add it to the Claude file first, then regenerate.
- **The generated files are machine-local:** `opencode.json` and `.opencode/` at the project root, mode
  0600, listed in `.git/info/exclude`. They hold MCP credentials: never print them, never commit them,
  never `cat` them (a project's secret guard may block it anyway). Look at them with `parity.py plan`,
  which masks every value.
- **A project that already generates `opencode.json` keeps its generator.** `write` refuses there. Turn
  each GAP into a change to that generator, under the project's own plan and commit rules.
- **Personal config is the user's.** `~/.config/opencode/` (its `opencode.json` and `plugins/`) is
  never changed without the user's word. The audit reports gaps there as PERSONAL.
- **No model choice.** The probe uses OpenCode's default model, as T3 does. Never name a model in a
  project file.
- **Wording changes are proposals.** The audit flags lines that name Claude-only tools. Propose the
  rewording ("in Claude, ..." or the OpenCode way) and apply only what the user approves, in the file the
  project edits (a rule master, not its symlink).

## Steps

The script is `~/.claude/skills/opencode-parity/scripts/parity.py` (`parity.py` below). Every
subcommand takes an optional folder and finds the project root itself: the outermost folder below the
home folder that has a `CLAUDE.md`, `.claude/settings.json` or `.mcp.json`.

1. **Audit.** `python3 parity.py audit <folder>`. Statuses:
   - GAP: Claude obeys it and OpenCode does not; `write` (or the project's generator) fixes it.
   - CHECK: needs a look (an `AGENTS.md` beside a `CLAUDE.md`, a nested `opencode.json`, wording).
   - CLAUDE-ONLY: has no OpenCode equivalent (PostToolUse hooks, the sandbox, `.claude/agents`).
   - PERSONAL: a gap in the global layer; report it, change it only on the user's word.
   Exit 1 means a GAP is open.
2. **Choose the route.** The audit names any script that already writes `opencode.json`.
   - None: go to step 3.
   - One exists: skip step 3. Map each GAP to that generator as
     [references/projects.md](references/projects.md) shows for ClubMatch, make the change there, run the
     generator and its own check, then go to step 4.
3. **Write.** `python3 parity.py plan <folder>` shows the config with values masked; read it. Then
   `python3 parity.py write <folder>`. It writes `opencode.json`, the hook bridge
   (`.opencode/claude-hooks-bridge/index.js`, only when the project has PreToolUse hooks) and
   `.opencode/opencode-parity.json` (the hash that lets a rerun replace its own file), and adds the
   exclude lines. When a hand-written `opencode.json` is already there, `write` stops: show the user its
   keys, copy it to the project's scratch folder, and pass `--replace` only on their word.
4. **Prove.** All four, and keep the output for the report:
   1. `parity.py audit` again: GAP 0.
   2. OpenCode loads the file, from the root and from one nested repository:
      `XDG_DATA_HOME=<scratch>/data XDG_STATE_HOME=<scratch>/state XDG_CACHE_HOME=<scratch>/cache opencode debug config --standalone`
      lists the root `opencode.json`.
   3. `python3 parity.py probe <folder>` runs one short OpenCode session per session folder (the root
      and each nested Git repository) and compares the instruction files it loaded with Claude's. MISSING
      must be empty. EARLY is expected (a deeper rule file loaded at the start instead of on first read).
      Explain any EXTRA. Each run costs one small model call.
   4. The hook bridge, for one PreToolUse hook: pick a harmless command that hook blocks (a read-only
      command; never a destructive one, even though the hook should stop it), run
      `node <root>/.opencode/claude-hooks-bridge/index.js <root> bash '{"command":"<command>"}'` and see
      BLOCK, then ask a live `opencode run` in the project to run it and see the hook's message come back.
5. **Report.** A short table: what now matches, what stays CLAUDE-ONLY, the PERSONAL items, the wording
   proposals. Say that OpenCode reads its config at start: in T3, open a new thread. Give the undo as plain
   text, not a runnable block: delete `opencode.json` and `.opencode/` at the root and the
   `opencode-parity` lines in `.git/info/exclude`.

Run the skill again whenever a project's CLAUDE files, settings, hooks, `.mcp.json` or skills change:
`write` is safe to repeat and rewrites only what moved.

## What does not carry over

- **Hooks other than PreToolUse** (PostToolUse, UserPromptSubmit, SessionStart, Stop): Claude only. A
  rule that matters to OpenCode as well belongs in an instruction file.
- **A hook's "ask".** A plugin cannot pause OpenCode for the user, so the bridge blocks and tells the
  agent to ask in chat. Where a hook only asks, a Claude `permissions.ask` entry works better: it becomes
  a native OpenCode ask.
- **Allow rules.** Not copied; OpenCode's own global config decides what runs without asking.
- **Other permission entries** (WebFetch, Skill, Agent), the Claude sandbox, `.claude/agents` and
  `.claude/commands`.
- **Timing of deeper rule files.** Claude loads a `CLAUDE.local.md` or `.claude/rules` file below the
  session folder on first read there; OpenCode loads it at the start (EARLY in the probe).
- **Projects outside the home folder.** There OpenCode stops looking for `CLAUDE.md` at the Git root, so
  a nested repository misses its parent's `CLAUDE.md`. Every project under `~/` is fine.

## Files

- `scripts/parity.py`: audit, plan, write and probe.
- `scripts/test_parity.py`: unit tests for the rule mapping and the bridge
  (`python3 scripts/test_parity.py`). Run them after changing either file.
- `assets/claude-hooks-bridge/index.js`: the OpenCode plugin `write` copies into a project.
- `references/how-opencode-loads.md`: what OpenCode loads, with the evidence; recheck after an OpenCode
  upgrade.
- `references/projects.md`: what each known project needs.

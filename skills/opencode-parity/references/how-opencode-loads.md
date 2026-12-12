# What OpenCode loads, next to Claude

Checked on 12 December 2026 with OpenCode v2.5.1 (`~/.opencode/bin/opencode`, the binary T3 Code runs),
on a throwaway project and in ClubMatch, Inspection Worx and ERIK. Recheck the rows marked "live" after an
OpenCode upgrade: `parity.py probe` and the bridge test in SKILL.md step 4 cover them.

| Claude layer | What OpenCode does | How it was checked |
|---|---|---|
| `~/.claude/CLAUDE.md` | Loaded, unless `~/.config/opencode/AGENTS.md` exists (it takes the first of the two) | live probe; loader code |
| `CLAUDE.md` in the session folder and every parent up to the home folder | Loaded. Outside the home folder the walk stops at the Git root | live probe (ClubMatch backend loaded the workspace `CLAUDE.md`; a fixture under `/private/tmp` did not) |
| `CLAUDE.md` deeper in the tree | Loaded when OpenCode reads a file there, as Claude does | loader code |
| `CLAUDE.local.md` | Never loaded by itself. An `instructions` entry `"CLAUDE.local.md"` loads it from the folder the session starts in (relative entries resolve from there, not from the config's folder) | live probe in ClubMatch and Inspection Worx |
| `.claude/CLAUDE.md`, `.claude/rules/**/*.md`, `@path` imports | Never loaded by themselves. Absolute paths and relative globs (`.claude/rules/**/*.md`, `*/CLAUDE.local.md`) in `instructions` work | live probe on the fixture |
| `.claude/rules` file with `paths:` front matter | Claude loads it on the first read that matches; OpenCode has no such trigger. The skill routes it: a relative entry in the root config (resolves only in a root session) and an absolute entry in the `opencode.json` of each nested repository its paths reach | live probe in Inspection Worx: backend sessions loaded only the 5 backend rules, frontend only the 4 frontend ones |
| `opencode.json` | Every one from `/` down to the session folder is merged, plus `~/.config/opencode/opencode.json`. One file at the workspace root covers every nested repository. A nested file's `instructions` are added to the root's, not swapped for them | `opencode debug config --standalone`; live probe with a nested file |
| `.claude/settings.json` ask and deny | Ignored. Converted rules go in `permissions` (`shell`, `read`, `edit`, `skill`, `<server>_*` actions) | ClubMatch has run this since 28 Nov 2026 |
| PreToolUse hooks | Ignored. A plugin with `ctx.tool.hook("execute.before", ...)` that throws blocks the call; the event carries `tool` and `input` | live: the bridge blocked a canary command and the agent saw the hook's message |
| Plugin entries in `plugins` | Must name a folder (with `index.js`); a file path is refused with "configured plugin path must be a directory". Files in `~/.config/opencode/plugins/` load by themselves | debug log |
| `.mcp.json` | Ignored. Servers go in `mcp.servers` as `{type: "local", command: [...], environment}` or `{type: "remote", url, headers}`; tool names become `<server>_<tool>` with `-` folded to `_` | ClubMatch (`opencode mcp list`) |
| Skills in `~/.claude/skills` and `.claude/skills` | Loaded. `disable-model-invocation: true` is not honoured; a `skill` rule with effect `ask` stands in for it. Claude's `skillOverrides: off` needs a `deny` rule | ClubMatch sync; binary strings |
| `OPENCODE_DISABLE_CLAUDE_CODE`, `..._PROMPT`, `..._SKILLS` | When set, OpenCode ignores the Claude files above. The audit flags them | binary strings |

## How the probe reads OpenCode's context

The probe asks OpenCode for every path after "Instructions from:" in its context. OpenCode puts that
header before each instruction file, so the answer lists the files exactly; symlinks show as their
targets (a `CLAUDE.local.md` link shows as its `repo-rules/.../rules.md` master), and the script compares
resolved paths.

---
status: draft
updated: 2026-12-12
evidence: ''
---

# Turn opencode-parity into one agent-parity skill: one audit of Claude's files, an adapter per agent tool

Read before starting: `skills/opencode-parity/SKILL.md`, its `references/how-opencode-loads.md` and
`references/projects.md`, `scripts/parity.py`, `skills/coordinator/hosts/t3.md` (section "Write every brief so
it works on any provider"), and each workspace's `CLAUDE.md` Git section.

## 1. What exists

Checked on 12 December 2026, da-skills at `9ed9209` plus uncommitted work (below), OpenCode v2.5.1, Codex CLI
0.177.3.

- **`opencode-parity`** (manual skill) makes OpenCode, as T3 Code runs it, obey Claude's rules.
  `scripts/parity.py` (844 lines) has four subcommands (`audit`, `plan`, `write`, `probe`). It reads Claude's
  layers (instruction files and `@imports`, `CLAUDE.local.md`, `.claude/rules` with `paths:`, settings ask and
  deny, PreToolUse hooks, `.mcp.json`, manual and switched-off skills) and writes a machine-local
  `opencode.json`, nested ones for path-scoped rules, and a plugin (`assets/claude-hooks-bridge/index.js`) that
  runs Claude's PreToolUse hooks. The reading and the OpenCode writing are mixed in one file: `expected()`,
  `audit()` and `write()` know both sides.
- **Uncommitted work in progress:** 286 changed lines across all five skill files (nested `opencode.json` per
  repository, the probe comparing on-read rules), from the session that applied the skill to Inspection Worx.
  It is not this plan's to change.
- **Codex is the usual T3 child** (`hosts/t3.md`), and the skill does nothing for it. What Codex uses on this
  Mac, from its files:
  - Instructions: `AGENTS.md` files from the git root down to the start folder, never below
    (`hosts/t3.md`); `~/.codex/AGENTS.md` is a symlink to `~/.claude/CLAUDE.md`; `project_doc_max_bytes` is
    set in `~/.codex/config.toml`.
  - Skills: `~/.agents/skills` (the same da-skills links as `~/.claude/skills`), `~/.codex/skills` and a
    workspace's `.agents/skills`; a workspace's `.claude/skills` is not read.
  - Hooks: `~/.codex/hooks.json` uses Claude's shape (`hooks.PreToolUse[].matcher`, `.hooks[].command`) and
    already runs the global `block-dangerous-git.sh`; `config.toml` records a trusted hash per hook.
  - Command rules: `~/.codex/rules/default.rules`, `prefix_rule(pattern=[...], decision="allow")` lines.
  - MCP servers: `[mcp_servers.<name>]` in `config.toml`, and a workspace's `.codex/config.toml`.
  - Trust: `config.toml` lists `projects.<path>.trust_level`. ClubMatch and Inspection Worx are listed; the
    ERIK workspace is not.
- **ClubMatch** generates `opencode.json` with its own `scripts/agent-policy/sync.py`, which writes no Codex
  file. `Clubmatch-webiste/AGENTS.md` is that repository's own file.
- **Stale text:** `hosts/t3.md` tells a Codex child to read "the generated `AGENTS.md` ... or
  `CLAUDE.local.md`". ClubMatch and Inspection Worx removed every `CLAUDE.local.md` on 12 December (rules now
  in `.claude/rules/` with `paths:`), and no generated `AGENTS.md` exists in their product repos.

## 2. What the change adds

One manual skill, `agent-parity`, replacing `opencode-parity`:

- **One reader** (`scripts/claude_layers.py`): everything Claude obeys in a project, as plain data (instruction
  files per session folder with when they load, permissions, hooks, MCP servers, skills and their switches).
  No knowledge of any other agent tool. Repo rules are `.claude/rules/*.md` with `paths:` in every project
  (ClubMatch and Inspection Worx moved off `CLAUDE.local.md` on 12 December; ERIK has none). The reader keeps
  reporting a stray `CLAUDE.local.md` as a CHECK, but no adapter maps it any more.
- **One adapter per agent tool** (`scripts/adapters/opencode.py`, `scripts/adapters/codex.py`), each with the same
  four functions: what it already covers (`view`), what it would write (`plan`), `write`, and its live check
  (`probe`). Each has its own reference, `references/how-<agent>-loads.md`.
- **One report:** `agent_parity.py audit [--agent opencode|codex|all]` prints, per agent tool, GAP, CHECK,
  CLAUDE-ONLY and PERSONAL, as today.
- **The Codex adapter** covers what Codex can enforce, in Claude's terms:
  - Instructions: a generated `AGENTS.md` that copies in the text of the session's Claude instruction files
    (step 1 checks whether Codex follows `@` imports), written
    only where the user's choice in section 3 allows.
  - Skills: links a workspace's `.claude/skills/<name>` into `.agents/skills/` (machine-local, excluded), and
    reports manual skills, which Codex cannot keep manual.
  - Bash ask and deny: `prefix_rule` lines (`decision="prompt"` or `"forbidden"`), for the patterns that are a
    plain command prefix; anything else is CLAUDE-ONLY.
  - PreToolUse hooks: entries in a project hook file if Codex has one (step 1 finds out), otherwise PERSONAL
    (global `~/.codex/hooks.json`, the user's word first).
  - MCP servers: the workspace `.codex/config.toml`.
  - Trust: reported as PERSONAL when the project is not trusted.
- **`hosts/t3.md`** names `.claude/rules/` in place of `CLAUDE.local.md`, and points at the Codex adapter's
  output once it exists.

Out of scope: Claude-side changes in any project; ClubMatch's generator (its gaps are reported, as today);
running `write` on any project (each is its own task, on the user's word).

## 3. Risks

- **Clashing with the work in progress.** Building on the uncommitted 286 lines, or editing beside them, mixes
  two sessions' changes. Check: start only after that session commits; step 1 confirms `git status` is clean
  for `skills/opencode-parity/`.
- **The split changes OpenCode behaviour.** Moving code out of `parity.py` could change what `write` produces.
  Check: before the split, save `plan` output (values masked) and `audit` output for Inspection Worx and ERIK;
  after it, they must be identical, and `test_parity.py` must pass unchanged.
- **A Codex fact taken from notes, not from Codex.** The hook file's scope, `prefix_rule` decisions, how
  `AGENTS.md` is found and whether project config needs trust are read from files and notes so far. Check: step
  1 proves each on a throwaway trusted project before any adapter code is written, and records the evidence in
  `how-codex-loads.md`.
- **A generated file inside a product repo.** Codex reads `AGENTS.md` only inside the git repo it runs in, so a
  Codex session started in a product repo needs one there, which goes against "nothing of the agent setup in a
  product repo". Check: the user decides (section 6, question 1) before the Codex `write` touches a product
  repo; until then it writes only at a workspace root.
- **Personal config.** `~/.codex/hooks.json`, `config.toml` trust and `~/.codex/rules` are the user's. Check:
  the adapter only reports them as PERSONAL and prints the lines; it never writes them.
- **The old name keeps being used.** Other skills and project notes name `opencode-parity`. Check:
  `rg opencode-parity` across da-skills and the three workspaces; each one changes in the same commit, and
  `skills-status.md`, the README and the user guide page follow (da-skills rule).

## 4. Skills

| Skill | Where | The rule to follow |
| --- | --- | --- |
| `codebase-design` (manual) | Step 3 | Decide the adapter interface (`view`, `plan`, `write`, `probe` over the reader's data) before moving code; the reader must not import an adapter. |
| `agent-proof-architecture` | Steps 3, 5 | Adding an agent tool is a new adapter file and a registry line, never a branch inside the reader or another adapter. |
| `tdd` (manual) | Steps 4, 5 | For each Codex mapping (rule, hook, skill, instruction), one test seen failing before the code. |
| `code-comments` | Steps 3 to 6 | No comment unless it says why; run the checker before each commit. |
| `writing-standard` (manual) | Steps 2, 6, 7 | Plain wording in SKILL.md, the references and `t3.md`; run `check_writing.py`. |
| `principle-prove-it-works` | Step 8 | Prove each adapter on a real session of that tool, not on unit tests. |

## 5. Steps

- [ ] 1. Wait for the opencode-parity session to commit; confirm `git status` is clean there. Prove the Codex facts on a throwaway trusted project under `~/` with a live `codex exec`: which `AGENTS.md` files load from a nested repo and from a workspace root, whether a project-level hook file exists and blocks, `prefix_rule` with `prompt` and `forbidden`, whether `.agents/skills` loads, whether an untrusted project loads its config. Write `references/how-codex-loads.md` with the evidence (skills: `writing-standard`)
- [ ] 2. Save the current outputs as the baseline: `audit` and masked `plan` for Inspection Worx and ERIK, and `test_parity.py` (skills: none)
- [ ] 3. Split `parity.py` into `claude_layers.py` and `adapters/opencode.py` behind the interface; `agent_parity.py` as the entry point; the baseline outputs and tests unchanged (skills: `codebase-design`, `agent-proof-architecture`, `code-comments`)
- [ ] 4. Codex adapter, read side: `view` and `audit` rows for every Claude layer, tests first (skills: `tdd`, `code-comments`)
- [ ] 5. Codex adapter, write side: `prefix_rule` file, `.agents/skills` links, workspace `AGENTS.md` and `.codex/config.toml`, exclusions and the hash file for safe reruns, tests first; product-repo `AGENTS.md` only as question 1 decides (skills: `tdd`, `agent-proof-architecture`, `code-comments`)
- [ ] 6. Rename the skill to `agent-parity`: `git mv`, both symlinks, `skills-status.md`, README, the user guide page, every `opencode-parity` mention (skills: `writing-standard`)
- [ ] 7. Update `skills/coordinator/hosts/t3.md`: `.claude/rules/` in place of `CLAUDE.local.md`, and the Codex adapter's files for rules, skills and MCP (skills: `writing-standard`)
- [ ] 8. Prove on ERIK (the user's word first, since it writes machine-local files there): `audit --agent all`, `write`, then a live OpenCode run and a live Codex run in the workspace each load the workspace rules and are refused a command a hook blocks (skills: `principle-prove-it-works`)

## 6. How it will be proved

Unit tests (`test_parity.py` and new `test_codex.py`), the baseline comparison for OpenCode, and on ERIK: the
audit at GAP 0 for both tools, a live `opencode run` and a live `codex exec` in the workspace that list the
workspace `CLAUDE.md` among their instructions and get `claude-branch-git.py`'s or `block-raw-pr.mjs`'s refusal
for a harmless blocked command.

Questions for Jigar before step 5:

1. Codex in a product repo: a generated, git-excluded `AGENTS.md` there (works when a session starts inside the
   repo), or Codex sessions always start at the workspace root (nothing in the product repo; the repo's
   path-scoped rules then load only if the workspace `AGENTS.md` inlines them all)?
2. Codex hooks and trust live in `~/.codex` (personal): may the skill write them, or only print the lines?
3. Keep `opencode-parity` as an alias name for a while, or rename outright?

## 7. Review

- **Ran:**
- **Proof:**
- **Not covered:**
- **Left open:**
- **Kept:**

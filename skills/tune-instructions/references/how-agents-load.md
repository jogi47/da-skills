# How agents load instructions

What an agent reads before its first move decides most of how it works. Text loaded on every session competes for
attention with the task; text behind a pointer costs nothing until the task needs it. Check the current behaviour of
each host against its documentation when a finding depends on it, since loaders change between releases.

## Claude Code (CLI, desktop app, cloud)

| Source | When it loads | Cost |
| --- | --- | --- |
| `~/.claude/CLAUDE.md` | every session | always |
| `CLAUDE.md` and `CLAUDE.local.md` in the start folder and every folder above it | at start | always |
| `CLAUDE.md` and `CLAUDE.local.md` in a folder below the start folder | when the agent first reads a file there | from then on |
| `@path` imports inside any of the above | with the file that imports them | same as the importer: an import is not progressive |
| Memory index (`MEMORY.md` in the project's memory folder) | every session, first 200 lines | always |
| Skill name and description (model-invocable skills only) | every session | always, so every word in a description costs on every task |
| Skill body (`SKILL.md`) | when the model or the person invokes the skill | on demand |
| Files a skill links to | when the agent opens them | on demand |
| Manual skills (`disable-model-invocation: true`) | never listed; only `/name` or a `Read` of the path | none, and invisible to the model |
| Subagent definitions | name and description listed; body becomes the subagent's prompt | small, always |
| MCP tools | tool names and schemas, or only names when tools are deferred behind tool search | can be large; deferred tools need a search before use |
| Hooks, permissions, auto-mode lists | enforced by Claude Code itself; the model never sees them as text | none in context |

Consequences:

- A git worktree contains only tracked files. Whether an agent there gets a git-ignored rules file depends on where
  that file sits: in a folder above the worktree, the folder walk still finds it; inside the main checkout's repo
  folder, beside the worktree rather than above it, it is missing. So `<workspace>/tmp/worktrees/<topic>/<repo>` loads
  the workspace `CLAUDE.md` but never a `<repo>/CLAUDE.local.md` in the main checkout. This is why ClubMatch and
  Inspection Worx keep repo rules in the workspace's `.claude/rules/`, with `paths:` globs that also match
  `tmp/worktrees/*/<repo>/**`. A new worktree also checks out committed `CLAUDE.md` files that the main checkout hides
  with skip-worktree.
- Sessions often start in one folder and edit another by absolute path. Which rules an edit was made under follows
  from the start folder and the files the agent read, not from the transcript folder's name.
- An agent started in a workspace root loads the root file only; repo rules arrive when it first reads a file in that
  repo, which may be after it has planned the change.
- Symlinked rule files load through the symlink; the target's own folder does not matter.

## Codex

- Global `~/.codex/AGENTS.md`, then `AGENTS.override.md` or `AGENTS.md` in each folder from the git root down to the
  start folder, one file per folder. It stops at the git root, so a workspace root above several repos is not read
  when Codex starts inside a repo, and is read only when the workspace itself is a git repository.
- It does not read `CLAUDE.md` or `CLAUDE.local.md`. A project with rules only in those files gives Codex none.
- There is a size cap on the combined project files (32 KiB by default); text past it is dropped.
- Skills come from `~/.agents/skills` and the project's `.agents/skills`, with the same name and description listing.

## The host's own prompt

Every host adds its own system prompt before any instruction file: tool lists, how to read and search files, whether
the shell keeps its folder, pull request and session habits. The desktop app, the CLI, a cloud session and T3 Code
differ. An instruction file that contradicts the host prompt usually loses, so compare them (checks group D) and write
host-dependent rules conditionally.

## T3 Code

T3 Code runs child agents, some on non-Claude models, through its own MCP server. Their transcripts live in T3's own
store (`~/.t3`), not in `~/.claude/projects`, and the helper does not read them; it reports T3 as present when the
project's sessions call it. Which instruction files a T3 child loads depends on its model's host.

## OpenCode and others

- OpenCode reads `AGENTS.md`, falls back to `CLAUDE.md`, and loads any files listed in `opencode.json`
  `instructions`. A listed file that does not exist is skipped without a warning.
- Cursor reads `.cursor/rules/*.mdc`; Copilot reads `.github/copilot-instructions.md`; Gemini reads `GEMINI.md`.
  Count them only if the history or the person says those agents work in the project.

## Size guides

Guides, not limits; the proposal explains any file kept above one.

| Text | Guide |
| --- | --- |
| Root instruction file | 200 lines |
| A repo or folder rule file | 150 lines |
| Everything Claude Code loads before the first prompt in one start folder, project files only | 400 lines |
| `SKILL.md` body | 250 lines |
| Skill description | 1,024 characters, and it must say when to use the skill |

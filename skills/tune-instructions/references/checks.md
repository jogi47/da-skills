# Checks

Each group names what to look for and where the evidence comes from (`inv` = `inventory`, `hist` = `history`, `ctx` =
your own tool list and the host's prompt, `read` = reading the files). Keep a finding only when you can say what an
agent does wrong because of it. Give each item one primary group.

## A. Load and budget

- Load chains over the guide (`inv` `heavy-chain`, with `memory_lines`), weighted by where sessions start (`hist`
  `sessions_by_start`): the chain most sessions load matters most. Files over their guide (`over-guide`, reported on
  the master for symlinked files). For each, find the sections only rare tasks need: those are the moves.
- `@` imports (`import-always-loaded`): not progressive; replace with a pointer unless every task needs it.
- The same text in several places (`inv` `duplicate_lines`, `lines_shared`): rule files, project skills and READMEs.
  A restatement for a host that does not load the root is fine when it is marked and word for word; anything else
  gets one home.
- Private notes, project briefs, decisions and build state inside an always-loaded rules file: memory, a git-ignored
  note or a plan.
- Memory index lines that restate the repo or the instruction files.

## B. Reach: does each agent see the rules?

- Edits in folders with no rule file on their path (`hist` `edits_by_area` against `inv` `load_chains`): worktrees
  are the usual case. Whether a worktree has its rules is a question of where the rules file sits: inside the
  worktree, or in a folder above it.
- Sessions that start in one folder and edit another (`sessions_by_start` against `edits_by_area`): nested rule files
  load only when a file there is read.
- Hosts that work here (`hist` `sessions`, `other_hosts`) against the files each loads (`inv` `load_chains`). A host
  with no project rules (`codex-blind`) is a gap only if that host is used here or planned.
- `opencode.json` `instructions` and `cli-tools.json` `rules` that miss or misname files (check the profile: some are
  intended).

## C. Truth: is what it says still so?

- `missing-path` findings, confirmed by reading. A git-ignored path may exist on other machines; one in git history
  was moved or deleted.
- `unknown-script`: commands named in instructions, skills or READMEs that no `package.json` script or Makefile target
  provides. Check CLI subcommands and flags against the tool's own help.
- READMEs: last commit against later build and script changes, and the scripts, dev servers and services they never
  mention (`inv` `readmes`, `unmentioned`); every command and path in them; facts that disagree with the instruction
  files. A recent commit date alone does not make a README current. Any README an item moves text into must pass this first.
- Skills, subagents, MCP servers and slash commands named but not installed (`inv`, `ctx`).
- Facts that drift: ports, hosts, branch names, environment lists, counts. Compare with the config that owns them;
  restated blocks (group A) are where drift hides.
- History narration and dated notes.

## D. Consistency

- Two lines giving different answers to the same question, in one file or two (global, root, repo, skill, memory,
  README). Name both and which an agent meets first.
- Instruction files against the host's own prompt (`ctx`): how to read, search and edit files, whether `cd`
  persists, pull request and session tools. The host prompt is what the agent obeys first.
- A permission, auto-mode rule or hook that blocks what an instruction says to do, or allows what it forbids.
- Copies that should match their source (`inv` `copy-drift`, `hook-gap`): per-repo `settings.json` and `.mcp.json`
  against the workspace file, and whether a sync script owns them.
- Instructions that assume a start folder the history does not show.
- The same thing called two names.

## E. Tool alignment

- Tools, MCP servers and skills available (`ctx`, `inv`) with no instruction saying when to use them, with their use
  counts from `hist`. Unused and unmentioned: ask whether to route or remove.
- Instructions naming a tool the host lacks (`hist` errors such as "No such tool available").
- Read-only and write variants of the same server: the instructions say which is for what; production servers have
  a rule.
- MCP servers needing authentication that a workflow depends on; deferred tools a workflow uses without saying to
  load them.
- Manual skills an instruction tells agents to use without the path to read.
- Overlapping skills whose descriptions match the same request.
- Project skills never mentioned and rarely used (`inv` `mentioned_in`, `hist` `skills_used`); skills still called
  that are no longer installed (`installed: false`, with `last_used` to tell a rename from a gap).

## F. Behaviour from history

- Mistake classes that recurred after their rule landed, or have no rule (SKILL.md pass 1 step 4).
- Required workflows skipped in the sessions they apply to (`per_session` markers; subagent work counts).
- Repeated tool errors with an instruction-level cause (wrong flags, a moved path, edit before read, a sandbox or
  permission limit the instructions do not mention); policy blocks for actions the instructions told the agent to
  take.
- A setup prefix or command most shell calls repeat (`bash_heads`): a hook or wrapper candidate.
- Shell habits against the rules (`cat` and `sed -n` where the rules prefer the Read tool, raw `ssh` where a wrapper
  is required), after checking the host prompt does not ask for them.

## G. Disclosure shape

- The rule that decides most tasks' first move, and the rules broken most, sit at the top.
- Pointer lines without a trigger, or pointing to a file that does not answer what the pointer promises.
- Docs agents open often (`hist` `docs_read`) that no instruction points to.
- An index for each docs folder, linked from the root file; the README linked for reference facts.
- Headings an agent can scan; tables for lookups.

## H. Hygiene and safety

- Secrets, tokens, client or personal data in any instruction file, README or skill.
- Committed files naming a file the project's rules say committed files must not name.
- Machine-local paths in committed files that another machine (a worker, a colleague) would not have.

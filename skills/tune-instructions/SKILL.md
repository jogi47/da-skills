---
name: tune-instructions
description: "Audit everything that tells a coding agent how to work in a project (instruction files at every level, repo rule masters, READMEs, project and global skills, subagents, MCP servers, plugins, hooks, permissions, tool manifests, memory) against the tools the agent really has, the host's own prompt, and how agents behaved in the project's past Claude Code and Codex sessions. Finds gaps, contradictions, dead references, rules agents keep breaking, tools and skills nobody routes to, stale READMEs, and always-loaded text that should move behind a pointer. Writes one proposal with numbered changes, waits for the person to pick, then applies only those: trims instruction files, moves reference facts into a README or docs kept current, tunes skill descriptions, and hands rules a check could enforce to /correct or /tune-permissions. Per-project profiles for ClubMatch, Inspection Worx and ERIK. Use for /tune-instructions."
disable-model-invocation: true
argument-hint: "Optional: a workspace or repository folder (blank = the current workspace), --days <n> for history (default 30)"
---

# Tune instructions

Instruction files in a project grow one agent edit at a time, each written for the task in front of that agent. After
a few months the always-loaded text is long, repeats itself, names tools and paths that moved, and buries the rules
agents actually need. This skill reads the project the way an agent meets it, compares that with what agents did, and
proposes a cleaner set. It changes nothing until the person approves numbered items.

Two passes, always in this order:

1. **Audit and propose.** Read everything, write `proposal.md`, stop.
2. **Apply.** Only the items the person approved, then prove the result.

Read once before starting:

- [references/how-agents-load.md](references/how-agents-load.md): what each agent loads, when, and what it costs.
- [references/placement.md](references/placement.md): where each kind of instruction belongs (the README included),
  and how a pointer line is written.
- [references/checks.md](references/checks.md): the checks, grouped A to H.
- [references/proposal-format.md](references/proposal-format.md): the proposal file and the approval reply.
- [references/projects/](references/projects/README.md): one profile per project (ClubMatch, Inspection Worx, ERIK):
  where its rule masters are, how instruction changes land there, earlier transcript folders, what is so by design,
  and checks only that project needs. A profile wins over this file's defaults, never over the project's own rules.

Every word written into an instruction file, README, doc, skill or `proposal.md` follows the manual
`writing-standard` skill: read `~/.claude/skills/writing-standard/SKILL.md` before writing and run its checker on each
file before calling it done.

## The helper

`scripts/instr_audit.py`, Python 3 standard library, run with `python3 -I`. It never prints settings values,
`.mcp.json` contents or `.env` files; a hook may block you from reading those directly, so its summary is the way to
see them. Add `--summary` for a short text digest (with `--out`, the JSON goes to the file and the digest to the
screen); the full JSON is too large to print.

| Command | Gives |
| --- | --- |
| `inventory <root>` | every instruction file with size, symlink target and lines it shares with other files; the load chain Claude Code and Codex get from each start folder, with memory lines; duplicate lines across instruction files, project skills and READMEs; each README's last commit (or that it is git-ignored), build or script commits since, lines it shares with rule files, and the `package.json` scripts, `.claude/launch.json` entries and compose services it never mentions; project skills, global skills, subagents, settings summaries, MCP server names, `cli-tools.json` manifests, the matching `profile`, and mechanical `findings` (over-guide, heavy-chain, missing-path with a git-ignored or git-history note, unknown-script, hook-gap, copy-drift, no-trigger, codex-blind). `--snapshot <dir>` copies every rule file; `--compare <dir>` reports lines added and removed and headings touched since that copy |
| `history <root>` | by message date (`--days n` or `--since YYYY-MM-DD`): sessions per host, week and start folder; edits by area (repos, `tmp/worktrees/*/<repo>`, outside the root) and by folder one level down; corrections newest first, deduplicated, each with the agent's text and last action before it, and a total that says whether the list was cut (short answers to the agent's own question are left out); tool errors grouped with paths masked, policy blocks (classifier, hooks, refusals) and classifier retries, each apart; tool, MCP server and skill use (with last use and whether the skill is still installed); the head of every command in a shell chain; docs agents opened; other hosts found but not read. Subagent transcripts count under their parent. `--also <old path>` adds earlier folder names, `--marker <text>` counts a command or path per session and in total, `--per-session` adds one row per session |

Findings are leads, not verdicts. Confirm each by reading the source before it goes in the proposal. When the helper
cannot answer a question, write a throwaway script in the session's scratchpad (never in the working folder) and say
in the proposal what it measured.

## Pass 1: audit and propose

Work in `<root>/tmp/skills/tune-instructions/<date>/` when `tmp/` is git-ignored there, otherwise in the session's
scratchpad. Say which.

1. **Scope and profile.** The root is the workspace (the folder holding the repos and the root instruction file), or
   the repository when there is no workspace. Find the profile in `references/projects/` whose "Applies to" line
   names the root's folder, and read it now: it says where rule masters live, how instruction changes land, which
   earlier folder names to pass to `--also`, and what is so by design. Treat its facts about behaviour (where agents
   start, which hosts work here) as claims to confirm in step 4. Then read the root instruction file, and
   `tmp/skills/tune-instructions/decisions.json` if it exists: items declined before are not proposed again unless
   their source changed.
2. **Collect.** Start `history <root> --days 30 [--also …] [--marker …] --per-session --out history.json` in the
   background (it takes up to a minute on a large project), and run `inventory <root> --out inventory.json --summary
   --snapshot rules-snapshot` meanwhile. When an earlier pass left a `rules-snapshot` in a sibling dated folder, add
   `--compare <that folder>/rules-snapshot` to see what changed in the rule files since, git-ignored ones included.
   Markers are the commands and paths that show a workflow was followed; the profile names them.
3. **The agent's real tool belt.** From your own context, not from files, write `tools.md`: host, built-in tools,
   MCP servers (connected, deferred, needing auth), model-invocable and manual skills, subagent types. Note what the
   host's own system prompt tells agents about shell use, reading and searching files, pull requests and sessions:
   instruction files that contradict it lose. Compare all of it with what the instructions name (group E).
4. **History.** Read `history.json` (`--summary` first):
   - Confirm or correct the profile's behaviour facts with `sessions_by_start`, `edits_by_area` and `sessions`.
     Edits in a folder with no rule file on its path are a reach gap (group B).
   - Skim `corrections` and drop ordinary requests ("don't push", "stop the server"); `last_action` and
     `agent_before` usually tell the two apart. Group the rest into mistake classes: two occurrences, or one with
     real damage. Open the transcript (the session id is the file name) when the excerpt is not enough.
   - For each class, find the rule that should have stopped it and the date it landed (`git log` on the rule file,
     memory file dates). A class whose mistakes all predate its rule is fixed: list it under "Looked at and left".
     Only a mistake that recurred after its rule, or one with no rule, becomes an item. For a rule that lost, say
     why: buried low, contradicted, no trigger, in a file that host does not load, or about a tool the host lacks.
   - With `per_session` and the markers, check that the workflows the instructions require are followed in the
     sessions they apply to. Subagent work counts.
   - Repeated tool errors, policy blocks and classifier retries with an instruction-level cause, retired skills still called, project
     skills never used, and docs agents open often that no instruction points to.
5. **The first move.** For the three commonest kinds of request in the history, say which loaded line decides the
   agent's first move and how far down its file it sits. A rule that decides most first moves belongs at the top.
6. **Read and check.** Read every instruction file in full once, starting with what the commonest start folder loads.
   Where several files repeat each other, read one in full and the rest through their `lines_shared` and the
   duplicate list, and say in the proposal which you skimmed. Read each README the instructions point to or should
   point to. Then run the checks in `references/checks.md` (groups A to D, G, H) and the profile's project checks.
7. **Write `proposal.md`** in the format of `references/proposal-format.md`: the budget table, open decisions, then
   numbered items in priority order, each with one primary group, evidence, what an agent does wrong today, the exact
   change, where it goes, and whether it reaches outside the project. Prefer one restructure of a file over many small
   edits to it. A move into a README or doc names that file and says whether it is current (group C). Items that a
   hook, permission, lint or test could enforce go under "Hand to enforcement" with the owning skill (`/correct` for
   code mistakes, `/tune-permissions` for permissions and hooks); prose rules for them keep only a one-line why. Run
   the writing checker on `proposal.md`.
8. **Stop.** Reply with the counts per group, the decisions only the person can make, the three items that would
   help agents most, and the proposal's path. Ask which items to apply. Do not edit anything yet.

## Pass 2: apply

Only after the person names items (by number, group, or "all except").

1. **Follow the project's own edit rules.** Edit the rule master, never its symlink. Respect where a file may be
   changed, how it lands (a repo that takes tracked changes only through a worktree and one branch), what committed
   files may name, and which way references may point (a repo master that may not name the workspace can only drop
   restated text, not point to it). Global skills live in `~/playgrounds/da-skills` and follow that repository's
   `CLAUDE.md`; a skill used by one project lives in that workspace.
2. **Apply in this order:** bring the README or doc that will receive moved text up to date first, then move the text
   and leave a pointer line, then rewrites, then deletions, then skill description changes. A rule that moves keeps
   its wording unless the item says otherwise. A README is read by people too: only reference facts go there, never
   agent-only rules or internal wording the project keeps out of committed files.
3. **Prove it.**
   - `inventory` again: the budget table's "after" column matches what you claimed, and there is no new
     `missing-path` or `unknown-script`.
   - Every pointer resolves, and its target says what the pointer promises.
   - For each mistake class addressed, name the line an agent now meets, in which loaded file, on the way to that
     mistake.
   - The writing checker on every changed file; the project's own doc or skill tests if it has them.
4. **Record decisions** in `tmp/skills/tune-instructions/decisions.json` (`{"applied": [...], "declined": [...]}`,
   each item with its id, title, source paths and date), so the next pass does not propose declined items again.
5. **Keep the profile true.** Update `references/projects/<project>.md` in this skill (in `~/playgrounds/da-skills`):
   correct facts that changed or that step 4 disproved, add what this pass had to discover, add items the person
   declined as intended to "By design", add markers that proved useful, and add a line under "Past passes" (date,
   items applied). With no profile, create one from the template in `references/projects/README.md` and list it
   there.
6. **Report** what changed per file, the budget before and after, items left, and handoffs not yet run. Commit only
   when the person asks, following the project's commit rules.

## Scope limits

- It never changes product code, settings, permissions or hooks itself: those go to the skills that own them.
- It never deletes a rule because agents keep breaking it. A broken rule moves up (clearer trigger, earlier
  position, or enforcement), not out.
- Docs that are stale across the board go to `/doc-tidy` (plans and explainers) or `/project-manual`; this skill fixes
  only the READMEs and docs its own items touch.
- It never copies secrets, client data or personal details from transcripts into any file. Quote the minimum.
- Memory files are the person's: propose memory edits, never make them unasked.

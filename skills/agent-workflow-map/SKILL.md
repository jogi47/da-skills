---
name: agent-workflow-map
disable-model-invocation: true
description: Create, update or check one diagram-first HTML page that shows how a coding agent works a task in a project under the rules it has been given (instruction files, repo rule files, permissions, hooks, auto-mode lists, skills, memory), what stops it, and where those rules disagree, with a suggested fix for each conflict. The page lives in docs/manuals/ and records a fingerprint of every rule file, so running the skill again rewrites only the sections whose sources changed. Manual use only, through /agent-workflow-map.
argument-hint: "Optional: create, update or check (blank = create if the page is missing, else update)"
---

# Agent workflow map

One page per project: `docs/manuals/<project>-agent-workflow.html`, beside the developer and product manuals
(`project-manual` skill). The reader is the person who set the rules and wants to know how the agent will behave,
and later agents that need the same picture. Diagrams first; text only where a fact is worth knowing. Every word
follows `~/.claude/skills/writing-standard/SKILL.md`: read the file before writing (the Skill tool cannot load it) and run its checker before calling the page done.

The finished example to match in tone, layout and depth:
`~/tappable-repos/clubmatch-workspace/docs/manuals/clubmatch-agent-workflow.html`.

## Modes

| Situation | Mode |
| --- | --- |
| No page yet | **Create** |
| Page exists | **Update**: `check`, rewrite only the stale sections, `stamp` |
| "Is it still right?", no changes wanted | **Check**: report `check` and the alignment findings, change nothing |

## The tool

`scripts/rules_inventory.py` (run with `python3 -I`, from anywhere). Prints JSON, never file contents. Files that
hold credentials (`.mcp.json`, `.env*`) are listed by name only.

| Command | Does |
| --- | --- |
| `discover <root>` | Every rule source (root, nested repos one level down, `.claude/rules/`, `repo-rules/`, global `~/.claude` files, the project's memory index), a settings summary (allow, ask, deny, hooks, auto-mode lists, sandbox) and mechanical alignment findings |
| `check <page>` | Rule files changed, added or removed since the page's sources block, and which page sections read them |
| `stamp <page>` | Rewrites the sources block with today's date and current fingerprints, keeping the section map |

`stamp` rewrites the file outside the Edit tool: Read the page again before the next edit.

After changing the script, run its tests from this skill's folder: `python3 -m unittest discover -s tests`.

## Create

1. **Gather.** Run `discover` on the project root (a multi-repo workspace counts as one project). Then read, in
   this order: the root instruction file, each repo's rule file (or its master, where they are symlinks), the
   project skills that decide how to run and verify things, any workflow or guide docs the rule files point to, the
   global instruction file and the memory index. Read hooks and the permission entries from the summary; open a hook
   script only to learn what it blocks.
2. **Think as the agent.** Take a typical implementation task from first message to merge and note, at each stage,
   which rule decides the next move, which tool or command it reaches for, and whether it acts, asks once or asks
   every time. That walk is the page.
3. **Audit alignment.** Take the `alignment` findings from `discover` and confirm each by reading the source
   (`missing-path` findings are often a relative path meant for another folder: drop the false ones). Then work
   through `references/alignment-checks.md` by hand. Keep only real conflicts, each with where it is, what an agent
   would do wrong because of it, and the smallest fix.
4. **Write the page** from `assets/template.html`: the sections in `references/sections.md`, in that order, skipping
   any the project has nothing for. Each section is a diagram (inline SVG or the CSS components in the template) with
   at most two lines of text under it. No worked examples, no restating rules in full: link the rule file instead.
5. **Map sections to sources.** Fill the `sections` object of the sources block: section id to a list of file key
   globs from `discover` (`"run-prove": [".claude/skills/local-run/SKILL.md", ".claude/rules/*.md"]`). Every rule
   file should feed at least one section; `check` lists any that feed none as `unmapped`. Docs the page also
   drew on that `discover` does not find (a workspace guide, a ticket workflow) go in the block's `extra` list,
   root-relative, and are fingerprinted with the rest.
6. **Stamp and prove.** `stamp <page> --root <root>`, then `check <page>` (expect `up_to_date: true`), the
   writing checker, and a look at the rendered page in a browser at desktop and narrow widths.
7. **Index it** where the project lists its docs (for example a docs README row), in the same change.

## Update

1. `check <page>`. If `up_to_date`, still run `discover` and compare its alignment findings with the page's
   conflicts section: a conflict can be fixed by someone else.
2. For each stale section, re-read its changed sources and rewrite that section only. `unmapped` and `added` files
   need a home: read them, then add them to the section map.
3. Update the conflicts section: mark fixed ones with the date, add new ones.
4. Stamp, check, writing checker, browser look, as in Create.

## Suggesting fixes

The conflicts section suggests; it never applies. A fix to rule files, settings or hooks is the person's decision.
Offer to apply the fixes they pick, then follow the project's own rules for editing those files (a rule master
rather than its symlink, a sync script after a settings change, the project's commit rules).

Good fixes are small and move the rule up a level when it keeps being broken: written rule, then permission entry,
then a check or hook whose message names the right path. Say which level a fix sits at.

## Where it goes and how it is committed

`docs/manuals/` in the project's repository, or in its workspace for a multi-repository project. Committing follows
the project's rules; when that repository's history belongs to the person, leave the page uncommitted and say so.

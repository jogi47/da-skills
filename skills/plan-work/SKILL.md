---
name: plan-work
description: Write and carry out an implementation plan that names, at each step, the skill the agent loads for it, so design, test, proof and writing skills are used when their step comes up instead of being remembered mid-task. Use before building a feature, a change across several files, a behaviour change or a risky fix, when asked for a plan, and when starting or resuming work on an existing plan. Finds the project's own plan template and project skills, chooses only the skills the plan needs, writes a Skills section and a skills tag on every step, then loads each skill at its step while the work is done. Not for a small edit, a one-file fix or a question.
---

# Plan work

An agent reads a plan at the start and then works step by step. A skill named in the step it applies
to gets used; a skill mentioned once in a rule file gets forgotten by the time its situation comes up.
This skill makes the plan carry that knowledge: each step says which skill to load and the one rule to
follow from it.

Two parts: **writing the plan** and **carrying it out**. A small edit, a one-file fix or a config change
needs neither: the project's lint, types, hooks and rule files cover it.

## Project rules come first

Read the project's rule files (`CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md` and the like) and find its
plan convention: a template (often `docs/implementation-plans/README.md`, `docs/plans/README.md` or
`PLANS.md`), where plans go, their front matter and any check on them. The project's template wins.
When it has a Skills section, fill that; when it has none, add one as section "Skills" before the
steps. When the project has no template at all, use [assets/plan-template.md](assets/plan-template.md).

Name the file by [references/naming.md](references/naming.md), the rule for every project, and then this
project's own file in [references/naming/](references/naming/) when it has one. Those files are the only
place plan names are decided; a project's rule file or README points to it rather than keeping its own copy. When a project
file still states a different name rule, follow naming.md and say so in the plan's Review. Before saving,
check the name is not already used in the plans folder or its `archive/`.

The project's plan README or workspace rule file may list **project skills** (skills kept in the repository, such as a run or
verification skill) with when a plan names each. Use them alongside the global ones.

## Part 1: writing the plan

1. Read the code the change touches and the explainer for the area, then draft the plan's sections up to
   the risks, as the template asks.
2. Choose the skills. Go through [references/skill-map.md](references/skill-map.md) and the project's
   own list, and keep a skill only when its trigger applies to this work. A plan that builds a screen
   needs the on-screen verification skill; a plan that changes only a script does not. Use only skills
   that are installed: in the session's skill list, or listed in the skill map and present in the global
   skill folder (`~/.claude/skills/<name>/` or `~/.agents/skills/<name>/`). Name a missing one in the
   Review instead.
3. Write the **Skills** section: one row per chosen skill with where it applies (a step number, or a stage
   such as "writing the plan", "proof", "hand-off") and the one rule to follow from it, written for this
   plan ("watch the new access test fail for a section user before writing the guard", not "use TDD").
4. Write the **steps**, one small step per line, each ending with the skills it needs:
   `- [ ] Add the reviewer role to the policy table (skills: tdd, agent-proof-architecture)`.
   A step that needs no skill says nothing extra.
5. Load a skill while writing the plan only when the plan itself needs it: `codebase-design` (manual: read `~/.claude/skills/codebase-design/SKILL.md`) for a new
   module's interface, `agent-proof-architecture` for a new writer of shared state or a new entry in a
   shared registry, the seed or test-data skill to name the records the proof uses.

When the user asked only for a plan, stop here and report it.

## Part 2: carrying it out

1. Re-read the plan, including its Skills section. Do this again after a context compaction or when
   resuming in a new session: the plan, not memory, says which skill comes next.
2. Before each step, load the skills its line names, unless that skill is already loaded in this session
   and its detail is still in view. A step that only needs the rule in the Skills table can follow that
   line without loading the whole skill. Load a skill with the Skill tool when it is in the session's
   skill list. A manual skill (marked so in the skill map) is not, because the Skill tool cannot load
   it: read its `SKILL.md` from the global skill folder instead, and follow it the same way.
3. Tick the step when it is done and proved, and change the plan's status when the work moves on, as
   the project's template says.
4. At the proof stage, load the project's run and verification skills named in the plan and prove each
   behaviour from the outside.
5. In the Review, say which named skills were used and name any that were skipped, with the reason.

When the work turns out bigger than planned, add the steps to the plan, with their skills, before doing
them.

## Keep the load small

- Load a skill at its step, not all at once at the start.
- The big skills (writing rules, architecture rules, ticket tools) load once, at their stage.
- Leave a skill out when its trigger does not apply, even if it is usually on the list.
- A skill that keeps coming up with the same finding should become a check (a lint rule, a test, a hook)
  so later plans need it less. Say so in the Review's "Kept" line or as a follow-up.

## Files

- [references/skill-map.md](references/skill-map.md): the global skills a plan can name, their trigger
  and the rule each brings.
- [references/naming.md](references/naming.md): how plan files are named, for every project.
- [references/naming/](references/naming/): one file per project with its name pattern.
- [assets/plan-template.md](assets/plan-template.md): the template for a project that has none.

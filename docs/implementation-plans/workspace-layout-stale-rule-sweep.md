---
status: done
updated: 2026-12-12
evidence: 'ado-work-items 34 OK, tune-instructions 4 OK, ERIK workspace 44 pass, ClubMatch agent-policy 124 OK'
---

# Bring skills, profiles and memory in line with the 12 December workspace layout

## Objective

On 12 December 2026 ClubMatch, Inspection Worx and ERIK moved to one model: sessions start in the workspace, repo
rules sit in `.claude/rules/` and load by path, worktrees go in the workspace's `tmp/worktrees/<topic>/<repo>` on a
`claude/<topic>` branch cut from `origin/jp-dev`, every plan sits in a folder of the workspace's
`docs/implementation-plans/`, and the workspace repo stays on `jp-dev`, where agents commit and push their own files.
A review found about 40 places in global skills, project profiles, workspace skills, config and memory notes that
still describe the old model. This plan changes them to state the new one.

## Scope

- da-skills: `tune-instructions`, `test-audit`, `maintain-issue-docs`, `project-upkeep`, `plan-work`,
  `opencode-parity`, `read-browser-trace`, `agent-workflow-map` and `ado-work-items` (one test fixture).
- ClubMatch, ERIK and Inspection Worx workspaces: project skills, `cli-tools.json`, coordinator profile, hook
  messages, workspace explainers, and two scripts with dead paths. Committed on each workspace's `jp-dev`.
- Memory notes for the three workspaces.

Out of scope, left for the person:

- The three plans in `clubmatch-cicd/docs/implementation-plans/`: copied into the workspace's `clubmatch-cicd/`
  folder with front matter. The originals are untracked (the repo ignores `*.md`) and stay on disk until the person
  says to delete them.
- Worktree folders under ClubMatch `tmp/worktrees/email-multi-attachments/` that do not follow the layout: moving or
  removing a worktree needs the person's word.
- Regenerating the ERIK and Inspection Worx workflow manuals (`/agent-workflow-map`), a separate task.

## Risks

- A sentence that looks stale may state an agreed exception (an `origin/dev` base for work that goes into its own
  pull request to `dev`). Each edit keeps that exception where the text implies it.
- Workspace files may hold another session's uncommitted work: stage only the files this plan changed.

## Skills

| Skill | Where | Rule for this plan |
| --- | --- | --- |
| `writing-standard` (manual) | steps 2 to 4 | UK spelling, no em-dashes; run `check_writing.py` on each changed doc |
| `principle-prove-it-works` | step 5 | re-run the stale-pattern searches and the touched test suites; report what remains |

## Steps

- [x] 1. Write this plan.
- [x] 2. Fix the global skills and profiles in da-skills. (skills: writing-standard)
- [x] 3. Fix the three workspaces' skills, config, hooks and explainers. (skills: writing-standard)
- [x] 4. Rewrite the stale memory notes. (skills: writing-standard)
- [x] 5. Re-run the searches, the ado-work-items, tune-instructions and ERIK workspace tests, and the writing check.
  (skills: principle-prove-it-works)
- [x] 6. Commit da-skills on `main` and each workspace on `jp-dev`, then push the workspaces.

## Review

- Ran: ado-work-items tests (34, full suite of the skill), tune-instructions tests (4), ERIK workspace
  `node --test scripts/*.test.mjs` (44) and its three hook self-tests, ClubMatch `scripts/agent-policy` tests (124),
  Inspection Worx `worktree-finish-guard.py --test` (23) and `tools/test-settings.py`; `check_writing.py` on every
  changed doc (no hard findings in changed lines).
- Proof: a second search for `CLAUDE.local.md`, rule masters, `link.sh`, `erik-platform/tmp`, commits on `main` and
  "leave uncommitted" in the global skills finds only history notes and generic mentions.
- Not covered: the ERIK and Inspection Worx workflow manuals still describe the old scheme until
  `/agent-workflow-map` regenerates them. Generic mentions of `CLAUDE.local.md` in skills used by every project stay.
- Left open: the untracked copies of the three plans in `clubmatch-cicd`; the worktree folders under ClubMatch
  `tmp/worktrees/email-multi-attachments/` that do not follow `<topic>/<repo>`.
- Kept: nothing new; the ERIK `plans.test.mjs` already refuses a plan at the plans root.

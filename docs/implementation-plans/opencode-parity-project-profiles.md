---
status: built
updated: 2026-12-12
evidence: 'parity.py audit reads references/profiles; test_parity.py 23 OK'
---

# opencode-parity: a profile per project

## Objective

`parity.py audit` judges every project by the same rules, and what each project has decided lives only as prose
in `references/projects.md`. So the audit cannot tell an accepted difference from a new one, and it cannot say
when a project has left the route it chose (its own generator, or `write`). A profile per project records those
decisions in a form the script reads. With the profile in place, the audit reports against the project's own
baseline and says when that baseline goes stale.

A separate profile per agent tool is not part of this plan: OpenCode is the only one, and
`references/how-opencode-loads.md` already holds its facts. The plan adds only the OpenCode version those facts were
checked against, so the audit says when an upgrade needs a recheck. Codex stays out of scope.

## Design

- **Where:** `skills/opencode-parity/references/profiles/<project>.json`, one per project, read by `parity.py`.
  They stay in the skill, never in a project, because nothing of this tooling sits in a product repository.
- **Matching:** a profile names its `root` (`~/…`). The audit loads the profile whose root is the project root it
  found. Without one, it says so in one line and audits as today.
- **Fields:**
  - `name`, `root`.
  - `route`: `generator` or `write`. With `generator`: `generator` (the script paths, relative to the root),
    `regenerate` and `verify` (the commands to run).
  - `accepted`: differences the user has decided to keep, each with `area`, `match` (text in the finding's item),
    `reason` and `decided` (a date).
  - `probe_accepted`: probe lines (EXTRA or EARLY) the user has decided to keep, with `match` and `reason`.
  - `notes`: free text that the script ignores.
- **What the audit does with a profile:**
  - A CHECK or CLAUDE-ONLY finding that an `accepted` entry matches becomes ACCEPTED, and its reason is shown. A
    GAP is never accepted: an entry that matches a GAP leaves it as a GAP and adds a CHECK saying the profile
    tries to accept it.
  - An `accepted` entry that matches no finding becomes a CHECK ("no longer found: remove it from the profile").
  - The route is compared with what the audit finds. `write` with a generator script present, or `generator` with
    its script missing, is a CHECK.
  - The audit names the profile's `regenerate` and `verify` commands in place of the generic "use the generator"
    line.
- **OpenCode version:** `references/opencode.json` holds `checked_version` and `checked_on`. When
  `opencode --version` differs, the audit adds a CHECK: rerun `probe` and the bridge test, then update the file.
- **Probe:** lines that `probe_accepted` matches print as ACCEPTED with their reason.

## Files

- `skills/opencode-parity/scripts/parity.py`, `scripts/test_parity.py`.
- New `references/profiles/clubmatch.json`, `inspection-worx.json`, `erik.json`, and `references/opencode.json`.
- `references/projects.md` keeps each project's history; its decisions move into the profiles.
- `SKILL.md`: the audit statuses, step 2 and the files list.

## Skills

| Skill | Where | Rule for this plan |
| --- | --- | --- |
| `plan-work` | writing the plan, each step | re-read the plan before each step |
| `tdd` (manual) | steps 1 and 2 | see each profile behaviour fail first in `test_parity.py` |
| `code-comments` | step 2, at commit | comments say why, never what changed |
| `writing-standard` (manual) | steps 3 and 4 | profile reasons, SKILL.md and projects.md pass `check_writing.py` |
| `principle-prove-it-works` | step 5 | run the audit on all three projects and the probe on one |

## Steps

- [x] 1. Tests first in `test_parity.py`: a matched CHECK becomes ACCEPTED, a matched GAP stays a GAP and adds a
  CHECK, a stale entry gives a CHECK, a route mismatch gives a CHECK, and a different OpenCode version gives a
  CHECK. (skills: tdd)
- [x] 2. Profile loading, the five behaviours, and ACCEPTED in the counts and the table; probe lines.
  (skills: tdd, code-comments)
- [x] 3. Write the three profiles and `references/opencode.json` from what the projects have decided. Wording
  checks the user has not decided stay open, not accepted. (skills: writing-standard)
- [x] 4. Update `SKILL.md` and `references/projects.md`. (skills: writing-standard)
- [x] 5. Prove it: the audit on ClubMatch, Inspection Worx and ERIK, before and after; rerun `write` in Inspection
  Worx so its bridge gets the longest-server-name fix, and check it with the bridge CLI. (skills: principle-prove-it-works)
- [x] 6. Commit on `main`.

## Risks and rollback

- An `accepted` entry could hide a real problem. A GAP can never be accepted, and every entry needs a reason and
  a date.
- `opencode --version` adds a process start to each audit; skip the check when `opencode` is not on the path.
- Rollback: revert the commit. Profiles are read-only inputs; nothing in a project changes.

## Review

All six steps are done.

- **Ran:** the full `test_parity.py`: 23 OK, including 7 profile tests that were seen failing before the code
  existed. Writing checker on `SKILL.md`, `references/projects.md` and this plan: 0 HARD.
- **Proof:** the audit on all three projects names each profile and its route. ClubMatch: GAP 0, CHECK 2 (the two
  wording lines, not decided), with the `sync.py` regenerate and verify commands in place of the generic line.
  Inspection Worx: GAP 0, CHECK 1 (wording, not decided). ERIK: GAP 22, route `write`, not applied. A probe of the
  ClubMatch website session printed `Clubmatch-webiste/AGENTS.md` as ACCEPTED with its reason; the other four
  repos' rule files show as EXTRA, the known open item in the ClubMatch profile.
- **Inspection Worx bridge:** `write` refreshed `.opencode/claude-hooks-bridge/index.js` with the longest server name
  fix. Its hooks match only Bash, Read, Grep, Edit and Write, so the old prefix bug never reached a database tool
  there; its MCP approvals are OpenCode ask rules.
- **Not covered:** the OpenCode upgrade CHECK was proved only by its test; the installed version is the recorded one.
- **Kept:** the profile tests in `test_parity.py`.

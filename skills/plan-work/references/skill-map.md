# Skill map

The global skills a plan can name, grouped by the stage they belong to. Keep a skill only when its
trigger applies to the work. The project's plan README adds its own skills (run, verification, test
data) the same way.

Skills marked **(manual)** have `disable-model-invocation: true`, so an agent never loads them on its
own and the Skill tool refuses them. This map is what brings them into a plan: at their step, read
`~/.claude/skills/<name>/SKILL.md` (or `~/.agents/skills/<name>/SKILL.md`).

## Writing the plan

| Skill | Name it when | The rule it brings |
| --- | --- | --- |
| `codebase-design` (manual) | The change adds a module, service or interface, or moves where a seam goes | Deep modules: a small interface over a lot of behaviour; decide the seam before the code. |
| `agent-proof-architecture` | The change adds a case to a shared switch, registry, router or central config; imports across a package or layer; or writes shared state (a table, store, setting) from a new place | The obvious path must be the correct one: one writer per stored value, forbidden imports fail mechanically, new work adds files instead of branches in shared roots. |
| `ado-work-items` | The work has an Azure DevOps ticket | Read the ticket and its comments before planning; at the end, hand it to QA as the project profile says. |

## Steps

| Skill | Name it when | The rule it brings |
| --- | --- | --- |
| `tdd` (manual) | A step changes behaviour | One test, seen failing for the expected reason, then the code that passes it. |
| `principle-test-behavior-not-implementation` (manual) | A step writes or keeps a test | Assert what users of the code can observe, not how it does it. |
| `principle-fix-root-causes` (manual) | A bug-fix plan | Fix the first place the system went wrong; a guard is a fix only for a legitimate state. |
| `diagnosing-bugs` (manual) | A bug-fix plan whose cause is not known yet | Reproduce, form hypotheses, test them one at a time before fixing. |
| `code-comments` | A step that writes code, at commit time | No comment unless it says why; run the checker on the change. |
| `writing-standard` (manual) | A step writes a doc, an explainer, a message a person sees, or PR text | Plain wording, UK spelling, no banned words. Read `~/.claude/skills/writing-standard/SKILL.md` and run `scripts/check_writing.py`. |

## Proof and hand-off

| Skill | Name it when | The rule it brings |
| --- | --- | --- |
| `principle-prove-it-works` | Every plan, in the Review | Prove each behaviour on the real thing (a request, a screen, a value read back), not on a test run alone. |
| `ado-work-items` | The ticket goes to QA when the work is done | Move it with the project profile's handoff; never set Done. |

## Not for plans

These are run on purpose by a person and are not named in a plan: `dev-run` (hands work to agent-dev),
`dev-progress-page` (only when a progress page is asked for), `test-session` (reached through the
project's run skill), `project-upkeep` (logs the gaps a project's changes left, on a schedule or on request),
`backlog-worker` (works open issues and traps in priority order; each fix it makes gets its own plan),
`agent-trust-audit` (a whole-repository rating), `fast-feedback-loop` (an audit of
a repository's test loop; its working rules are in the global rule file).

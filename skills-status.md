# Skill status

Checked on 29 November 2026. This repository is the single source for every skill below. A skill is
installed globally when `~/.claude/skills/<name>` and `~/.agents/skills/<name>` are symlinks to its
folder here.

Status values:

- **Installed (both)**: linked from `~/.claude/skills` and `~/.agents/skills`.
- **Retired**: kept in `skills/` but linked from neither folder, on purpose. Do not link a retired skill
  again without deciding to bring it back.
- **Archived**: moved to `skills/archive/`. Every archived skill is also retired.

"Model can load" shows whether an agent may load the skill without being asked. "No (manual)" means
the skill has `disable-model-invocation: true` and runs only when someone types `/<name>`. The column
matters only for installed skills.

Skills used by one project live in that project's workspace, not here. `onesignal-email-templates`
lives in clubmatch-workspace and `app-insights-kql` in inspection-worx-space.

## Installed (35)

| Skill | Status | Global | `~/.claude/skills` | `~/.agents/skills` | Model can load |
| --- | --- | --- | --- | --- | --- |
| `ado-work-items` | Installed (both) | yes | yes | yes | yes |
| `agent-proof-architecture` | Installed (both) | yes | yes | yes | yes |
| `client-page` | Installed (both) | yes | yes | yes | no (manual) |
| `codebase-design` | Installed (both) | yes | yes | yes | yes |
| `coordinator` | Installed (both) | yes | yes | yes | no (manual) |
| `correct` | Installed (both) | yes | yes | yes | no (manual) |
| `create-formal-verification-skill` | Installed (both) | yes | yes | yes | no (manual) |
| `create-verification-skill` | Installed (both) | yes | yes | yes | no (manual) |
| `create-verification-skill-advanced` | Installed (both) | yes | yes | yes | no (manual) |
| `defuddle` | Installed (both) | yes | yes | yes | no (manual) |
| `dev-progress-page` | Installed (both) | yes | yes | yes | yes |
| `diagnosing-bugs` | Installed (both) | yes | yes | yes | yes |
| `doc-tidy` | Installed (both) | yes | yes | yes | no (manual) |
| `grilling` | Installed (both) | yes | yes | yes | no (manual) |
| `handoff` | Installed (both) | yes | yes | yes | no (manual) |
| `handoff-new-session` | Installed (both) | yes | yes | yes | no (manual) |
| `improve-codebase-architecture` | Installed (both) | yes | yes | yes | no (manual) |
| `inspect-backend-trace` | Installed (both) | yes | yes | yes | no (manual) |
| `inspect-slidetrace` | Installed (both) | yes | yes | yes | no (manual) |
| `jigar-artifact-writing` | Installed (both) | yes | yes | yes | yes |
| `maintain-cli-tools` | Installed (both) | yes | yes | yes | no (manual) |
| `maintain-formal-verification-skill` | Installed (both) | yes | yes | yes | no (manual) |
| `maintain-verification-skill` | Installed (both) | yes | yes | yes | no (manual) |
| `maintain-verification-skill-advanced` | Installed (both) | yes | yes | yes | no (manual) |
| `orchestrate` | Installed (both) | yes | yes | yes | no (manual) |
| `principle-fix-root-causes` | Installed (both) | yes | yes | yes | yes |
| `principle-prove-it-works` | Installed (both) | yes | yes | yes | yes |
| `principle-test-behavior-not-implementation` | Installed (both) | yes | yes | yes | yes |
| `reflect` | Installed (both) | yes | yes | yes | no (manual) |
| `slack-digest` | Installed (both) | yes | yes | yes | no (manual) |
| `statechart` | Installed (both) | yes | yes | yes | no (manual) |
| `tdd` | Installed (both) | yes | yes | yes | yes |
| `trap-hunt` | Installed (both) | yes | yes | yes | no (manual) |
| `video-context-transcriber` | Installed (both) | yes | yes | yes | no (manual) |
| `wizard` | Installed (both) | yes | yes | yes | no (manual) |

## Retired (9)

| Skill | Status | Global | `~/.claude/skills` | `~/.agents/skills` |
| --- | --- | --- | --- | --- |
| `chief-engineer-delegator` | Retired | no | no | no |
| `figma-implementation-contract` | Retired | no | no | no |
| `manual-qa-checklist` | Retired | no | no | no |
| `qmd` | Retired | no | no | no |
| `query-data-sq` | Retired | no | no | no |
| `search-markdown-qmd` | Retired | no | no | no |
| `self-contained-execution-plans` | Retired | no | no | no |
| `sketchnote-artwork` | Retired | no | no | no |
| `sq` | Retired | no | no | no |

## Archived (15)

All archived skills are retired: none is linked from `~/.claude/skills` or `~/.agents/skills`.

| Skill | Status | Global | `~/.claude/skills` | `~/.agents/skills` |
| --- | --- | --- | --- | --- |
| `architect-post-writer` | Archived | no | no | no |
| `call-rest-apis-restish` | Archived | no | no | no |
| `chrome-ui-verification` | Archived | no | no | no |
| `design-spec-advocate` | Archived | no | no | no |
| `embedded-browser-verification` | Archived | no | no | no |
| `execplans` | Archived | no | no | no |
| `git-commit` | Archived | no | no | no |
| `git-commit-no-verify` | Archived | no | no | no |
| `git-commit-on-new-branch` | Archived | no | no | no |
| `git-create-pr` | Archived | no | no | no |
| `inspect-teacher-trace` | Archived | no | no | no |
| `linkedin-post-writer` | Archived | no | no | no |
| `medium-blog-writer` | Archived | no | no | no |
| `task-group-executor` | Archived | no | no | no |
| `task-group-planner` | Archived | no | no | no |

## Other global skills

`~/.claude/skills` and `~/.agents/skills` also link `test-session` and `test-and-report`. Their source
is `tappable-repos/agent-test/skills`, not this repository.

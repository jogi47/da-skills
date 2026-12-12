# Skill status

Checked on 12 December 2026. This repository is the single source for every skill below. A skill is
installed globally when `~/.claude/skills/<name>` and `~/.agents/skills/<name>` are symlinks to its
folder here.

Status values:

- **Installed (both)**: linked from `~/.claude/skills` and `~/.agents/skills`.
- **Retired**: moved to `skills/retired/` and linked from neither folder, on purpose. Do not link a
  retired skill again without deciding to bring it back.
- **Archived**: moved to `skills/archive/`. Every archived skill is also retired.

"Model can load" shows whether an agent may load the skill without being asked. "No (manual)" means
the skill has `disable-model-invocation: true` (and, for Codex, `allow_implicit_invocation: false` in
`agents/openai.yaml`) and runs only when someone types `/<name>`. Every
retired and archived skill is manual, so none can load by itself if it is ever linked again.

Skills used by one project live in that project's workspace, not here. `onesignal-email-templates`
lives in clubmatch-workspace and `app-insights-kql` in inspection-worx-space.

## Installed (65)

| Skill | Status | Global | `~/.claude/skills` | `~/.agents/skills` | Model can load |
| --- | --- | --- | --- | --- | --- |
| `ado-work-items` | Installed (both) | yes | yes | yes | yes |
| `agent-proof-architecture` | Installed (both) | yes | yes | yes | yes |
| `agent-trust-audit` | Installed (both) | yes | yes | yes | no (manual) |
| `agent-workflow-map` | Installed (both) | yes | yes | yes | no (manual) |
| `archive-session` | Installed (both) | yes | yes | yes | no (manual) |
| `backlog-worker` | Installed (both) | yes | yes | yes | no (manual) |
| `bro` | Installed (both) | yes | yes | yes | no (manual) |
| `bug-hunt` | Installed (both) | yes | yes | yes | no (manual) |
| `client-page` | Installed (both) | yes | yes | yes | no (manual) |
| `code-comments` | Installed (both) | yes | yes | yes | yes |
| `codebase-design` | Installed (both) | yes | yes | yes | no (manual) |
| `coordinator` | Installed (both) | yes | yes | yes | no (manual) |
| `correct` | Installed (both) | yes | yes | yes | no (manual) |
| `create-formal-verification-skill` | Installed (both) | yes | yes | yes | no (manual) |
| `create-verification-skill-advanced` | Installed (both) | yes | yes | yes | no (manual) |
| `defuddle` | Installed (both) | yes | yes | yes | no (manual) |
| `dev-progress-page` | Installed (both) | yes | yes | yes | yes |
| `diagnosing-bugs` | Installed (both) | yes | yes | yes | no (manual) |
| `doc-tidy` | Installed (both) | yes | yes | yes | no (manual) |
| `fast-feedback-loop` | Installed (both) | yes | yes | yes | no (manual) |
| `grilling` | Installed (both) | yes | yes | yes | no (manual) |
| `handoff` | Installed (both) | yes | yes | yes | no (manual) |
| `handoff-new-session` | Installed (both) | yes | yes | yes | no (manual) |
| `how` | Installed (both) | yes | yes | yes | no (manual) |
| `improve-codebase-architecture` | Installed (both) | yes | yes | yes | no (manual) |
| `ketchup` | Installed (both) | yes | yes | yes | no (manual) |
| `ketchup-video` | Installed (both) | yes | yes | yes | no (manual) |
| `linkedin-post` | Installed (both) | yes | yes | yes | no (manual) |
| `maintain-cli-tools` | Installed (both) | yes | yes | yes | no (manual) |
| `maintain-formal-verification-skill` | Installed (both) | yes | yes | yes | no (manual) |
| `maintain-issue-docs` | Installed (both) | yes | yes | yes | no (manual) |
| `maintain-verification-skill-advanced` | Installed (both) | yes | yes | yes | no (manual) |
| `opencode-parity` | Installed (both) | yes | yes | yes | no (manual) |
| `orchestrate` | Installed (both) | yes | yes | yes | no (manual) |
| `plan-work` | Installed (both) | yes | yes | yes | yes |
| `principle-fix-root-causes` | Installed (both) | yes | yes | yes | no (manual) |
| `principle-prove-it-works` | Installed (both) | yes | yes | yes | yes |
| `principle-test-behavior-not-implementation` | Installed (both) | yes | yes | yes | no (manual) |
| `project-manual` | Installed (both) | yes | yes | yes | no (manual) |
| `project-upkeep` | Installed (both) | yes | yes | yes | no (manual) |
| `read-backend-trace` | Installed (both) | yes | yes | yes | no (manual) |
| `read-browser-trace` | Installed (both) | yes | yes | yes | no (manual) |
| `read-mobile-trace` | Installed (both) | yes | yes | yes | no (manual) |
| `reflect` | Installed (both) | yes | yes | yes | no (manual) |
| `release-pack` | Installed (both) | yes | yes | yes | no (manual) |
| `security-audit` | Installed (both) | yes | yes | yes | yes |
| `session-report` | Installed (both) | yes | yes | yes | no (manual) |
| `slack-digest` | Installed (both) | yes | yes | yes | no (manual) |
| `statechart` | Installed (both) | yes | yes | yes | no (manual) |
| `tappable-backups` | Installed (both) | yes | yes | yes | no (manual) |
| `tappable-doc` | Installed (both) | yes | yes | yes | no (manual) |
| `tdd` | Installed (both) | yes | yes | yes | no (manual) |
| `teach` | Installed (both) | yes | yes | yes | no (manual) |
| `test-audit` | Installed (both) | yes | yes | yes | no (manual) |
| `tidy-tmp` | Installed (both) | yes | yes | yes | yes |
| `timesheet-report` | Installed (both) | yes | yes | yes | no (manual) |
| `trap-hunt` | Installed (both) | yes | yes | yes | no (manual) |
| `tune-instructions` | Installed (both) | yes | yes | yes | no (manual) |
| `tune-permissions` | Installed (both) | yes | yes | yes | no (manual) |
| `tutor` | Installed (both) | yes | yes | yes | no (manual) |
| `unslop` | Installed (both) | yes | yes | yes | no (manual) |
| `video-context-transcriber` | Installed (both) | yes | yes | yes | no (manual) |
| `why` | Installed (both) | yes | yes | yes | no (manual) |
| `wizard` | Installed (both) | yes | yes | yes | no (manual) |
| `writing-standard` | Installed (both) | yes | yes | yes | no (manual) |

## Retired (11)

| Skill | Status | Global | `~/.claude/skills` | `~/.agents/skills` | Model can load |
| --- | --- | --- | --- | --- | --- |
| `chief-engineer-delegator` | Retired | no | no | no | no (manual) |
| `create-verification-skill` | Retired | no | no | no | no (manual) |
| `figma-implementation-contract` | Retired | no | no | no | no (manual) |
| `maintain-verification-skill` | Retired | no | no | no | no (manual) |
| `manual-qa-checklist` | Retired | no | no | no | no (manual) |
| `qmd` | Retired | no | no | no | no (manual) |
| `query-data-sq` | Retired | no | no | no | no (manual) |
| `search-markdown-qmd` | Retired | no | no | no | no (manual) |
| `self-contained-execution-plans` | Retired | no | no | no | no (manual) |
| `sketchnote-artwork` | Retired | no | no | no | no (manual) |
| `sq` | Retired | no | no | no | no (manual) |

## Archived (15)

All archived skills are retired: none is linked from `~/.claude/skills` or `~/.agents/skills`, and
all are manual.

| Skill | Status | Global | `~/.claude/skills` | `~/.agents/skills` | Model can load |
| --- | --- | --- | --- | --- | --- |
| `architect-post-writer` | Archived | no | no | no | no (manual) |
| `call-rest-apis-restish` | Archived | no | no | no | no (manual) |
| `chrome-ui-verification` | Archived | no | no | no | no (manual) |
| `design-spec-advocate` | Archived | no | no | no | no (manual) |
| `embedded-browser-verification` | Archived | no | no | no | no (manual) |
| `execplans` | Archived | no | no | no | no (manual) |
| `git-commit` | Archived | no | no | no | no (manual) |
| `git-commit-no-verify` | Archived | no | no | no | no (manual) |
| `git-commit-on-new-branch` | Archived | no | no | no | no (manual) |
| `git-create-pr` | Archived | no | no | no | no (manual) |
| `inspect-teacher-trace` | Archived | no | no | no | no (manual) |
| `linkedin-post-writer` | Archived | no | no | no | no (manual) |
| `medium-blog-writer` | Archived | no | no | no | no (manual) |
| `task-group-executor` | Archived | no | no | no | no (manual) |
| `task-group-planner` | Archived | no | no | no | no (manual) |

## Other global skills

`~/.claude/skills` and `~/.agents/skills` also link `test-session` and `test-and-report`. Their source
is `tappable-repos/agent-test/skills`, not this repository.

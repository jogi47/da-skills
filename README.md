# da-skills

Personal, agent-neutral skills. Workflows use available capabilities rather than provider-specific tool names or installation paths. Service-specific requirements (such as Chrome, Figma or Cloudflare) remain part of each skill's purpose.

This repository is the single source for these skills. On this machine every installed skill is a symlink from both `~/.claude/skills/<name>` and `~/.agents/skills/<name>` to its folder here, so an edit here reaches every agent at once. [skills-status.md](skills-status.md) lists every skill as installed, retired or archived.

**User guide:** [docs/readme-docs/](docs/readme-docs/README.md) explains when to run which skill and how the skills fit together across a project's life, with a diagram per topic.

Skills that only one project uses live in that project's workspace, not here (for example `onesignal-email-templates` in clubmatch-workspace and `app-insights-kql` in inspection-worx-space).

## Skill states

- **Installed**: linked from both global skill folders.
- **Retired**: moved to `skills/retired/` and not linked anywhere, on purpose. Do not link a retired skill again without deciding to bring it back.
- **Archived**: moved to `skills/archive/`. Archived skills are also retired.

Skills marked "manual" below have `disable-model-invocation: true` and, for Codex, `allow_implicit_invocation: false` in `agents/openai.yaml`: agents never see their description and they run only when someone types `/<name>`, or when another skill reads their `SKILL.md` by path (`plan-work` does this for the manual skills in its skill map). The others can be loaded by the model when the task matches.

## Installed skills

Principles and code design (model can load unless marked manual):

- [agent-proof-architecture](skills/agent-proof-architecture/SKILL.md): repo rules so a contributor with a narrow view (an agent or a new starter) makes the globally correct change, and unsafe shortcuts fail with an error that names the right path. Includes a per-stack static baseline checklist (strict compiler, type-aware lint, CI gates). Reuses the `codebase-design` vocabulary. Based on the Dune framework's agent-friendly architecture rules (Lauren Tan).
- [codebase-design](skills/codebase-design/SKILL.md) (manual): shared vocabulary for designing deep modules, seams and testable interfaces.
- [code-comments](skills/code-comments/SKILL.md): no comment by default; keep only the why, outside constraints and warnings. Bans restating comments, change narration, dates, ticket numbers, authorship, commented-out code and dividers. `scripts/check_comments.py` checks only the lines a change adds (working tree, a branch against its base, a diff on stdin, or whole files for an audit).
- [diagnosing-bugs](skills/diagnosing-bugs/SKILL.md) (manual): diagnosis loop for hard bugs and performance regressions.
- [fast-feedback-loop](skills/fast-feedback-loop/SKILL.md) (manual): keep an agent's edit-check loop fast without lowering quality, in any language. While working, run only the checks a change can reach (affected tests, scoped lint and types, the one failing test), widen when a shared file changes, and run every full suite once on the final commit. `scripts/loop_audit.py` reads one repository or a folder of repositories (files only, runs nothing) and reports what to change on the repository side: rule-file lines written with the repository's own commands, watch-mode traps, missing scoped scripts or selection helpers, tests an import graph would miss, run-all trigger files, lint and type caches, CI and hooks. A project's own helper or rule line is its profile for the skill.
- [plan-work](skills/plan-work/SKILL.md): write and carry out an implementation plan whose Skills section and step lines name the skill each step loads (design, architecture, test, comment, writing and proof skills, plus the project's own run and verification skills), so skills are used when their step comes up. Uses the project's plan template when it has one, or `assets/plan-template.md`; `references/skill-map.md` holds each skill's trigger and the rule it brings.
- [tdd](skills/tdd/SKILL.md) (manual): red-green-refactor test-driven development. From [mattpocock/skills](https://github.com/mattpocock/skills), MIT licence kept in the skill folder.
- [principle-prove-it-works](skills/principle-prove-it-works/SKILL.md): check the real artifact before saying done.
- [principle-fix-root-causes](skills/principle-fix-root-causes/SKILL.md) (manual): trace a symptom to the first wrong state and fix it there.
- [principle-test-behavior-not-implementation](skills/principle-test-behavior-not-implementation/SKILL.md) (manual): assert what users of the code can observe.

Writing, tickets and progress pages (model can load):

- [writing-standard](skills/writing-standard/SKILL.md): wording rules for anything others read (pages, artifacts, PDFs, tickets), with a checker, examples and a publish hook.
- [dev-progress-page](skills/dev-progress-page/SKILL.md): HTML progress pages; also install `writing-standard`.
- [ado-work-items](skills/ado-work-items/SKILL.md): Azure DevOps ticket reads, humble question drafts and explicitly requested updates.
- [tappable-doc](skills/tappable-doc/SKILL.md) (manual): Ryan's Tappable document pack. Turns Markdown into the Tappable-branded PDF (dark cover, numbered sections, Inter, tappable.co.uk footer) and checks the text against his writing standard, which is bundled in `shared/`. Runs on macOS through `uv run --with markdown`; finds Chrome or Edge on macOS and Windows.
- [release-pack](skills/release-pack/SKILL.md) (manual): a client release pack as two independent Tappable PDFs, release notes and a test checklist with open questions. `scripts/commit_ledger.py` lists every commit between the live and release refs of each repo and fails until each one has a feature or a reason to skip it; the skill then extracts a fixed list of details per feature and checks each claim and label in the code. It writes both from templates, and `scripts/build_pack.py` refuses to build while either document refers to the other, then builds both through `tappable-doc`.
- [linkedin-post](skills/linkedin-post/SKILL.md) (manual): Jigar's weekly LinkedIn post on one small part of his agentic workflow. Reads `~/linkedin-posts/topics.md` (or `$LINKEDIN_POSTS_DIR`) for the next topic, takes facts only from his real setup, writes in his voice, draws one 1200x1200 image in the series' style and renders it to PNG with `scripts/render_png.sh`. Uses `writing-standard` and `unslop`.

Agent coordination and handoffs (manual):

- [orchestrate](skills/orchestrate/SKILL.md): Claude Code only. An Opus main agent splits work, briefs Sonnet subagents and checks every result. Copy its `agents/*.md` into `~/.claude/agents/` (the skill offers to).
- [coordinator](skills/coordinator/SKILL.md): Claude desktop app (Code tab) or T3 Code. A long-lived session that never does the work itself: it sends each task, fix round and review to a child, checks the results and reports back. Scoped to its own workspace. It detects the host from its tools and reads `hosts/desktop.md` (Claude Code sessions on Sonnet) or `hosts/t3.md` (T3 `delegate_task` children on whatever model T3 picks, product-repo worktrees made by hand), with a brief template per host in `briefs/`. Distinct from `/orchestrate`.
- [bug-hunt](skills/bug-hunt/SKILL.md): Claude desktop app (Code tab) or T3 Code. The session becomes a hunt lead: it learns the project's own verification convention (run skill, end-to-end verification skill, feature map, logins), splits the product into areas and sends each to a child that uses the app as a real person would. It confirms every finding (screenshot, second view, independent repro for blockers and majors) and renders one Markdown file and one self-contained HTML page with every bug, its screenshots and how it affects users today. Report only: no fixes, no causes. `scripts/render_report.py` validates `bugs.json` and writes both reports.
- [handoff](skills/handoff/SKILL.md): write a self-contained handoff to a file and stop; starts no session.
- [handoff-new-session](skills/handoff-new-session/SKILL.md): explicitly requested handoffs through available session tools, with a file fallback.
- [grilling](skills/grilling/SKILL.md): stress-test a plan, decision or idea by questioning it hard.

Codebase health (manual):

- [agent-trust-audit](skills/agent-trust-audit/SKILL.md): rate a repository out of 10 on seven layers of agent trust (codebase shape, static analysis, testing, formal methods, runtime, the feedback loop, agent judgment), with the evidence per layer, a weighted overall score and the fixes that move rules up the pyramid. `scripts/trust_scan.py` collects the evidence in any language (configs, type-aware and custom lint, boundaries, test kinds, property, fuzz and mutation tooling, observability, CI and hook steps, soft gates, suppressions, agent rule files) without running anything; `references/rubric.md` holds the score anchors and weights. One repository or a folder of repositories.
- [test-audit](skills/test-audit/SKILL.md): grade every unit test in a project (one repo or a folder of repos, any of JavaScript and TypeScript, C# and .NET, Python, Dart, Go, Java and Kotlin, Ruby, PHP, Swift) as good, weak, pinned to the implementation, unnecessary, duplicate or flaky, with a keep, fix, merge, split, remove or move action per file. A standard-library script finds the tests, scans for smells, writes briefs for parallel read-only reviewers, compares three repeated runs to catch flaky and always-failing tests, and merges it all into one statistics report.
- [improve-codebase-architecture](skills/improve-codebase-architecture/SKILL.md): scan for deepening opportunities, present them as an HTML report, then work through the one you pick.
- [doc-tidy](skills/doc-tidy/SKILL.md): keep a project's Markdown plans, audits and explainers in order, each with a status from a fixed set.
- [agent-workflow-map](skills/agent-workflow-map/SKILL.md): create, update or check one diagram-first page in `docs/manuals/` showing how a coding agent works a task under a project's rules (instruction files, repo rules, permissions, hooks, auto-mode lists, skills, memory), what physically stops it, and where the rules disagree, with a suggested fix and enforcement level per conflict. `scripts/rules_inventory.py` finds and fingerprints every rule source and flags mechanical conflicts (a branch prefix the permissions rely on but no rule names, missing paths and hook scripts, allow entries for ask-every-time actions), so a re-run rewrites only the sections whose sources changed. Also install `writing-standard`.
- [project-manual](skills/project-manual/SKILL.md): create, update or check a project's pair of searchable HTML manuals (developer and product) in `docs/manuals/`. Each manual records the commit and the code each section came from, so update mode rewrites only the sections whose code changed. Also install `writing-standard`.
- [tune-instructions](skills/tune-instructions/SKILL.md): audit every instruction file, rule master, README, skill, subagent, MCP server, hook and tool manifest an agent meets in a project, against the tools it really has, the host's own prompt and the project's Claude Code and Codex history (where sessions start and edit, corrections, repeated errors, workflows skipped, retired skills still called). Writes one numbered proposal (trims, moves of reference facts into a README checked to be current, pointer lines, skill description fixes, handoffs to `/correct` and `/tune-permissions`) and applies only the items the person picks. `scripts/instr_audit.py` gives the inventory and the history summary; `references/projects/` holds profiles for ClubMatch, Inspection Worx and ERIK.
- [opencode-parity](skills/opencode-parity/SKILL.md): make OpenCode, as run inside T3 Code, obey the same instructions and safety rules as Claude Code in a project. Claude's files stay the only ones a person edits. `scripts/parity.py` audits every layer (instruction files, `CLAUDE.local.md`, `.claude/rules`, `@imports`, ask and deny rules, PreToolUse hooks, MCP servers, manual and switched-off skills, Claude-only wording), writes the machine-local `opencode.json` and a plugin that runs Claude's own hooks for OpenCode (`assets/claude-hooks-bridge/`), and probes a live OpenCode session for the instruction files it loaded. For a project that already generates its OpenCode config (ClubMatch) it reports the gaps for that generator. `references/projects.md` covers ClubMatch, Inspection Worx and ERIK.
- [tune-permissions](skills/tune-permissions/SKILL.md): run periodically in a project to tune what agents may run, in both directions. Scans the project's Claude Code transcripts for permission prompts, refusals and auto-mode classifier calls that always pass (to loosen and speed up), and for risky calls that got through, right blocks, rejected prompts and the user's corrections (to tighten). Proposes allow rules, narrower or removed rules, deterministic hooks (replayed against the project's own history before they ship) and auto-mode sentences, and after one go-ahead updates the Claude settings, hooks, the OpenCode rules made from them, tests, docs and a ledger. For mistakes in how agents write code, use `correct` or `trap-hunt` instead. (Was `loosen-permissions`.)
- [tidy-tmp](skills/tidy-tmp/SKILL.md): one fixed layout for a project's gitignored `tmp/` folder (worktrees, tasks, skills, run, keep), and a report-ask-apply cleanup of finished worktrees and old scratch files. Model can load it, so agents also use it to decide where a scratch file goes.

Verification suites (manual):

- [create-verification-skill-advanced](skills/create-verification-skill-advanced/SKILL.md) and [maintain-verification-skill-advanced](skills/maintain-verification-skill-advanced/SKILL.md): the layered suite (feature map, seed tool, backend end-to-end skill, run decision skill).
- [maintain-cli-tools](skills/maintain-cli-tools/SKILL.md): keep a project's seed and verification tools, and the skills that document them, covering the product as it is now.

Open work: find, store, fix (manual). Three skills find (project-upkeep, trap-hunt, and bug-hunt above), two stores
hold what they find (the issue backlogs in `docs/issues-info-docs/`, kept by maintain-issue-docs, and the trap
register in `docs/traps/register.json`), and backlog-worker fixes from both in one order through the skill that owns
each kind of fix. Traps stay in the register and issues in the backlogs.

- [project-upkeep](skills/project-upkeep/SKILL.md): read what changed in a project since the last pass and log every gap it left (seed data, kept scenarios, the feature map, the suite skills, agent-test's project profile, agent-dev's project file, bugs in the changed code) as rows in `docs/issues-info-docs/`, fixing nothing. `scripts/upkeep.py` lists the changes, runs the mechanical checks and stages rows in each backlog's own columns, skipping gaps already logged; the rows go in through `maintain-issue-docs`' numbering. The fixers above start from those rows. Per-project settings: the `upkeep` section of `.claude/cli-tools.json`.
- [backlog-worker](skills/backlog-worker/SKILL.md): work through a project's open issue rows and open traps in one order (security, tooling, High product rows, traps, the rest), one item per run by default. Each fix goes through the skill that owns that kind of fix, is proved, and closes its row or trap in the same commit. `scripts/worklist.py` prints the ordered list and claims a trap so trap-hunt does not take it at the same time.
- [trap-hunt](skills/trap-hunt/SKILL.md): find and fix traps (drifted copies, magic codes, docs that contradict code, failures nobody hears about, soft CI gates, misleading names, dead config) across every repo of a project. Standard-library scanner with a baseline whose counts only fall and a `diff` mode for branches; each project keeps only `docs/traps/config.json`, `register.json` and `baseline.json`.
- [maintain-issue-docs](skills/maintain-issue-docs/SKILL.md): keep a project's known-issues folder (`docs/issues-info-docs/`) current, one backlog per issue type with outstanding issues only. Builds the folder from scratch or sweeps it: gathers issues from bug hunt runs, tester and review reports, session reports and task notes in `tmp/`, plans and session notes; deletes rows whose fix is merged and rows a redesign or a changed decision made obsolete; a read-only Check mode gives a verdict per row; re-files rows by type; never cites `tmp/`. An organiser only: reads code, git and reports, never runs the app or tests. `scripts/issue_docs.py` scans for sources since the last sweep, lints the backlogs (format, statuses, no done rows, IDs never reused or skipped, no personal data or secrets), lists rows whose cited files changed or were deleted since the row (`stale`), numbers staged rows High first and appends them, archives old reports and lists the links to them, marks a bug hunt run as taken in (`mark-run`), and writes a new folder from a profile. `references/helper-brief.md` is the brief for helpers that read the sources in parallel. Profiles for Clubmatch, ERIK and Inspection Worx.

Skills from [cursor/plugins pstack](https://github.com/cursor/plugins/tree/main/pstack/skills), MIT licence kept in each skill folder (manual). `correct` and `reflect` are adapted (no commits unless asked; real skill paths instead of Cursor paths); `create-formal-verification-skill` has an added note on where files go. The three `principle-*` skills above also come from pstack.

- [correct](skills/correct/SKILL.md): turn a repeated agent mistake into a structural guard (architecture, types, lint, test) instead of another rule.
- [reflect](skills/reflect/SKILL.md): mine a session for lasting lessons and propose edits to the skills it used.
- [bro](skills/bro/SKILL.md): restate the last message in plain language, with no jargon.
- [ketchup](skills/ketchup/SKILL.md): catch the user up on what changed since their last message, with small visuals and every call waiting on them. Uses `bro`'s voice.
- [ketchup-video](skills/ketchup-video/SKILL.md): the same catch-up as a short subtitled video of slides, with the waiting calls as text. Builds on `ketchup`.
- [teach](skills/teach/SKILL.md): explain a change or subsystem plainly so a person understands it. Runs `how` and `why` and writes through `unslop`.
- [how](skills/how/SKILL.md): explain how a part of the codebase works, through one read-only subagent. Its wording names Cursor's subagent type.
- [why](skills/why/SKILL.md): explain why something is built the way it is, from commits and pull request discussions, with inferences marked.
- [unslop](skills/unslop/SKILL.md): remove AI writing patterns from text, by numbered rule.
- [create-formal-verification-skill](skills/create-formal-verification-skill/SKILL.md), [maintain-formal-verification-skill](skills/maintain-formal-verification-skill/SKILL.md) and [statechart](skills/statechart/SKILL.md): model-check concurrency and state rules with TLA+ and keep the model true to the code. `statechart` installs TLC with `mise` on first run (or set `TLA2TOOLS` and `JAVA`).

Tools and diagnostics (manual):

- [session-report](skills/session-report/SKILL.md): type `/session-report` at the end of a session and it writes one HTML page, in the workspace's `tmp/keep/session-report/`, of everything the session achieved: what users see before and now, with every screenshot in a click-through slideshow. It covers the whole chain (sessions this one was handed over from, and every child, hand-off and fork under them), works only from past history (transcripts, the desktop app's session records, read-only git) and runs nothing. `scripts/collect.py` gathers the evidence and copies the screenshots into the kept folder; `scripts/render.py` validates `report.json` and writes the page. A second run in the same chain brings the same page up to date.
- [archive-session](skills/archive-session/SKILL.md): type `/archive-session` to close a desktop app session and every session it started. `scripts/preflight.py` reads the session records, transcripts and git state (read-only) and lists what is unfinished: unanswered questions, unfinished task lists, uncommitted or unpushed work, open PRs, running servers, agent-test sessions and agent-dev runs. While anything is pending the skill refuses to archive and lists it; once clear, or once the user agrees, it stops the family's test sessions through agent-test's own commands, removes worktrees the family made that hold no unsaved work, archives the children and then the session. It never deletes branches, documents, pages or artifacts, and never discards changes.
- [timesheet-report](skills/timesheet-report/SKILL.md): type `/timesheet-report 17 Nov` and it writes a timesheet entry of what the user worked on that day, grouped by project and worded as the user's own work for their employer. A standard-library script lists the day's Claude Code prompts per project and session; the skill turns them into plain-English bullets with no AI or tool talk.
- [client-page](skills/client-page/SKILL.md): host an HTML page on your own Cloudflare site at a private link, with optional anonymous saved answers.
- [slack-digest](skills/slack-digest/SKILL.md): read channel history with an existing token; private user maps stay outside the repo.
- [tappable-backups](skills/tappable-backups/SKILL.md) (manual): back up, check, restore and put back the local files Git does not keep (env files, keys, client material, `tmp/keep`, Claude memory and settings, the agent-dev and agent-test set-up) for every Tappable workspace and the home folder. Runs the `./hub` command in `~/tappable-repos/tappable-backups` (remote `jogi47/back-tap`), whose README holds the new-Mac restore steps. The backup password stays in the macOS Keychain.
- [read-backend-trace](skills/read-backend-trace/SKILL.md) (manual): read backend trace recordings from agent-test or the older standalone tracers, with a profile per project (ClubMatch, InspectionWorx, ERIK).
- [read-browser-trace](skills/read-browser-trace/SKILL.md) (manual): read SlideTrace browser recordings from agent-test or the Chrome extension, with a profile per project (ClubMatch, InspectionWorx, ERIK).
- [read-mobile-trace](skills/read-mobile-trace/SKILL.md) (manual): read Flutter mobile traces from agent-test or the older emulator tracer, with a profile per project (InspectionWorx, ClubMatch).
- [defuddle](skills/defuddle/SKILL.md): extract clean Markdown from web pages with the Defuddle CLI.
- [video-context-transcriber](skills/video-context-transcriber/SKILL.md): turn local video or audio into transcript and frame context bundles.
- [wizard](skills/wizard/SKILL.md): generate an interactive bash wizard for steps only a human can do.
- [tutor](skills/tutor/SKILL.md): teach the user a new topic over several sessions, keeping a mission, short HTML lessons, reference sheets and learning records in `tmp/keep/tutor/<topic>/` of the current repository (ignored through `.git/info/exclude` if needed), or `~/tutor/<topic>/` outside one. From [mattpocock/skills](https://github.com/mattpocock/skills) (`teach`), renamed because `teach` here explains code changes. MIT licence kept in the skill folder.

Security:

- [security-audit](skills/security-audit/SKILL.md): read-only security audit of a web product the user owns, outside in. Checks transport, headers, cookies, the client bundle and storage, the API surface and the third-party back end, then reports each weakness with the evidence, how it would be used and the smallest durable fix. Holds the authorisation gate, safe-testing limits (no other tenant's data, bounded traffic, no secrets in the report), a per-layer probe list, `scripts/passive_scan.sh` for the no-account half and `scripts/render_report.py` for a self-contained HTML report. Use for a security audit, scan, penetration test, vulnerability report or 360 review of a site or API, and for making that check repeatable per product.

## Global hooks

[hooks/](hooks/README.md) holds the Claude Code hooks that apply on every project (today `block-dangerous-git.sh`), linked from `~/.claude/hooks/`.

## Link a skill on this machine

Link a skill from both global folders (replace `<name>`):

```sh
ln -s ~/playgrounds/da-skills/skills/<name> ~/.claude/skills/<name>
ln -s ~/playgrounds/da-skills/skills/<name> ~/.agents/skills/<name>
```

To retire a skill, remove both symlinks, move its folder to `skills/retired/` with `git mv`, add `disable-model-invocation: true` and the Codex policy in `agents/openai.yaml`, and update [skills-status.md](skills-status.md). Restart your agent afterwards.

## Install with the skills CLI

On another machine, install named skills with the `skills` CLI. Set `AGENT` to its installer ID first. Name the skills you want: `--skill '*'` would also install retired skills.

```sh
npx skills add jogi47/da-skills --skill tdd --agent "$AGENT" --global --yes
```

Install into the current project instead:

```sh
npx skills add jogi47/da-skills --skill tdd --agent "$AGENT" --yes
```

List the skills in this repo:

```sh
npx skills add jogi47/da-skills --list
```

Update one global skill:

```sh
npx skills update tdd --global --yes
```

List installed skills:

```sh
npx skills list
```

Remove one skill:

```sh
npx skills remove tdd --agent "$AGENT" --global --yes
```

Restart your agent after installing, updating or removing.

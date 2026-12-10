---
name: fast-feedback-loop
description: How a coding agent keeps its edit-check loop fast without lowering quality, in any repository and any language. While working on a bug fix or feature, run only the checks the change can reach (the affected unit tests, lint and type checks on the changed files, the one failing test after a failure), widen when a shared file changes, and run every full suite once on the final commit before a PR or hand-off. Includes an audit script that reads one repository or a folder of repositories and lists what to change on the repository side (rule-file lines, scoped test scripts, a selection helper, watch-mode traps, tests a selection would miss, a reminder hook) so agents can loop faster. Use at the start of any implementation or bug-fix task, before running tests, lint, type checks or builds while working, before declaring a task done, and when asked to make agents work faster in a repository or to audit its test loop.
disable-model-invocation: true
---

# Fast feedback loop

An agent's working time goes mostly on waiting: for a test run, a build, a server, a model round
trip. The cheapest check that can fail for the change in hand tells you as much as the full suite,
in a fraction of the time. Quality comes from running the right checks at the right moment and from
one complete run at the end, not from running everything after every edit.

Two parts: **the loop** (how to work, every task) and **the audit** (what a repository should change
so the loop is easy and safe there).

## Project rules come first

Before the first check, read the repository's own rule files (`CLAUDE.md`, `CLAUDE.local.md`,
`AGENTS.md`, `.cursor/rules`, `.github/copilot-instructions.md`, a workspace file above the repository
if the session started there) and its `README`, manifest and test config. If the project names a
selection helper, a scoped script or a test profile, use it: that is the project's profile for this
skill, and it wins over the generic commands here. This skill fills the gaps the project leaves.

## The loop

### 1. Know the commands before the first edit

Find, once per task: the full test command, the scoped form of it, the lint and type-check commands,
and how long the full suite takes (read it from the CI log or a recent run; time it once if nothing
says). A 20-second suite needs less care than a 15-minute one. `references/selection-by-stack.md`
lists the scoped form for each common runner.

### 2. Pick the narrowest check that can fail

| Moment | Run |
| --- | --- |
| After each edit | The tests the uncommitted change can reach, plus lint and type checks on the changed files only |
| A test just failed | That one test (file, name filter or line), until it passes; then the scoped set again |
| Writing a new test | The new test alone, and see it fail first for the reason you expect |
| Before each commit | The tests the whole branch can reach (against its base), plus scoped lint and types |
| Once, before a PR or hand-off | Every full suite the repository has (unit, lint, types, build), on the final commit |
| Slow layers (end-to-end, device, integration against real services) | Only the scenarios that cover the touched feature while working; the wider set once at the end, or as the project's rules say |

Never start a runner in watch mode from an agent shell: it never exits. Use the runner's single-run
flag (`CI=true`, `--watchAll=false`, `vitest run`).

### 3. Widen when the change reaches everything

A scoped run is only as good as the selection. Run the full suite of that kind straight away, not at
the end, when the change touches something every test depends on:

- the manifest or lock file (`package.json`, `pubspec.yaml`, `go.mod`, `Cargo.toml`, `pyproject.toml`);
- test configuration and global setup (`jest.config.*`, `vitest.config.*`, `setupTests.*`,
  `conftest.py` at the root, `flutter_test_config.dart`, `tsconfig.json`);
- shared test helpers, fixtures or factories;
- generated code and its source (schemas, `.arb` and other localisation sources, protobufs);
- a rename, move or deletion of a widely imported module;
- code reached by reflection, dependency injection or string lookup that no import graph shows.

Tests that read source files as text (a scanner that greps every route, a contract test that parses a
folder) are invisible to an import graph. Run them whenever source changes.

### 4. Treat a suspicious selection as a finding

- **Nothing selected for a source change.** Either the code has no test, or the selection missed it.
  Check which. If there is no test and the change is behaviour, write one; otherwise say in your
  report that the change is untested.
- **A test passes alone and fails in the full run** (or the reverse). It shares state with another
  test. Report it; do not retry until it passes.
- **A flaky failure.** Rerun that test alone once. If it passes, report it as flaky with both
  outputs. Never hide it by rerunning the suite until green.

### 5. Keep the rest of the loop cheap

- Batch independent reads and searches into one step; do not read a file you have already read unless
  it changed.
- Never `sleep` while waiting for a server or job: poll the condition with a timeout (a readiness URL,
  a log line, a file).
- Run anything longer than about two minutes in the background and keep working.
- Reuse a server, emulator, database or test world that is already running and right for the task
  instead of starting another.
- Check at the lowest layer that proves the point: a unit test before an API call, an API call
  before a browser click. Use the browser or device for what only they can show.

### 6. Finish with the full run, and say what ran

Before declaring the task done, opening a PR or handing off, run every full suite on the final commit
and read the results. A scoped green run is not proof that the whole repository still passes. In the
report or plan, name each command, its scope (scoped or full) and its result. Never write "tests
pass" for a scoped run without saying it was scoped.

Skip the final full run only when the project's rules say CI is the gate for it, and then say so.

## The audit

Use when asked to make agents faster in a repository, to review its test loop, or when the loop
above was hard to follow there (no scoped command, a runner that hangs, nothing telling agents what
to do).

### 1. Run the script

```bash
python3 <skill>/scripts/loop_audit.py <path>               # one repository, or a folder of repositories
python3 <skill>/scripts/loop_audit.py <path> --json        # machine output
python3 <skill>/scripts/loop_audit.py <a> <b> --out report.md
```

Given a folder that is not itself a project, it audits each child repository and also reads the
folder's own rule files, helpers and hooks, so it can tell guidance that lives only in a parent
workspace (which a session opened inside the repository never sees). It reads files only; it runs no
tests and changes nothing.

Per repository it reports the stack, the test runners, the number of test files, whether the runner
can select related tests by itself, and findings:

| Id | What it means |
| --- | --- |
| L1 | No rule file tells agents to run only affected tests while working and the full suite once at the end (or only a parent workspace does) |
| L2 | The test command enters watch mode, so an agent's run never ends |
| L3 | The runner cannot select related tests and the repository has no helper that does |
| L4 | The runner can select related tests but no script exposes it, so agents fall back to the full command |
| L5 | Tests read source as text: a selection by import graph misses them |
| L6 | Files that should make any selection run the whole suite (setup, config, lock files) |
| L7 | Lint or type checks have no cache or incremental mode |
| L8 | No CI runs the tests, so the agent's final full run is the only gate |
| L9 | No hook reminds an agent that ran a full suite mid-task |
| L10 | No tests at all: nothing to select, and the loop has no automatic check |

Each repository also gets suggested rule-file lines written with its own commands.

### 2. Judge the findings

The script reads patterns. Before recommending anything, check each finding against the repository:
open the test config, look at a test file, read the CI file. Drop what does not apply and say why.
Weigh by payoff: suite length times how often agents run it. A finding on a 10-second suite is
usually not worth a helper; a missing rule line always is, because it costs one sentence.

### 3. Recommend, in this order

`references/repo-changes.md` has the detail and templates for each.

1. **Rule-file lines** in each repository's own rule file (not only in a parent workspace): the scoped
   command, the failing-test command, the full command, and when each runs. Cheapest and largest
   gain.
2. **Fix watch-mode traps**: a single-run test script, or the flag in the rule line.
3. **A scoped script** (`test:related`, `test:changed`) where the runner selects natively.
4. **A selection helper** where it does not (import graph from changed files back to tests, with
   run-all triggers and always-run scanner tests), only when the suite is slow enough to repay it.
5. **Enforcement**, for repositories where agents keep running the full suite anyway: a non-blocking
   hook that notes a full run on a dirty tree, then a CI check.
6. **Lint and type caches** (`eslint --cache`, `tsc --incremental`, `dmypy`).

Respect the project's own constraints: some projects forbid a repository's files from naming tools
that live outside it, keep agent rules out of the repository, or require a plan before changes.
Write recommendations that fit them.

### 4. Deliver

Present the findings and recommendations to the user as a list per repository, with the evidence
(file and line) for each. Make the changes only when the user asks; follow the project's rules for
where rule files and plans live.

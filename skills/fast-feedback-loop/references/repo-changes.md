# Repository changes that make the loop fast

In order of payoff for effort. Each item says when it is worth doing and what to write.

## 1. Rule-file lines (always)

Agents follow what their rule file says. If it names only `npm test`, they run the full suite after
every edit. Put the loop in each repository's own rule file, the one a session opened inside that
repository loads. Guidance that lives only in a parent workspace reaches sessions started there and
no others.

Template (fill in the repository's own commands):

```markdown
## Tests while working

- After each edit, run only the tests your change can reach: `<scoped command>`.
- When a test fails, rerun only that test: `<one-test command>`.
- A change to <run-all files> reaches every test: run the full suite then.
- Run the full suite (`<full command>`) once, on the final commit, before opening a PR or handing off,
  and say in the PR which commands ran.
```

Name the single-run form in every command (`CI=true`, `vitest run`) if the default watches.

If the project forbids a repository's files from naming tools that live outside it, use the runner's
own commands in the repository's file and keep any workspace helper in the workspace's file.

## 2. Watch-mode traps (always, when present)

A test script that watches (`react-scripts test`, `jest --watch`, bare `vitest` in a terminal) hangs an
agent until a timeout. Either add a single-run script (`"test:ci": "react-scripts test --watchAll=false"`)
or name the flag in the rule line. Prefer the script when CI uses the same command.

## 3. A scoped script (cheap, where the runner selects natively)

```json
"test:related": "jest --findRelatedTests --passWithNoTests",
"test:changed": "jest --changedSince=origin/main --passWithNoTests"
```

Vitest: `"test:related": "vitest related --run --passWithNoTests"`. Agents pass the changed files after
`--`. One script name across repositories helps agents that work in several.

## 4. A selection helper (where the runner cannot select, and the suite is slow)

Worth it when the full suite takes more than about a minute and agents run it often. Requirements:

- **Input**: files that differ from a base (merge base of the base branch and HEAD), plus untracked
  files; a mode for uncommitted changes only (the slice in hand).
- **Selection**: follow the import graph backwards from each changed file to the test files that reach
  it. A changed test file selects itself.
- **Run-all triggers**: the manifest, lock file, test config, global setup, shared helpers. Print why
  the whole suite ran.
- **Always-run tests**: tests that read source as text (they glob, `readFileSync`, `File(...)`), run on
  any source change.
- **Output**: what was selected and what reached each test (`--list`), the command it runs, and the
  runner's exit code; `0` with a clear message when nothing needs to run.
- **Tests for the helper itself**, including a deleted file, a renamed file and a scanner test.

Keep it in the repository if the project allows; otherwise in the workspace, with the rule line in
the workspace file.

## 5. Enforcement (when agents keep running the full suite anyway)

A non-blocking hook after a shell command: when the command was a full suite and the working tree has
uncommitted changes, add a note naming the scoped command. It says nothing on a clean tree, which is the
usual state for the final run. Never block: the run already happened, and the final full run is wanted.

The other half is a CI check that runs the full suite on every PR, so the final run is never skipped
for good.

## 6. Lint and type caches

- ESLint: `--cache` (writes `.eslintcache`; gitignore it).
- TypeScript: `"incremental": true` in `tsconfig.json`, or project references with `tsc -b`.
- mypy: the daemon (`dmypy run`).
- Flutter and Dart: `analyze` on the changed paths while working, the whole package at the end.

## 7. Test-suite health (separate task)

Slow, flaky or order-dependent tests make every loop slower. Fixing them is its own task; the audit
only reports what it sees (no tests, scanners, missing CI). A project-wide test review belongs to a
test-audit skill or a plan of its own.

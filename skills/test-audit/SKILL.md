---
name: test-audit
description: Audit a project's unit tests and report statistics: how many are good, weak, pinned to the implementation, unnecessary, duplicate or flaky, and what to keep, fix, merge, split, remove or move to lint, plus which groups of example tests should become property-based tests and how many examples each would replace once mutation testing proves the guard is kept, so that every test that runs on CI protects behaviour and guides coding agents. Language-neutral (JavaScript and TypeScript, C# and .NET, Python, Dart and Flutter, Go, Java and Kotlin, Ruby, PHP, Swift) and works on one repo or a folder of repos. A standard-library script finds the test files, counts tests, scans for smells, splits the work into slices with ready briefs for parallel read-only reviewers, compares three repeated suite runs to catch flaky and always-failing tests, and merges everything into one report. Use when asked to evaluate, audit, grade or clean up a project's unit tests, to find flaky, weak, redundant or unnecessary tests, or for test-quality statistics before planning a clean-up.
disable-model-invocation: true
---

# Test audit

The output is one statistics report for the whole project: per repo, how many unit tests are good and how many are weak, pinned to the implementation, unnecessary, duplicate or at risk of flaking; what each file needs (keep, fix, merge, split, remove, move to lint); which groups of example tests would be better as property-based tests, and how many examples those properties would replace; which tests failed or flipped across three real runs; and how much of the verdict was read rather than inferred. It is the input to a clean-up plan, not the clean-up itself.

Why the bar is high: unit tests run on every CI build and every agent change. A good test tells an agent what the code promises, fails when that promise breaks, and stays green through a refactor that keeps behaviour. A test that does none of that costs run time and attention on every build and protects nothing. The rubric that turns this into categories is [references/rubric.md](references/rubric.md); read it before judging any test.

Why property tests get their own verdict: for deterministic logic with a large input space (money, dates, ranking, parsing, validation, state transitions), one property that states a rule for every input, with a library generating and shrinking the inputs, guards more than a dozen hand-picked examples and finds the edges nobody wrote down. That is why the audit looks for them and counts the examples they would replace. They are not better everywhere: UI, wiring and outside-call tests, single literal requirements and tiny input spaces stay as examples. And a property never removes examples on the reviewer's word: anchor examples and past-bug examples stay, and the rest go only after mutation testing shows the new suite catches every break the old one caught. The rubric's "Property-test candidates" section holds those rules.

## The script

`scripts/test_audit.py`, Python 3 standard library, no install. Call it by full path from anywhere: `python3 <this skill>/scripts/test_audit.py <command> --root <project>`. Every command writes to `--out`, which defaults to `<root>/tmp/skills/test-audit/<date>/` (the `tidy-tmp` layout; make sure `tmp/` is gitignored, or pass `--out` to a scratch folder).

| Command | Does | Writes |
|---|---|---|
| `inventory [--include-integration]` | Finds every git repo under the root (or the root itself), its stack, its unit test files and test counts. Files under e2e, integration, functional, smoke or similar folders are counted apart and not audited unless asked. | `inventory.json` |
| `scan` | Per-file smell signals: skipped and todo tests, tests that run only in some environments, "expected to fail" labels, tests that open source files and search their text, real sleeps, real clock, unseeded randomness, raised timeouts, loose assertions, mock-call assertions, snapshots, DOM-structure queries, real I/O, files with no assertion, repeated test titles. Also property-test leads: example tables (`it.each`, `[Theory]`, `parametrize`, case loops), files that already use a property library, and a `pbt_lead` score (0 for UI test files). Prints the highest-risk files and the strongest property-test leads. | `signals.tsv`, `duplicate-titles.json` |
| `slices [--max-tests 900] [--max-files 120]` | Splits each repo's files into review slices and writes one filled-in brief per slice from [references/reviewer-brief.md](references/reviewer-brief.md), each listing its riskiest files and its strongest property-test leads first. | `slices/`, `briefs/`, `slices.json` |
| `commands` | Prints, per repo, a run command with machine-readable output (JUnit XML, TRX, Jest or Vitest JSON, Flutter JSON, `go test -json`). | `runs/` folder |
| `compare` | Reads `runs/<repo>-<n>.<ext>` and lists, per suite, tests that always fail, tests that flipped between runs, `todo` tests that fail but cannot fail the build, skipped tests, and (Jest or Vitest JSON) inventoried files no run executed. | `runs.json` |
| `aggregate [--top 25]` | Merges the reviewers' TSVs, the run results and the confidence figures into the report, with a property-test section (candidate files, tests replaceable, properties to add, net change, the rules proposed). Flags any TSV row whose categories do not add up, or whose `pbt_replace` exceeds its tests or has no property. | `report.md`, `stats.json` |

Test counts are definitions: a parameterised test (`it.each`, `[Theory]`, `@pytest.mark.parametrize`, a loop that generates tests) counts once. The runtime count from `compare` is higher; say so when both appear.

## Steps

1. **Learn the project.** Look for a project profile in [references/projects/](references/projects/README.md) that matches the project and read it first; it holds facts earlier audits found (suites, seeds, tools, where the report goes, traps) and wins over this skill's defaults where they differ. Then read the agent rule files (CLAUDE.md, AGENTS.md, repo rule files) for the test conventions, where tests live, how they run (scripts, Node or SDK versions, helper wrappers) and how CI runs them. Note anything the project's own rules say about test style; reviewers judge against those too.
2. **Inventory.** `inventory`. Inside a git repo it lists files through git, so worktree copies (`.claude/worktrees`), build output and other ignored folders are not counted again. A JS monorepo (`pnpm-workspace.yaml` or `package.json` workspaces) gets one row per package, each with its own stack; the repo row keeps what no package owns (root scripts, infra). Check the table against reality: spot-check one file per repo for the count, and add `--include-integration` only if the user asked for integration tests as well. A repo with no tests, or one whose tests never run on CI, is a finding in itself.
3. **Start the repeated runs, in the background.** `commands`, then run each repo's suite three times in one background script, writing `runs/<repo>-1`, `-2`, `-3`. Use the project's own test command and environment; change only the reporter and the output path. Run suites one after another, not in parallel, unless you want to stress them (say which you did: load makes timing flakes more likely, which is useful, but report it). Record the load average (`uptime`) with the runs: reviewer agents reading at the same time can push it high enough to cause timeouts that are not the tests' fault.
   - **Build first.** In a monorepo, a package that imports another through its build output (`main` pointing at `dist/`) tests against whatever was last built. Build those packages before the first run (the repo's `build` task, or `pnpm --filter <pkg> build`). If a run fails with missing exports ("is not a function", "has no exported member"), suspect a stale build before a broken test: rebuild, run again, and report the trap, because agents hit it too.
   - Name run files `<tag>-<n>.<ext>`, where `<tag>` is the inventory row with `/` turned into `-` (`apps-api-1.json`), so `compare` can match runs to the inventory.
4. **Scan.** `scan`. Read the signal table, the top of the risk list and the property-test leads. Signals are leads for reviewers, never verdicts. Note which property-test and mutation-testing libraries each stack could use (rubric, "Libraries") and whether the project already has any.
5. **Review in parallel.** `slices`, then start one read-only reviewer agent per slice, all at once, each given its brief file as the prompt. Keep the agent count to what the session allows (merge small repos into one agent if needed). Reviewers write `reviews/<slice>.tsv` and `reviews/<slice>.md`. While they work, do nothing that duplicates them.
6. **Compare runs.** When the runs finish, `compare`. Any test that flipped is a proven flaky test, whatever a reviewer called it. Tests that always fail on the main branch, and `todo` tests that fail, go to the top of the report.
   - **Never ran.** With Jest or Vitest JSON, `compare` also lists `never_ran`: test files the inventory found that no run executed. Most sit outside the runner's include pattern (a `.test.ts` where the config includes only `*.spec.ts`) and have never run anywhere; report them with the failures. Drop files another runner owns (a Playwright spec inside a Vitest package).
   - **Skips by environment.** The `conditional_skip` signal marks tests that run only in some environments (`it.runIf(!process.env.CI)`, a guard on an optional sample file, `pytest.mark.skipif`). Find out where each runs: a test that skips on CI protects only the machines that run it locally, and one gated on a git-ignored sample runs nowhere on a fresh clone. Also list suites that no CI pipeline or hook runs, and opt-in suites (an e2e behind an env flag) that may have gone stale.
7. **Aggregate and check.** `aggregate`. Fix any "categories do not add up" or `pbt_replace` rows by asking that reviewer, not by editing numbers. Read each slice's `.md` for the biggest findings and cross-repo patterns.
   - **Challenge the property-test candidates.** For the five largest by tests replaceable, open the code under test and the tests yourself: is the rule real and not a copy of the code, can the generator reach the boundaries the examples pinned, are anchor and past-bug examples kept? Cut any that fail and say how many you cut. A reviewer's count is an estimate; reporting it as proven is the mistake this step prevents.
8. **Report** (format below). Publish it as a page or document when the user's setup prefers one; otherwise give it in the reply and point to `report.md`.
9. **Save the profile.** If the project had no profile, this was its first audit: create `references/projects/<project>.md` from the template in [references/projects/README.md](references/projects/README.md) and add it to that file's list. Shape it to what helps the next audit of this project most (add headings the template lacks, drop ones that say nothing), and fill it with what this run had to discover: the suites and their commands, how property tests are seeded, which tools exist, where the report went, and every trap that cost time. If a profile already existed, correct what was wrong in it and add what was new, with the date. Keep secrets, credentials and personal data out.

## The report

Lead with the statistics, because the user plans from them:

1. **Statistics table** from `report.md`: per repo files, tests, each category, good %, files read in full, and a total row.
2. **What needs doing**: tests to remove, rewrite, fix for timing, and decide on (disabled or todo); file actions per repo.
3. **Confidence**: how many tests were judged from titles and signals only. State plainly that their good count is an upper bound. Never present a scan-only verdict as read.
4. **Runs**: always failing, flipped, failing todo. Name each one.
5. **Property-test candidates**: per repo, candidate files, example tests replaceable, properties to add and the net change; then the strongest candidates, each with its rule, the tests it covers, the examples it keeps and the mutation check that would prove it. Say plainly that removal waits for that proof, and name any existing property tests and their problems.
6. **Main problems, ranked**, each with the repos it affects, a count and one example file. Typical ones: tests that search source text (move to lint), internal query or mock-call assertions, real clock and sleeps, raised timeouts hiding a slow render, stale "expected to fail" labels, wording-only tests, untested critical paths.
7. **Suggested order** for the clean-up, cheapest and most protective first: red tests on the main branch and suites CI never runs; known defects hidden as todo; flaky causes in shared setup; moving source-text checks to lint; deleting unnecessary and duplicate tests; converting property-test candidates (add the property and a mutation baseline first, remove the replaced examples only once the score holds), which also fixes the weak and pinned tests inside those groups; rewriting the remaining pinned and weak ones; filling gaps in critical paths.
8. Where the per-file detail lives (`reviews/*.tsv`, `reviews/*.md`, `report.md`).

## Rules

- Read-only on the product. The audit never edits, stages or commits a test; the clean-up is a separate, planned piece of work.
- Every category count comes from a reviewer's reading or, where marked `scan`, from titles and signals. Say which, per repo.
- Three green runs do not prove a suite is free of flakes; one flip proves a flake. Say both.
- A failing test on the main branch is reported as a failure, not as flaky, and before anything else.
- A source-text test that guards a real rule (security, architecture) is MOVE, not REMOVE: the rule is kept, in lint or a static check step.
- A property-test candidate is a proposal with an estimate. The report never says examples "can be deleted" without the condition: anchor and past-bug examples kept, and a mutation score at least as good as the old suite's.
- Do not trust "expected to fail", "known bug" or skip labels: check the run results and say which are stale.
- Keep to the project's own rules on where scratch files, reports and plans go; the default output folder is only a default.
- Keep this skill project independent. A fact that holds for one project goes in its profile under `references/projects/`, never in the skill, rubric, brief or script. Step 9 creates or updates the profile after every audit.

## Related skills

Skills marked manual cannot be loaded with the Skill tool: read `~/.claude/skills/<name>/SKILL.md` instead.

- `principle-test-behavior-not-implementation` (manual): the principle the rubric applies.
- `tdd` (manual): how the rewritten tests should be written.
- `agent-proof-architecture`: where moved source-text checks belong (lint, static baseline, CI gates).
- `trap-hunt`: traps beyond tests (soft CI gates, drifted copies).

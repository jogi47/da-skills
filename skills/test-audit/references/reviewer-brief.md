# Reviewer brief

`test_audit.py slices` fills in this template once per slice and writes it to `<out>/briefs/<slice>.md`. Give each brief to one read-only reviewer agent, all in parallel. Everything below the marker is the brief; the placeholders in braces are filled by the script. Edit the wording here, not in the generated briefs.

<!-- BRIEF START -->
You are auditing unit tests. Read-only: never edit, stage or commit anything in the repo. Write only the two output files named below.

Repo: {REPO_PATH} (stack: {STACK}). Slice {SLICE_ID}: {N_FILES} test files, about {N_TESTS} test definitions, listed one per line (relative to the repo) in {FILE_LIST}.

Before you start, read the repo's agent rule file if it has one (CLAUDE.md, AGENTS.md, CLAUDE.local.md, .github/copilot-instructions.md) and its test setup (test config, global setup files, shared test helpers), so you judge the tests against the project's own conventions.

Goal: the owner wants every unit test to earn its CI run. A test must guide an agent (it says what the code promises), fail when behaviour breaks, and survive refactors that keep behaviour. Weak, pinned, unnecessary, duplicate and flaky tests waste every run.

Rubric: read {RUBRIC} before starting. Summary: judge each test with two imagined edits. (1) Break the behaviour: if the test still passes it is WEAK. (2) Change internals, keep results: if it fails it is IMPL_PINNED. Also UNNECESSARY (constants, library, trivial code, non-requirement wording, dead code), DUPLICATE (name the twin), FLAKY_RISK (real clock, sleeps, raised timeouts, randomness, ordering, shared state, real I/O). Pick the worst category per test; per-file counts must add up to the test count. Disabled, todo and focused tests also go in `skipped`.

Leads from the scanner: {SIGNALS} has one row per file (filter to repo `{REPO}`) with counts of skip/todo, source-as-text reads, real sleeps, real clock, loose assertions, mock call assertions, DOM-structure queries, raised timeouts, real I/O and repeated titles. A signal is a lead, not a verdict: a mock assertion on what the payment provider receives is GOOD. Highest-risk files in your slice, read these fully first:
{RISKY}

Method (few wide steps; batch reads):
1. Read every file in the slice at least far enough to classify each test from its title and its assertions. Read fully the risky files above and any file whose tests you cannot classify from a skim.
2. For duplicates, search the rest of the repo's tests for the same behaviour before you call it unique.
3. Check git history for flake fixes touching your files: `git log --oneline -i -E --grep='flak|timeout|intermittent|clock|freeze|retry'` on the slice's paths. A file that needed a timing fix before is a FLAKY_RISK candidate; find the root cause. Commit subjects often miss the keywords, so also search the diffs of the test config and setup files: `git log --oneline -G'[Tt]imeout|retry|useFakeTimers|setSystemTime' -- <test config> <setup file>`.
4. Check the runner config's include and exclude patterns and any `runIf`, `skipIf` or env-gated test: a file the pattern misses, or a test that skips on CI, goes in `skipped`, with a note saying where (if anywhere) it runs. Read the shared test helpers (fake API, render helpers) for doubles that fail open on an unmatched call.
5. Be honest about coverage: `read` is `full` (read every test), `partial` (titles and assertions) or `scan` (titles and signals only). Never mark a file GOOD with `read=full` unless you read it.

Output, both required:

A) {OUT_DIR}/{SLICE_ID}.tsv, tab-separated, this exact header, one row per file:
`file	tests	good	weak	impl_pinned	unnecessary	duplicate	flaky_risk	skipped	action	read	note`
`tests` is the number of test definitions in the file (a parameterised test counts once). good + weak + impl_pinned + unnecessary + duplicate + flaky_risk = tests. `action` is KEEP, FIX, MERGE, SPLIT, REMOVE or MOVE. `note` is one short line naming the main problem (for example: "asserts call count on internal helper; reads service source as text").

B) {OUT_DIR}/{SLICE_ID}.md:
- totals per category and per action, and how many files were read full, partial or scan;
- the 10 worst files and why;
- 3 to 8 examples per bad category as `path:line` with 1 to 3 quoted lines;
- duplicate clusters (each file and its twin);
- flaky risks ranked by likelihood, each with its root cause and fix;
- stale labels ("expected to fail" that now passes) and known defects parked as todo or skip;
- patterns that repeat across files, each with the rule or lint check that would stop it;
- important behaviour in this area with no test, in at most 5 lines.

Final reply: under 250 words. Totals and the 3 biggest findings. Do not paste the TSV.

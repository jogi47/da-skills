# Reviewer brief

`test_audit.py slices` fills in this template once per slice and writes it to `<out>/briefs/<slice>.md`. Give each brief to one read-only reviewer agent, all in parallel. Everything below the marker is the brief; the placeholders in braces are filled by the script. Edit the wording here, not in the generated briefs.

<!-- BRIEF START -->
You are auditing unit tests. Read-only: never edit, stage or commit anything in the repo. Write only the two output files named below.

Repo: {REPO_PATH} (stack: {STACK}). Slice {SLICE_ID}: {N_FILES} test files, about {N_TESTS} test definitions, listed one per line (relative to the repo) in {FILE_LIST}.

Before you start, read the repo's agent rule file if it has one (CLAUDE.md, AGENTS.md, CLAUDE.local.md, .github/copilot-instructions.md) and its test setup (test config, global setup files, shared test helpers), so you judge the tests against the project's own conventions. Project profiles sit beside the rubric in its `projects/` folder; if one matches this repo, read it too. It names the project's known test setup and traps, and it wins over this brief where they differ.

Goal: the owner wants every unit test to earn its CI run. A test must guide an agent (it says what the code promises), fail when behaviour breaks, and survive refactors that keep behaviour. Weak, pinned, unnecessary, duplicate and flaky tests waste every run.

Rubric: read {RUBRIC} before starting. Summary: judge each test with two imagined edits. (1) Break the behaviour: if the test still passes it is WEAK. (2) Change internals, keep results: if it fails it is IMPL_PINNED. Also UNNECESSARY (constants, library, trivial code, non-requirement wording, dead code), DUPLICATE (name the twin), FLAKY_RISK (real clock, sleeps, raised timeouts, randomness, ordering, shared state, real I/O). Pick the worst category per test; per-file counts must add up to the test count. Disabled, todo and focused tests also go in `skipped`.

Second verdict, property tests: the rubric's "Property-test candidates" section. For each group of tests that would be better as one property (deterministic code, several tests of the same function with different inputs, a rule that holds for every valid input), estimate how many example tests the properties would replace once anchor examples and past-bug examples are kept, and how many properties you would add. This is separate from the category: a GOOD test can be a candidate. Be strict: a rule that repeats the implementation or only says "does not throw" is not a property worth proposing, and UI, wiring and outside-call tests are almost never candidates. Pure logic that matters but has few tests can also be a candidate, with `pbt_replace` 0. Also judge any existing property tests (seed, run count, generator boundaries, re-implemented oracles); look for a suite-wide seed in the shared setup before calling one unseeded, and say whether any job runs them with varying seeds.

Leads from the scanner: {SIGNALS} has one row per file (filter to repo `{REPO}`) with counts of skip/todo, source-as-text reads, real sleeps, real clock, loose assertions, mock call assertions, DOM-structure queries, raised timeouts, real I/O, repeated titles, example tables, existing property tests and a `pbt_lead` score. A signal is a lead, not a verdict: a mock assertion on what the payment provider receives is GOOD. Highest-risk files in your slice, read these fully first:
{RISKY}

Strongest property-test leads in your slice (example tables and long runs of tests on logic, not UI), read these fully too:
{PBT_LEADS}

Method (few wide steps; batch reads):
1. Read every file in the slice at least far enough to classify each test from its title and its assertions. Read fully the risky files above and any file whose tests you cannot classify from a skim.
2. For duplicates, search the rest of the repo's tests for the same behaviour before you call it unique.
3. Check git history for flake fixes touching your files: `git log --oneline -i -E --grep='flak|timeout|intermittent|clock|freeze|retry'` on the slice's paths. A file that needed a timing fix before is a FLAKY_RISK candidate; find the root cause. Commit subjects often miss the keywords, so also search the diffs of the test config and setup files: `git log --oneline -G'[Tt]imeout|retry|useFakeTimers|setSystemTime' -- <test config> <setup file>`.
4. Check the runner config's include and exclude patterns and any `runIf`, `skipIf` or env-gated test: a file the pattern misses, or a test that skips on CI, goes in `skipped`, with a note saying where (if anywhere) it runs. Read the shared test helpers (fake API, render helpers) for doubles that fail open on an unmatched call.
5. For each property-test candidate, open the code under test and write the rule down before you count it. If you cannot state the rule in one sentence without restating the code, it is not a candidate.
6. Be honest about coverage: `read` is `full` (read every test), `partial` (titles and assertions) or `scan` (titles and signals only). Never mark a file GOOD with `read=full` unless you read it.

Output, both required:

A) {OUT_DIR}/{SLICE_ID}.tsv, tab-separated, this exact header, one row per file:
`file	tests	good	weak	impl_pinned	unnecessary	duplicate	flaky_risk	skipped	pbt_replace	pbt_props	action	read	note`
`tests` is the number of test definitions in the file (a parameterised test counts once). good + weak + impl_pinned + unnecessary + duplicate + flaky_risk = tests. `pbt_replace` is how many of the file's tests the proposed properties would replace after anchor and past-bug examples are kept (0 when the file is not a candidate; never more than `tests`); `pbt_props` is how many properties you would add. `action` is KEEP, FIX, MERGE, SPLIT, REMOVE or MOVE. `note` is one short line naming the main problem (for example: "asserts call count on internal helper; reads service source as text"), and for a candidate it starts with the rule (for example: "PBT invariant: discounted price within 0..full; 14 price examples -> 1 property + 3 anchors").

B) {OUT_DIR}/{SLICE_ID}.md:
- totals per category and per action, and how many files were read full, partial or scan;
- the 10 worst files and why;
- 3 to 8 examples per bad category as `path:line` with 1 to 3 quoted lines;
- duplicate clusters (each file and its twin);
- flaky risks ranked by likelihood, each with its root cause and fix;
- stale labels ("expected to fail" that now passes) and known defects parked as todo or skip;
- property-test candidates, strongest first, each with: the files and `path:line` range of the tests it covers, the function under test, the rule and its shape (invariant, round trip, oracle, metamorphic, idempotence, model-based, error contract), the boundaries the generator must reach, the anchor and past-bug examples to keep, how many tests it would replace, and the mutants or hand-made breaks that would prove it guards as much as the examples; also groups you considered and rejected, with the reason;
- existing property tests and what is wrong with them, if anything;
- patterns that repeat across files, each with the rule or lint check that would stop it;
- important behaviour in this area with no test, in at most 5 lines.

Final reply: under 250 words. Totals, property-test candidates (tests replaceable, properties proposed) and the 3 biggest findings. Do not paste the TSV.

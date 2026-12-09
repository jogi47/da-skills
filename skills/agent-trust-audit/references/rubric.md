<!-- writing-ok: unleash -->

# Scoring rubric

Score each layer from 0 to 10 against the anchors below. Pick the anchor the evidence matches best,
then move one point up or down for what the anchor does not cover. Write the evidence next to the
score: a path, a count or a config line.

## 1. Codebase shape

| Score | What the repository looks like |
| --- | --- |
| 0 to 2 | Untyped or loosely typed code, no module boundaries, copies of the same logic in several places, legacy APIs still in use beside their replacements. |
| 3 to 4 | A type system in loose mode (`strict` off, `any` or `dynamic` common), some modules, dead code nobody removes. |
| 5 to 6 | Strict types, request and reply shapes checked at the edges, but plain strings for IDs and states, several files over 600 lines, no dead code tooling. |
| 7 to 8 | Strict types plus index and null safety, one shared schema for both sides of each boundary, one path for each state change, dead code found by a tool. A few large files or primitive IDs remain. |
| 9 to 10 | Illegal states cannot be written down (discriminated unions, branded or newtype IDs, exhaustive matches), deep modules with small interfaces, codemods for repo-wide changes, no legacy API left to copy. |

Signals by stack: TypeScript `strict`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`;
Python mypy or pyright strict; C# `<Nullable>enable</Nullable>` with warnings as errors; Kotlin explicit
API mode; Dart strict casts and inference; Rust and Haskell start high; PHP `strict_types=1` everywhere;
Go has no nulls-safety switch, so look at domain types and exhaustive-switch linters. Codemods:
ts-morph, jscodeshift, ast-grep, Comby, LibCST, OpenRewrite, Rector, Roslyn.

## 2. Static analysis

| Score | What the repository looks like |
| --- | --- |
| 0 to 2 | No linter, or one that nothing runs. |
| 3 to 4 | A default linter config and a formatter, run by hand. |
| 5 to 6 | Linter and type check run in CI; no type-aware rules, no boundary rules, many suppressions without reasons. |
| 7 to 8 | Type-aware lint (floating promises, exhaustive switches), import or architecture boundaries, dead code detection, secret and dependency scans, all gating CI. |
| 9 to 10 | All of that plus custom rules for the project's own hazards (tenancy, money, auth), each with tests, and suppressions rare and each with a reason. |

Signals by stack: typescript-eslint `strictTypeChecked`, Biome, oxlint; Ruff, mypy, pyright,
import-linter; golangci-lint with depguard; Clippy with `[lints]`; detekt, ktlint, ArchUnit, Konsist,
Error Prone; .NET analysers with `AnalysisLevel` and NetArchTest; RuboCop, Sorbet, Packwerk; PHPStan,
Psalm, Deptrac; SwiftLint; Dart `analysis_options.yaml`, custom_lint; Credo and Dialyzer;
dependency-cruiser, eslint-plugin-boundaries and `no-restricted-imports` for JavaScript boundaries;
knip, vulture, deadcode, cargo-machete for dead code; Semgrep or CodeQL for custom patterns.

## 3. Testing

| Score | What the repository looks like |
| --- | --- |
| 0 to 2 | No tests, or tests nobody runs. |
| 3 to 4 | Unit tests on helpers; the code that matters (writes, access, state) is untested or mocked away. |
| 5 to 6 | Unit tests plus some integration tests against a real database; no end-to-end check of the main flows. |
| 7 to 8 | Integration tests carry the weight, end-to-end or API-level checks run the main flows, expectations come from the requirements (an access matrix, a contract) rather than from the code. No property, fuzz or mutation testing. |
| 9 to 10 | All of that plus property-based tests on the rules with many inputs (scoring, parsing, state machines), mutation testing showing the tests catch bugs, contract or differential tests between services or against the old system. |

Signals: Playwright, Cypress, Detox, Maestro, XCUITest, Flutter `integration_test`; Testcontainers or a
compose database in tests; fast-check, Hypothesis, proptest, jqwik, FsCheck, rapid, StreamData;
cargo-fuzz, Atheris, Jazzer, Go native fuzzing, Schemathesis; Pact, Spring Cloud Contract; Stryker,
mutmut, PIT, cargo-mutants, Infection, go-mutesting; snapshot tools (Jest snapshots, syrupy, insta,
Verify, ApprovalTests, golden files).

## 4. Formal methods

| Score | What the repository looks like |
| --- | --- |
| 0 to 1 | Nothing. |
| 2 to 4 | Design-by-contract checks or model-based tests on one state machine. |
| 5 to 7 | A TLA+ or Alloy model of the riskiest protocol, kept in the repository, checked in CI or before changes to that area. |
| 8 to 10 | Proofs or model checks on every concurrent, distributed or money-moving core, kept in step with the code. |

Most product repositories score 0 to 2 here and that is correct. Say so in the report and give the
layer a low weight (below) unless the system has concurrency, distribution, consensus, money movement
or safety-critical logic.

## 5. Runtime

| Score | What the repository looks like |
| --- | --- |
| 0 to 2 | Console prints; nobody would know an error happened in production. |
| 3 to 4 | Structured logs and a health check. No error tracking, no tracing, no flags. |
| 5 to 6 | Error tracking with alerts, request IDs through the logs, a kill switch for risky features. |
| 7 to 8 | Tracing and metrics, feature flags for new behaviour, invariants asserted in running code (or as database constraints), staged releases. |
| 9 to 10 | Canary or progressive delivery with automatic rollback, record and replay or deterministic simulation for the hardest bugs, invariant monitors that page someone. |

For a system not yet in production, score what would be live on launch day and say the launch date
in the report. Signals: Sentry, Bugsnag, Rollbar, Crashlytics; OpenTelemetry, Datadog, New Relic,
Application Insights, Prometheus; LaunchDarkly, Unleash, GrowthBook, OpenFeature; Argo Rollouts,
Flagger, deployment slots; Antithesis, madsim, turmoil; VCR, Polly, WireMock recordings.

## 6. Feedback loop

| Score | What the repository looks like |
| --- | --- |
| 0 to 2 | No CI; checks depend on someone remembering. |
| 3 to 4 | CI runs some checks but does not block a merge, or steps are soft (`continue-on-error`, `|| true`). |
| 5 to 6 | CI gates lint, types and tests. Local runs need hand setup; no lockfile or pinned toolchain; the whole suite is the only option. |
| 7 to 8 | Hooks run fast checks before commit and push, a lockfile and pinned toolchain, containers or scripts make a throwaway environment, a way to run only the affected tests, build caching. Some valuable checks still run only locally. |
| 9 to 10 | Every check that matters gates the merge, environments are hermetic and created in one command, scoped loops run in seconds, evals score model output for any LLM feature. |

## 7. Agent judgment

This layer scores how well prose is used, not how much there is.

| Score | What the repository looks like |
| --- | --- |
| 0 to 2 | No rule file, or one that is out of date with the code. |
| 3 to 4 | A long rule file of preferences, most of which a tool could enforce, and nothing points to where a rule is enforced. |
| 5 to 6 | A current rule file, some project skills, but many rules exist only in prose; rules are not in version control, or a worktree loses them. |
| 7 to 8 | Short, current rules that link to the code, check or hook that enforces each one; skills for the project's repeated workflows; agent hooks block the dangerous commands. |
| 9 to 10 | Prose covers only judgment calls; every repeated mistake has moved up into a check, with a table of rule and enforcer; review (human or bot) is focused on what no check covers. |

## Overall score

Weighted mean of the seven scores, rounded to the nearest whole number:

| Layer | Default weight |
| --- | --- |
| 1 Codebase shape | 20 |
| 2 Static analysis | 20 |
| 3 Testing | 20 |
| 6 Feedback loop | 15 |
| 5 Runtime | 10 |
| 7 Agent judgment | 10 |
| 4 Formal methods | 5 |

Adjust and say so in the report:

- Concurrency, distributed state, consensus, payments or safety-critical logic: formal methods 15,
  with 5 taken from codebase shape and 5 from static analysis.
- Live in production with users: runtime 15, taken from agent judgment.
- A library or CLI with no service to run: runtime 5, the other 5 to testing.

State the weights used next to the overall score so a later run can compare like for like.

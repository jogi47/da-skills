# Scoped checks by stack

For each runner: how to run the tests a change can reach, how to rerun one failing test, and the
single-run form for an agent shell. Check the project's own scripts first; they may wrap these. Flags
change between versions, so confirm against `--help` when one is refused.

`<files>` means the changed source files; `<tests>` means test files you chose.

## JavaScript and TypeScript

| Runner | Related to a change | One failing test | Notes |
| --- | --- | --- | --- |
| Jest | `npx jest --findRelatedTests <files> --passWithNoTests`; `--changedSince=origin/main` for a branch | `npx jest path/to/x.test.ts -t "name"` | `--onlyChanged` uses uncommitted changes. Jest follows the module graph, including mocks |
| Jest through react-scripts (CRA) | `CI=true npm test -- --findRelatedTests <files> --passWithNoTests` | `CI=true npm test -- x.test.js -t "name"` | Without `CI=true` (or `--watchAll=false`) it starts watch mode and never exits |
| Vitest | `npx vitest related --run <files> --passWithNoTests`; `npx vitest run --changed origin/main` | `npx vitest run x.test.ts -t "name"` | Bare `vitest` watches when attached to a terminal |
| node:test | No selection. `node --test <tests>`, chosen by a helper or by naming convention | `node --test --test-name-pattern="name" <test>` | Needs an import-graph helper for real selection |
| Mocha | No selection. `npx mocha <tests>` | `npx mocha <test> --grep "name"` | As node:test |
| Playwright | `npx playwright test --only-changed=origin/main` (1.46 and later) | `npx playwright test x.spec.ts -g "name"` | Slow layer: scope by feature while working |
| Cypress | No selection. `npx cypress run --spec <specs>` | `--spec <one spec>` | Slow layer |

Lint and types: `npx eslint --cache <files>`; `npx tsc --noEmit --incremental` (or `tsc -b` with
project references). There is no file-scoped `tsc` that respects the project config; the incremental
build is the fast form.

## Python

| Runner | Related to a change | One failing test | Notes |
| --- | --- | --- | --- |
| pytest | `pytest <tests>`; with the `pytest-testmon` plugin, `pytest --testmon` selects by coverage | `pytest path/test_x.py::test_name`, or `-k "name"` | `--lf` reruns last failures, `--sw` stops at the first failure and resumes there |
| unittest | `python -m unittest <module>` | `python -m unittest pkg.test_x.Case.test_name` | No selection |

Lint and types: `ruff check <files>`; `dmypy run -- <package>` (mypy daemon) instead of cold `mypy`.

## Go

`go test ./path/to/changed/pkg/...` for the changed packages. Packages that import them:
`go list -f '{{.ImportPath}} {{join .Deps " "}}' ./...` and keep those whose deps include a changed
package. One test: `go test ./pkg -run '^TestName$'`. Go caches passing results, so an unchanged
package costs almost nothing even in `./...`.

## Rust

`cargo test -p <crate>` for the changed crate and the crates that depend on it. One test:
`cargo test -p <crate> test_name`. `cargo nextest run` is faster and supports filters
(`-E 'test(name)'`). Lint: `cargo clippy -p <crate>`.

## Dart and Flutter

No selection. `flutter test <tests>` (or `dart test <tests>`), chosen by a helper that follows
`import`, `export` and `part` from the changed files back to `test/**/_test.dart`, or by the
convention `lib/a/b.dart` to `test/a/b_test.dart`. One test: `flutter test <test> --plain-name "name"`.
Lint: `flutter analyze <paths>` or `dart analyze <paths>`. A change to `pubspec.yaml`, an `.arb` file
or generated code reaches everything that uses it.

## .NET

`dotnet test <TestProject>.csproj` for the test project that covers the changed project.
Filter: `--filter "FullyQualifiedName~Namespace.ClassName"`. `--no-restore` and `--no-build` after a
first build save time.

## Java and Kotlin

Gradle: `./gradlew :module:test --tests 'com.example.ClassTest'`; the build cache and up-to-date checks
skip unchanged modules. Maven: `mvn -pl module -am test -Dtest=ClassTest`.

## Ruby

RSpec: `bundle exec rspec <specs>`; one example `rspec spec/x_spec.rb:42`; `--only-failures` once
`example_status_persistence_file_path` is set. Minitest: `bin/rails test test/x_test.rb:42`.

## PHP

PHPUnit: `vendor/bin/phpunit tests/XTest.php`, or `--filter testName`. Pest: `vendor/bin/pest --filter`.

## Swift

`swift test --filter Target.ClassName/testName`. Xcode: `xcodebuild test -only-testing:Target/Class/test`.

## Slow layers (end-to-end, device, integration)

Map scenarios to features (by folder, tag or a feature map) and run only the scenarios for the
touched feature while working. Prefer the cheapest environment that proves the point: a throwaway
local database over a shared one, an API call over a browser click.

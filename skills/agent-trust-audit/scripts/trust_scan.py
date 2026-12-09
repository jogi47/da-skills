#!/usr/bin/env python3
"""Collect evidence for the agent trust audit: what each of the seven trust layers has in a repository.

Usage:
  trust_scan.py <path> [--json] [--out FILE] [--single]

A folder with no manifest of its own whose child folders are git repositories (a workspace) is scanned
one child at a time; --single scans it as one project instead.

Lists the files git tracks plus untracked files git does not ignore (or walks the folder when it is not
a git repository), then looks for the configs, libraries, test files, suppressions, CI steps, hooks and
rule files that count as evidence for each layer. Any language: TypeScript and JavaScript, Python, Go,
Rust, Java and Kotlin, C# and .NET, Ruby, PHP, Swift, Dart, Elixir.

The output is evidence, not a score: the agent reads the files it points to and scores each layer with
references/rubric.md. A missing signal can mean the tool is configured somewhere the scan does not look.

Reads files only. Runs no tests, no package manager and no network call, and changes nothing.
Exit code: 0 after a report, 2 for a usage error.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter

SKIP_DIRS = {'node_modules', '.git', 'build', 'dist', '.dart_tool', 'vendor', 'target', '.next', 'out',
             'coverage', '.venv', 'venv', '__pycache__', 'Pods', '.gradle', 'obj', 'bin', '.turbo',
             '.nuxt', '.svelte-kit', 'DerivedData', '_build', 'deps'}
MAX_BYTES = 1_000_000

SOURCE_EXT = {'.ts', '.tsx', '.js', '.jsx', '.mjs', '.cjs', '.py', '.go', '.rs', '.java', '.kt', '.kts',
              '.cs', '.fs', '.rb', '.php', '.swift', '.dart', '.ex', '.exs', '.scala', '.vue', '.svelte'}

STACKS = {
    'javascript/typescript': ['package.json'],
    'python': ['pyproject.toml', 'setup.py', 'setup.cfg', 'requirements.txt', 'Pipfile'],
    'go': ['go.mod'],
    'rust': ['Cargo.toml'],
    'jvm (java/kotlin)': ['pom.xml', 'build.gradle', 'build.gradle.kts'],
    '.net': ['*.csproj', '*.fsproj', '*.sln', 'Directory.Build.props'],
    'ruby': ['Gemfile'],
    'php': ['composer.json'],
    'swift': ['Package.swift', '*.xcodeproj', 'Podfile'],
    'dart/flutter': ['pubspec.yaml'],
    'elixir': ['mix.exs'],
}
MANIFEST_NAMES = {'package.json', 'pyproject.toml', 'setup.py', 'setup.cfg', 'Pipfile', 'go.mod',
                  'Cargo.toml', 'pom.xml', 'build.gradle', 'build.gradle.kts', 'Gemfile', 'composer.json',
                  'Package.swift', 'Podfile', 'pubspec.yaml', 'mix.exs', 'Directory.Build.props',
                  'Directory.Packages.props', 'libs.versions.toml'}
MANIFEST_RE = re.compile(r'(^|/)(requirements[^/]*\.txt|[^/]+\.(csproj|fsproj))$')

# Each signal: (label, file-name regex or None, manifest/config text regex or None).
# A file regex matches a repo-relative path; a text regex matches inside manifests and config files.
LAYERS = {
    '1 codebase shape': [
        ('TS strict', None, r'"strict"\s*:\s*true'),
        ('TS noUncheckedIndexedAccess', None, r'"noUncheckedIndexedAccess"\s*:\s*true'),
        ('mypy/pyright strict', None, r'(\[tool\.mypy\][^\[]*strict\s*=\s*true|typeCheckingMode\s*=\s*"strict"|"typeCheckingMode"\s*:\s*"strict")'),
        ('C# nullable enabled', None, r'<Nullable>enable</Nullable>'),
        ('warnings as errors', None, r'(TreatWarningsAsErrors>true|allWarningsAsErrors\s*=\s*true|-Werror|"noEmitOnError"|deny\(warnings\))'),
        ('Kotlin/Java explicit API or strict', None, r'(explicitApi\(\)|-Xjsr305=strict)'),
        ('Dart strict analysis', None, r'strict-(casts|inference|raw-types):\s*true'),
        ('PHP strict_types', None, None),
        ('runtime schema at boundaries', None, r'\b(zod|valibot|io-ts|arktype|pydantic|attrs|marshmallow|serde|FluentValidation|dry-validation|class-validator|typebox|effect)\b'),
        ('codemod tooling', r'(^|/)(sgconfig\.ya?ml|\.comby|codemods?/|rewrite\.ya?ml)', r'\b(jscodeshift|ts-morph|@ast-grep|ast-grep|comby|libcst|bowler|openrewrite|rewrite-maven-plugin|rector/rector|gofmt -r|gopls|ruff --fix|Roslynator)\b'),
        ('dead code finder', r'(^|/)(knip\.jsonc?|\.knip\.json|knip\.config\.[jt]s|vulture|\.deadcode)', r'\b(knip|ts-prune|ts-unused-exports|unimported|vulture|deadcode|cargo-udeps|cargo-machete|debride|unused-code|dead_code)\b'),
    ],
    '2 static analysis': [
        ('ESLint', r'(^|/)(eslint\.config\.[cm]?[jt]s|\.eslintrc(\.[a-z]+)?)$', None),
        ('ESLint type-aware', None, r'(strictTypeChecked|recommendedTypeChecked|projectService|parserOptions[^}]*project)'),
        ('Biome/oxlint', r'(^|/)(biome\.jsonc?|\.oxlintrc\.json)$', None),
        ('Ruff/flake8/pylint', r'(^|/)(ruff\.toml|\.ruff\.toml|\.flake8|\.pylintrc)$', r'\[tool\.(ruff|pylint|flake8)'),
        ('mypy/pyright', r'(^|/)(mypy\.ini|pyrightconfig\.json)$', r'\[tool\.(mypy|pyright)\]'),
        ('golangci-lint', r'(^|/)\.golangci\.(ya?ml|toml|json)$', None),
        ('clippy config', r'(^|/)(clippy\.toml|\.clippy\.toml)$', r'\[(workspace\.)?lints'),
        ('detekt/ktlint/checkstyle/spotbugs/errorprone', r'(^|/)(detekt\.ya?ml|checkstyle\.xml)$', r'\b(detekt|ktlint|checkstyle|spotbugs|errorprone|pmd)\b'),
        ('.NET analyzers', r'(^|/)\.globalconfig$', r'(AnalysisLevel|EnforceCodeStyleInBuild|StyleCop|Roslynator|SonarAnalyzer)'),
        ('RuboCop/Sorbet', r'(^|/)(\.rubocop\.yml|sorbet/)', r'\b(rubocop|sorbet|steep)\b'),
        ('PHPStan/Psalm', r'(^|/)(phpstan\.neon(\.dist)?|psalm\.xml)$', None),
        ('SwiftLint', r'(^|/)\.swiftlint\.ya?ml$', None),
        ('Dart analysis_options', r'(^|/)analysis_options\.yaml$', None),
        ('Credo/Dialyzer', r'(^|/)\.credo\.exs$', r'\b(credo|dialyxir)\b'),
        ('formatter', r'(^|/)(\.prettierrc[^/]*|prettier\.config\.[cm]?js|rustfmt\.toml|\.rustfmt\.toml|\.swiftformat|\.formatter\.exs|\.php-cs-fixer[^/]*)$', r'\b(prettier|black|ruff format|gofmt|gofumpt|rustfmt|ktfmt|spotless|dotnet format|csharpier|standardrb|swiftformat|dart format)\b'),
        ('import/architecture boundaries', r'(^|/)(\.dependency-cruiser\.[cm]?js|\.importlinter|importlinter\.ini|package\.yml|deptrac\.ya?ml|\.go-arch-lint\.ya?ml|nx\.json)$', r'(dependency-cruiser|eslint-plugin-boundaries|no-restricted-imports|import/no-restricted-paths|@nx/enforce-module-boundaries|import-linter|archunit|NetArchTest|ArchUnitNET|konsist|packwerk|deptrac|go-arch-lint|depguard)'),
        ('custom lint rules', r'(^|/)(eslint[-_]?(rules|plugins?)?/[^/]+\.[cm]?[jt]s$|eslint-plugin-[^/]+/|[^/]*lint[^/]*/rules/|custom[-_]lint|analyzers?/[^/]+Analyzer\.cs$|\.semgrep/)', r'(eslint-plugin-local|RuleTester|DiagnosticAnalyzer|golang\.org/x/tools/go/analysis|ruleId:|custom_lint)'),
        ('semgrep/codeql', r'(^|/)(\.semgrep\.ya?ml|\.semgrep/|codeql)', None),
        ('secret scan', r'(^|/)(\.gitleaks\.toml|\.secrets\.baseline|\.trufflehog)', r'\b(gitleaks|trufflehog|detect-secrets)\b'),
        ('dependency audit', r'(^|/)(\.github/dependabot\.ya?ml|renovate\.json5?|\.snyk)$', r'(npm audit|pnpm audit|yarn audit|pip-audit|safety check|govulncheck|cargo audit|cargo deny|bundle audit|composer audit|dotnet list package --vulnerable|osv-scanner)'),
    ],
    '3 testing': [
        ('integration/db tests', None, None),
        ('end-to-end tests', r'(^|/)(e2e|end-to-end|playwright|cypress|integration_test|maestro|detox|UITests?)(/|\.config)', r'\b(@playwright/test|playwright|cypress|detox|maestro|appium|selenium|webdriverio|capybara|XCUITest|patrol)\b'),
        ('snapshot/golden', r'(^|/)(__snapshots__|snapshots?|golden|testdata/[^/]+\.golden|[^/]+\.(snap|approved\.[a-z]+|verified\.[a-z]+))', r'\b(syrupy|insta|approvaltests|Verify\.(Xunit|NUnit|MSTest)|snapshot_test|golden_toolkit|jest-image-snapshot)\b'),
        ('property-based', None, r'\b(fast-check|@fast-check|hypothesis|proptest|quickcheck|jqwik|FsCheck|CsCheck|pgregory\.net/rapid|gopter|propcheck|stream_data|rantly|glados|SwiftCheck|kotest-property|junit-quickcheck)\b'),
        ('fuzzing', r'(^|/)(fuzz/|[^/]*fuzz[^/]*_test\.go$|[^/]*\.fuzz\.)', r'\b(cargo-fuzz|libfuzzer|atheris|jazzer|go-fuzz|SharpFuzz|schemathesis|restler|jsfuzz)\b'),
        ('contract/differential', r'(^|/)(pacts?/|contracts?/[^/]*\.(json|ya?ml|ts)$)', r'\b(pact|@pact-foundation|spring-cloud-contract|schemathesis|dredd|@stoplight/prism-cli|openapi-diff|oasdiff)\b'),
        ('mutation testing', r'(^|/)(stryker\.conf[^/]*|stryker-config\.json|infection\.json5?|\.mutmut|mutmut_config\.py)', r'\b(stryker|@stryker-mutator|mutmut|cosmic-ray|pitest|pit-maven|cargo-mutants|go-mutesting|gremlins|mutant|infection/infection|Stryker\.NET|muter)\b'),
        ('coverage config', r'(^|/)(\.coveragerc|codecov\.ya?ml|\.nycrc[^/]*|jacoco[^/]*)$', r'(coverage|--cov\b|jacoco|kover|coverlet|simplecov|tarpaulin|llvm-cov)'),
        ('test containers / real DB in tests', None, r'\b(testcontainers|@testcontainers|pg-mem|embedded-postgres|docker-compose|services:\s*\n\s*postgres)\b'),
    ],
    '4 formal methods': [
        ('TLA+/PlusCal', r'\.tla$', None),
        ('Alloy', r'\.als$', None),
        ('Lean/Coq/Isabelle/Agda', r'(\.lean$|lakefile\.(lean|toml)$|_CoqProject$|\.thy$|\.agda$)', None),
        ('Dafny/F*/SPARK', r'(\.dfy$|\.fst$|\.fsti$|\.gpr$)', None),
        ('SMT/Z3', None, r'\b(z3-solver|z3\b|cvc5|pysmt|smtlib)\b'),
        ('Rust verifiers', None, r'\b(kani-verifier|prusti-contracts|creusot-contracts|verus|loom|shuttle)\b'),
        ('design by contract', None, r'\b(icontract|crosshair-tool|crosshair|CodeContracts|Contracts\.Requires|contracts-ts)\b'),
        ('model-based testing', None, r'\b(@xstate/test|xstate/graph|model-based|hypothesis\.stateful|RuleBasedStateMachine|jqwik.*stateful|fast-check.*commands|fc\.commands)\b'),
    ],
    '5 runtime': [
        ('structured logging', None, r'\b(pino|winston|bunyan|structlog|loguru|serilog|NLog|zap|zerolog|slog|tracing-subscriber|log4j|logback|lograge|monolog|Logger\.metadata)\b'),
        ('error tracking', None, r'\b(@sentry/|sentry-sdk|sentry_sdk|sentry-go|sentry\b|bugsnag|rollbar|honeybadger|raygun|airbrake|crashlytics)\b'),
        ('tracing/metrics', None, r'\b(@opentelemetry/|opentelemetry|otel|dd-trace|ddtrace|datadog|newrelic|honeycomb|prom-client|prometheus|micrometer|applicationinsights|ApplicationInsights|statsd|elastic-apm)\b'),
        ('feature flags', None, r'\b(launchdarkly|unleash|growthbook|flagsmith|@openfeature|openfeature|configcat|splitio|flipper|posthog|statsig|feature[-_]?flags?)\b'),
        ('health checks', r'(^|/)[^/]*(health|readiness|liveness)[^/]*\.(ts|js|py|go|rs|java|kt|cs|rb|php|ex)$', r'(healthcheck|HEALTHCHECK|livenessProbe|readinessProbe|AddHealthChecks|actuator)'),
        ('runtime invariants/assertions', None, r'\b(tiny-invariant|ts-invariant|assert-never|ts-invariant|power-assert|Debug\.Assert|Contract\.Assert|precondition\(|assertionFailure)\b'),
        ('deterministic simulation / record-replay', r'(^|/)(cassettes?/|recordings?/|__recordings__/|vcr_cassettes/)', r'\b(antithesis|madsim|turmoil|foundationdb|vcrpy|pytest-recording|@pollyjs|nock\.back|WireMock|vcr\b|betamax|rr-project)\b'),
        ('canary/progressive delivery', r'(^|/)(rollout[^/]*\.ya?ml|canary[^/]*)', r'\b(argo-rollouts|argoproj\.io/v1alpha1|kind:\s*Rollout|flagger|canary|blue[-_]green|trafficRouting|deployment_slot|slot swap)\b'),
        ('infra as code', r'(^|/)([^/]+\.tf$|cdk\.json$|Pulumi\.ya?ml$|serverless\.ya?ml$|[^/]+\.bicep$|template\.ya?ml$|k8s/|helm/|charts/)', None),
    ],
    '6 feedback loop': [
        ('CI config', r'(^|/)(\.github/workflows/[^/]+\.ya?ml|azure-pipelines[^/]*\.ya?ml|\.gitlab-ci\.yml|Jenkinsfile|\.circleci/config\.yml|bitbucket-pipelines\.yml|\.buildkite/[^/]+|codemagic\.ya?ml|\.drone\.yml|cloudbuild\.ya?ml)$', None),
        ('git hooks', r'(^|/)(lefthook\.ya?ml|\.husky/[^/]+|\.pre-commit-config\.yaml|\.githooks/[^/]+|\.overcommit\.yml)$', None),
        ('lockfile', r'(^|/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|bun\.lockb?|poetry\.lock|uv\.lock|Pipfile\.lock|go\.sum|Cargo\.lock|Gemfile\.lock|composer\.lock|pubspec\.lock|packages\.lock\.json|mix\.lock|Package\.resolved|gradle\.lockfile)$', None),
        ('pinned toolchain', r'(^|/)(\.nvmrc|\.node-version|\.tool-versions|\.python-version|rust-toolchain(\.toml)?|global\.json|\.ruby-version|\.mise\.toml|mise\.toml|\.fvmrc)$', None),
        ('hermetic env (container/nix/devcontainer)', r'(^|/)(Dockerfile[^/]*|docker-compose[^/]*\.ya?ml|compose\.ya?ml|\.devcontainer/|flake\.nix|shell\.nix|devbox\.json)$', None),
        ('build/test cache or monorepo runner', r'(^|/)(turbo\.json|nx\.json|BUILD(\.bazel)?|WORKSPACE|MODULE\.bazel|pants\.toml|moon\.yml)$', r'(org\.gradle\.caching=true|--build-cache)'),
        ('affected/changed-only test selection', r'(^|/)(scripts?|tools|bin|\.github)/[^/]*(affected|changed)[^/]*\.(m?js|ts|py|sh)$', r'(findRelatedTests|vitest related|--changedSince|--onlyChanged|--only-changed|--testmon|nx affected|turbo run [^\n]*--filter=\[|pytest-picked|go test \$\(|dotnet test --filter)'),
        ('evals (for LLM features)', r'(^|/)(evals?/|promptfoo[^/]*\.ya?ml|[^/]*\.eval\.[jt]s)', r'\b(promptfoo|braintrust|langsmith|deepeval|inspect_ai|ragas|openai-evals|evalite|autoevals)\b'),
        ('throwaway local services', r'(^|/)(docker-compose[^/]*\.ya?ml|compose\.ya?ml)$', None),
    ],
    '7 agent judgment': [
        ('agent rule file', r'(^|/)(CLAUDE\.md|CLAUDE\.local\.md|AGENTS\.md|GEMINI\.md|\.cursorrules|\.windsurfrules|\.clinerules|\.github/copilot-instructions\.md)$', None),
        ('rule folders', r'(^|/)(\.cursor/rules/|\.claude/rules/|\.github/instructions/)', None),
        ('project skills', r'(^|/)\.(claude|agents|codex)/skills/[^/]+/SKILL\.md$', None),
        ('agent hooks/settings', r'(^|/)(\.claude/settings(\.local)?\.json|\.claude/hooks/[^/]+|\.codex/config\.toml)$', None),
        ('CODEOWNERS', r'(^|/)(\.github/|docs/)?CODEOWNERS$', None),
        ('PR template', r'(^|/)(\.github/(pull_request_template\.md|PULL_REQUEST_TEMPLATE/)|\.azuredevops/pull_request_template\.md|docs/pull_request_template\.md)', None),
        ('review bot config', r'(^|/)(\.coderabbit\.ya?ml|\.github/copilot-review[^/]*|\.greptile[^/]*|\.sourcery\.yaml)$', None),
    ],
}

# Signals that also count when found in source code, with patterns narrow enough to mean an import or a
# call. Runtime signals look at production code only; the others at every source file.
SOURCE_SIGNALS = {
    'property-based': (r'(from hypothesis|import hypothesis|@given\(|[\'"]fast-check[\'"]|fc\.assert\(|proptest!|'
                       r'quickcheck|net\.jqwik|FsCheck|pgregory\.net/rapid|forAll\(|checkAll\()', False),
    'model-based testing': (r'(RuleBasedStateMachine|fc\.commands\(|@xstate/test|createTestModel)', False),
    'error tracking': (r'(@sentry/|sentry_sdk|getsentry/sentry|Bugsnag|Rollbar|Honeybadger|Crashlytics)', True),
    'tracing/metrics': (r'(@opentelemetry/|opentelemetry|dd-trace|ddtrace|prom-client|prometheus_client|'
                        r'micrometer|applicationinsights|ApplicationInsights)', True),
    'feature flags': (r'(launchdarkly|unleash-client|growthbook|flagsmith|@openfeature|openfeature|configcat|'
                      r'statsig|isFeatureEnabled|featureFlag\()', True),
    'runtime invariants/assertions': (r'([\'"]tiny-invariant[\'"]|\binvariant\(|assertNever\(|assert_never\(|'
                                      r'Debug\.Assert\(|Contract\.(Requires|Ensures)|precondition\(|debug_assert!)', True),
}
CONFIG_JSON = re.compile(
    r'^(tsconfig[^/]*|jsconfig|package|biome|knip|turbo|nx|lerna|deno|renovate|codecov|launch|global|composer|cdk|'
    r'devbox|vercel|pyrightconfig|stryker[^/]*|appsettings[^/]*|\.?[a-z-]*rc|[^/]*\.config|\.eslintrc|'
    r'\.swcrc|\.babelrc|settings|\.mcp)\.jsonc?5?$')

SUPPRESSIONS = re.compile(
    r'(eslint-disable|@ts-ignore|@ts-expect-error|@ts-nocheck|biome-ignore|oxlint-disable|# *noqa|# *type: *ignore|'
    r'# *pyright: *ignore|# *pylint: *disable|//\s*nolint|#\[allow\(|@SuppressWarnings|#pragma warning disable|'
    r'SuppressMessage|rubocop:disable|# *steep:ignore|T\.unsafe|@phpstan-ignore|@psalm-suppress|swiftlint:disable|'
    r'//\s*ignore(_for_file)?:|@Suppress\(|\bas any\b|\bas unknown as\b)')

TEST_FILE = re.compile(
    r'([.-](test|spec|e2e-spec|scenario)\.[cm]?[jt]sx?$|(^|/)__tests__/|(^|/)test_[^/]*\.py$|_test\.py$|_test\.go$|(^|/)tests/[^/]+\.rs$|'
    r'Tests?\.(cs|fs)$|src/test/.+\.(java|kt)$|(Test|Tests|Spec)\.(java|kt)$|_(spec|test)\.rb$|Test\.php$|'
    r'Tests?/.+\.swift$|_test\.dart$|_test\.exs$)')

CI_STEPS = {
    'lint': r'\b(lint|eslint|ruff|flake8|golangci|clippy|rubocop|phpstan|psalm|swiftlint|detekt|ktlint|credo|biome)\b',
    'typecheck': r'\b(typecheck|type-check|tsc\b|mypy|pyright|cargo check|dotnet build|go vet)\b',
    'unit tests': r'\b(test|pytest|jest|vitest|go test|cargo test|dotnet test|rspec|phpunit|flutter test|mix test|gradlew? test|mvn test)\b',
    'db/integration tests': r'\b(test:db|integration|postgres|mysql|testcontainers|services:)\b',
    'e2e/visual': r'\b(playwright|cypress|e2e|visual|detox|maestro)\b',
    'build': r'\b(build|compile|assemble)\b',
    'format check': r'(format:check|prettier --check|--check\b|gofmt -l|cargo fmt --check|dotnet format --verify)',
    'dead code': r'\b(knip|vulture|ts-prune|deadcode|cargo-udeps|cargo machete)\b',
    'security/deps': r'\b(audit|gitleaks|trufflehog|snyk|codeql|semgrep|govulncheck|dependabot|osv)\b',
    'migrations check': r'\b(migrat\w*)\b',
    'mutation': r'\b(stryker|mutmut|pitest|cargo-mutants|infection)\b',
    'coverage gate': r'(coverage[^\n]{0,40}(threshold|fail|min)|--cov-fail-under|fail_under|coverageThreshold|thresholds)',
}


def list_files(root):
    try:
        out = subprocess.run(['git', '-C', root, 'ls-files', '-co', '--exclude-standard'],
                             capture_output=True, text=True, check=True, timeout=60).stdout
        files = [f for f in out.splitlines() if f and not any(p in SKIP_DIRS for p in f.split('/')[:-1])]
        for extra in ('CLAUDE.local.md', '.claude/settings.local.json'):
            if os.path.isfile(os.path.join(root, extra)) and extra not in files:
                files.append(extra)
        skills_dir = os.path.join(root, '.claude', 'skills')
        if os.path.isdir(skills_dir):
            for name in os.listdir(skills_dir):
                rel = f'.claude/skills/{name}/SKILL.md'
                if os.path.isfile(os.path.join(root, rel)) and rel not in files:
                    files.append(rel)
        hooks_dir = os.path.join(root, '.claude', 'hooks')
        if os.path.isdir(hooks_dir):
            for name in os.listdir(hooks_dir):
                rel = f'.claude/hooks/{name}'
                if rel not in files:
                    files.append(rel)
        return files, True
    except (subprocess.SubprocessError, FileNotFoundError):
        files = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for name in filenames:
                files.append(os.path.relpath(os.path.join(dirpath, name), root).replace(os.sep, '/'))
        return files, False


def git_ignored(root, rel):
    try:
        return subprocess.run(['git', '-C', root, 'check-ignore', '-q', rel], timeout=10).returncode == 0
    except (subprocess.SubprocessError, FileNotFoundError):
        return False


def read(root, rel):
    path = os.path.join(root, rel)
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return ''
        with open(path, encoding='utf-8', errors='replace') as fh:
            return fh.read()
    except OSError:
        return ''


LOCKFILE = re.compile(LAYERS['6 feedback loop'][2][1])
NOT_CONFIG = re.compile(r'(^|/)(fixtures?|samples?|testdata|test-data|seed|seeds|templates|__snapshots__|'
                        r'snapshots|mocks?|data|locales?|i18n|public|static|assets)/')


def is_config(rel):
    base = rel.rsplit('/', 1)[-1]
    if LOCKFILE.search(rel) or NOT_CONFIG.search(rel):
        return False
    if base in MANIFEST_NAMES or MANIFEST_RE.search(rel):
        return True
    if re.search(r'(^|/)[^/]*(eslint|lint|biome|prettier|stylelint)[^/]*\.[cm]?[jt]s$', rel):
        return True
    if re.search(r'(^|/)(\.github/workflows/|\.circleci/|\.buildkite/)', rel):
        return True
    if re.search(r'\.json[c5]?$', base):
        return bool(CONFIG_JSON.search(base))
    return bool(re.search(
        r'(\.(ya?ml|toml|json|jsonc|json5|ini|cfg|props|targets|editorconfig|neon|xml|gradle|kts)$|'
        r'(^|/)(tsconfig[^/]*\.json|[^/]*\.config\.[cm]?[jt]s|\.[a-z-]+rc(\.[a-z]+)?|Jenkinsfile|Makefile|'
        r'justfile|Taskfile\.ya?ml|Dockerfile[^/]*|lefthook\.ya?ml|\.pre-commit-config\.yaml)$)', base))


def detect_stacks(files):
    found = []
    bases = {f.rsplit('/', 1)[-1] for f in files}
    for stack, markers in STACKS.items():
        for marker in markers:
            if marker.startswith('*'):
                if any(b.endswith(marker[1:]) for b in bases) or any(marker[1:] + '/' in f for f in files):
                    found.append(stack)
                    break
            elif marker in bases:
                found.append(stack)
                break
    return found


def scan(root):
    root = os.path.abspath(root)
    files, is_git = list_files(root)
    configs = [f for f in files if is_config(f)]
    config_text = {f: read(root, f) for f in configs}
    sources = [f for f in files if os.path.splitext(f)[1] in SOURCE_EXT]
    tests = [f for f in sources if TEST_FILE.search(f)]
    prod = [f for f in sources if f not in set(tests)]

    source_text_sample = {}
    for f in sources:
        source_text_sample[f] = read(root, f)

    layers = {}
    for layer, signals in LAYERS.items():
        rows = []
        for label, file_re, text_re in signals:
            hits = []
            if file_re:
                rx = re.compile(file_re)
                hits += [f for f in files if rx.search(f)][:8]
            if text_re:
                rx = re.compile(text_re, re.I if layer != '1 codebase shape' else 0)
                hits += [f for f, t in config_text.items() if t and rx.search(t)][:8]
            if label in SOURCE_SIGNALS:
                src_re, prod_only = SOURCE_SIGNALS[label]
                rx = re.compile(src_re)
                pool = prod if prod_only else sources
                hits += [f for f in pool if rx.search(source_text_sample.get(f, ''))][:8]
            if label == 'integration/db tests':
                rx = re.compile(r'(integration|/it/|[./-]db[./-]|/db/|database|api[-_]?tests?|scenario|e2e-spec)', re.I)
                hits = [f for f in tests if rx.search(f)]
                rows.append({'signal': label, 'found': bool(hits), 'evidence': [f'{len(hits)} test files'] + hits[:4]})
                continue
            if label == 'PHP strict_types':
                strict = sum(1 for f in prod if f.endswith('.php') and 'strict_types=1' in source_text_sample.get(f, ''))
                php = sum(1 for f in prod if f.endswith('.php'))
                if php:
                    rows.append({'signal': label, 'found': strict > 0, 'evidence': [f'{strict}/{php} PHP files']})
                continue
            hits = sorted(set(hits))
            rows.append({'signal': label, 'found': bool(hits), 'evidence': hits[:6]})
        layers[layer] = rows

    big = []
    for f in prod:
        text = source_text_sample.get(f, '')
        n = text.count('\n')
        if n >= 500 and not re.search(r'(generated|\.min\.|\.d\.ts$|migrations?/|/seed)', f):
            big.append((n, f))
    big.sort(reverse=True)

    supp = Counter()
    supp_files = Counter()
    for f in sources:
        for m in SUPPRESSIONS.finditer(source_text_sample.get(f, '')):
            supp[m.group(1).strip()] += 1
            supp_files[f] += 1

    test_kinds = Counter()
    for f in tests:
        low = f.lower()
        if re.search(r'(integration|/it/|\.db\.|/db/|database|api[-_]?test|scenario)', low):
            test_kinds['integration/db'] += 1
        elif re.search(r'(e2e|end-to-end|playwright|cypress|integration_test|uitests?|visual)', low):
            test_kinds['e2e/ui'] += 1
        else:
            test_kinds['unit or unlabelled'] += 1
    rust_inline = sum(source_text_sample.get(f, '').count('#[test]') for f in prod if f.endswith('.rs'))

    ci_files = [f for f in files if re.search(LAYERS['6 feedback loop'][0][1], f)]
    ci_text = '\n'.join(read(root, f) for f in ci_files)
    hook_files = [f for f in files if re.search(LAYERS['6 feedback loop'][1][1], f)]
    hook_text = '\n'.join(read(root, f) for f in hook_files)
    ci_steps = {k: bool(re.search(v, ci_text, re.I)) for k, v in CI_STEPS.items()} if ci_text else {}
    hook_steps = {k: bool(re.search(v, hook_text, re.I)) for k, v in CI_STEPS.items()} if hook_text else {}
    ci_soft = re.findall(r'(continue-on-error:\s*true|continueOnError:\s*true|allow_failure:\s*true|\|\|\s*true\b)', ci_text)

    rule_files = []
    for f in files:
        if re.search(LAYERS['7 agent judgment'][0][1], f) or re.search(LAYERS['7 agent judgment'][1][1], f):
            text = read(root, f)
            rule_files.append({'file': f, 'lines': text.count('\n') + 1 if text else 0,
                               'git_ignored': is_git and git_ignored(root, f)})

    scripts = {}
    pkg = config_text.get('package.json', '')
    if pkg:
        try:
            scripts = json.loads(pkg).get('scripts', {}) or {}
        except ValueError:
            scripts = {}

    return {
        'root': root,
        'git': is_git,
        'stacks': detect_stacks(files),
        'counts': {'files': len(files), 'source_files': len(prod), 'test_files': len(tests),
                   'test_to_source_ratio': round(len(tests) / len(prod), 2) if prod else None,
                   'test_kinds_by_path': dict(test_kinds), 'rust_inline_tests': rust_inline},
        'layers': layers,
        'largest_source_files': [{'lines': n, 'file': f} for n, f in big[:12]],
        'files_over_500_lines': len(big),
        'suppressions': {'total': sum(supp.values()), 'by_kind': dict(supp.most_common(12)),
                         'top_files': [{'file': f, 'count': c} for f, c in supp_files.most_common(8)]},
        'ci': {'files': ci_files, 'steps_seen': ci_steps, 'soft_gates': len(ci_soft)},
        'hooks': {'files': hook_files, 'steps_seen': hook_steps},
        'agent_rules': rule_files,
        'package_scripts': sorted(scripts)[:60],
    }


def to_markdown(r):
    out = [f"# Trust scan: {r['root']}", '',
           f"Stacks: {', '.join(r['stacks']) or 'none detected'}. Git: {'yes' if r['git'] else 'no'}.",
           f"Files: {r['counts']['files']}, source: {r['counts']['source_files']}, tests: {r['counts']['test_files']} "
           f"(ratio {r['counts']['test_to_source_ratio']}). Test files by path: {r['counts']['test_kinds_by_path']}."]
    if r['counts']['rust_inline_tests']:
        out.append(f"Rust inline #[test] functions: {r['counts']['rust_inline_tests']}.")
    for layer, rows in r['layers'].items():
        out += ['', f'## Layer {layer}', '']
        for row in rows:
            mark = 'yes' if row['found'] else 'no '
            ev = ', '.join(row['evidence'][:4])
            out.append(f"- [{mark}] {row['signal']}" + (f": {ev}" if ev else ''))
    out += ['', '## Shape and suppressions', '',
            f"Source files over 500 lines: {r['files_over_500_lines']}"]
    out += [f"- {b['lines']} {b['file']}" for b in r['largest_source_files'][:8]]
    s = r['suppressions']
    out += ['', f"Suppressions and escapes: {s['total']} {s['by_kind']}"]
    out += [f"- {t['count']} {t['file']}" for t in s['top_files'][:5]]
    out += ['', '## CI and hooks', '', f"CI files: {', '.join(r['ci']['files']) or 'none'}",
            f"CI steps seen: {', '.join(k for k, v in r['ci']['steps_seen'].items() if v) or 'none'}",
            f"CI steps not seen: {', '.join(k for k, v in r['ci']['steps_seen'].items() if not v) or '-'}",
            f"Soft gates in CI (continue-on-error, allow_failure, || true): {r['ci']['soft_gates']}",
            f"Hook files: {', '.join(r['hooks']['files']) or 'none'}",
            f"Hook steps seen: {', '.join(k for k, v in r['hooks']['steps_seen'].items() if v) or 'none'}",
            '', '## Agent rules', '']
    out += [f"- {a['file']}: {a['lines']} lines{' (git-ignored)' if a['git_ignored'] else ''}" for a in r['agent_rules']] or ['- none']
    if r['package_scripts']:
        out += ['', f"package.json scripts: {', '.join(r['package_scripts'])}"]
    return '\n'.join(out) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description='Collect evidence for the agent trust audit.')
    ap.add_argument('path')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--out')
    ap.add_argument('--single', action='store_true',
                    help='scan the folder as one project even when it only holds child repositories')
    args = ap.parse_args(argv)
    if not os.path.isdir(args.path):
        print(f'not a folder: {args.path}', file=sys.stderr)
        return 2
    roots = [args.path]
    if not args.single and not detect_stacks(os.listdir(args.path)):
        children = sorted(os.path.join(args.path, d) for d in os.listdir(args.path)
                          if os.path.isdir(os.path.join(args.path, d, '.git')))
        if children:
            roots = children
    results = [scan(r) for r in roots]
    if args.json:
        text = json.dumps(results[0] if len(results) == 1 else results, indent=2)
    else:
        text = '\n'.join(to_markdown(r) for r in results)
    if args.out:
        with open(args.out, 'w', encoding='utf-8') as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())

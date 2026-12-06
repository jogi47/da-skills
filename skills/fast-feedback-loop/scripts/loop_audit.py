#!/usr/bin/env python3
"""Audit how fast and how safely a coding agent can run a repository's checks while it works.

Usage:
  loop_audit.py <path> [<path> ...] [--json] [--out FILE]

A path that is a project (it has a manifest such as package.json, pubspec.yaml, go.mod) is audited
itself. A path that is not is treated as a workspace: each child folder that is a project or a git
repository is audited, and the workspace's own rule files, helpers and hooks are read too, so
guidance that lives only there can be reported.

Reads files only. Runs no tests, no package manager and no network call, and changes nothing.
Exit code: 0 after a report, 2 for a usage error.
"""
import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys

SKIP_DIRS = {'node_modules', '.git', 'build', 'dist', '.dart_tool', 'vendor', 'target', '.next', 'out',
             'coverage', '.venv', 'venv', '__pycache__', 'Pods', '.gradle', 'obj', 'tmp'}
MANIFESTS = ['package.json', 'pubspec.yaml', 'go.mod', 'Cargo.toml', 'pyproject.toml', 'setup.py', 'setup.cfg',
             'requirements.txt', 'pytest.ini', 'Gemfile', 'composer.json', 'Package.swift', 'build.gradle',
             'build.gradle.kts', 'pom.xml']
RULE_FILES = ['CLAUDE.md', 'CLAUDE.local.md', 'AGENTS.md', 'AGENTS.override.md', 'GEMINI.md', '.cursorrules',
              '.windsurfrules', '.clinerules', '.github/copilot-instructions.md']
RULE_DIRS = ['.cursor/rules', '.claude/rules']

SCOPED_GUIDANCE = re.compile(
    r'findRelatedTests|vitest related|--changedSince|--only-changed|--onlyChanged|--testmon|'
    r'affected tests?|tests?.{0,30}\baffected\b|test-affected|related tests|tests? (?:that|which) (?:the|your|a) change|'
    r'change can reach|only the tests|only the test files|'
    r'changed files?.{0,40}tests?|tests?.{0,40}changed files?', re.I)
FULL_AT_END = re.compile(
    r'(?:full|whole|entire|complete) (?:test )?suite.{0,120}(?:once|before|end|final|PR|pull request|hand)|'
    r'(?:once|before|end|final).{0,60}(?:full|whole|entire|complete) (?:test )?suite', re.I | re.S)

TEST_PATTERNS = {
    'js': re.compile(r'(\.(test|spec)\.[cm]?[jt]sx?$)|(^|/)__tests__/.+\.[cm]?[jt]sx?$'),
    'python': re.compile(r'(^|/)test_[^/]*\.py$|_test\.py$'),
    'go': re.compile(r'_test\.go$'),
    'dart': re.compile(r'_test\.dart$'),
    'rust': re.compile(r'(^|/)tests/[^/]+\.rs$'),
    'dotnet': re.compile(r'Tests?\.cs$'),
    'jvm': re.compile(r'src/test/.+\.(java|kt)$'),
    'ruby': re.compile(r'_(spec|test)\.rb$'),
    'php': re.compile(r'Test\.php$'),
    'swift': re.compile(r'Tests/.+\.swift$'),
}
SCANNER = {
    'js': re.compile(r'\b(readFileSync|readdirSync|readFile|globSync|opendirSync|fast-glob)\b'),
    'python': re.compile(r'\bread_text\(|\bglob\(|\bos\.walk\(|\bopen\(.{0,80}\.py'),
    'go': re.compile(r'\bos\.ReadFile\(|\bfilepath\.(Walk|Glob)\(|\bos\.ReadDir\('),
    'dart': re.compile(r'\b(File|Directory)\(|\brootBundle\b|\breadAsString\b'),
}
LOCK_FILES = ['package-lock.json', 'yarn.lock', 'pnpm-lock.yaml', 'pubspec.lock', 'go.sum', 'Cargo.lock',
              'poetry.lock', 'uv.lock', 'Gemfile.lock', 'composer.lock']
SETUP_GLOBS = ['jest.config.*', 'vitest.config.*', 'vitest.setup.*', 'src/setupTests.*', 'jest.setup.*',
               'conftest.py', 'test/flutter_test_config.dart', 'tsconfig.json', 'babel.config.*', '.babelrc',
               'pytest.ini', 'l10n.yaml']
HELPER_NAME = re.compile(r'(affected|related|changed|impact)', re.I)
SCOPED_SCRIPT = re.compile(r'^test[:_-]?(related|changed|affected|impact|file|only|quick|fast|slice)', re.I)
SCOPED_LINT = re.compile(r'^lint[:_-]?(changed|related|staged|files|affected)', re.I)
SINGLE_RUN = re.compile(r'CI=true|--watchAll=false|vitest run')
CI_TEST = re.compile(r'\b(npm (run )?test|npm t\b|yarn test|pnpm test|npx (jest|vitest)|pytest|go test|'
                     r'flutter test|dart test|cargo (test|nextest)|dotnet test|gradlew? .*test|mvn .*test|'
                     r'rspec|phpunit|pest|swift test|xcodebuild test)')
TEST_THRESHOLD = 10


def read(path, limit=400_000):
    try:
        with open(path, encoding='utf-8', errors='ignore') as f:
            return f.read(limit)
    except OSError:
        return ''


def is_git(path):
    return os.path.exists(os.path.join(path, '.git'))


def list_files(root):
    """Paths relative to root: git's view (tracked and untracked, not ignored) when a repository, else a walk."""
    if is_git(root):
        r = subprocess.run(['git', '-C', root, 'ls-files', '--cached', '--others', '--exclude-standard'],
                           capture_output=True, text=True)
        if r.returncode == 0:
            return [f for f in r.stdout.splitlines()
                    if f and not any(part in SKIP_DIRS for part in f.split('/')[:-1])]
    out = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith('.') or d in ('.github', '.cursor', '.claude')]
        rel = os.path.relpath(folder, root)
        for name in files:
            out.append(name if rel == '.' else f'{rel}/{name}'.replace(os.sep, '/'))
    return out


def is_project(path):
    return any(os.path.isfile(os.path.join(path, m)) for m in MANIFESTS) or \
        any(n.endswith(('.sln', '.csproj')) for n in safe_listdir(path))


def safe_listdir(path):
    try:
        return os.listdir(path)
    except OSError:
        return []


def roots_for(path):
    """(workspace or None, [project roots])."""
    path = os.path.abspath(path)
    if is_project(path):
        return None, [path]
    children = [os.path.join(path, n) for n in sorted(safe_listdir(path))
                if not n.startswith('.') and n not in SKIP_DIRS and os.path.isdir(os.path.join(path, n))]
    projects = [c for c in children if is_project(c) or is_git(c)]
    return path, projects


def rule_files(root):
    found = [r for r in RULE_FILES if os.path.isfile(os.path.join(root, r))]
    for d in RULE_DIRS:
        for name in sorted(safe_listdir(os.path.join(root, d))):
            if name.endswith(('.md', '.mdc')):
                found.append(f'{d}/{name}')
    return found


def guidance(root):
    """{file: {'scoped': bool, 'full_at_end': bool}} for each rule file in root."""
    out = {}
    for rel in rule_files(root):
        text = read(os.path.join(root, rel))
        out[rel] = {'scoped': bool(SCOPED_GUIDANCE.search(text)), 'full_at_end': bool(FULL_AT_END.search(text))}
    return out


def helpers(root, files):
    hits = []
    for f in files:
        parts = f.split('/')
        if len(parts) >= 2 and parts[0] in ('scripts', 'bin', 'tools', 'tool', 'script') and len(parts) <= 3:
            name = parts[-1]
            if HELPER_NAME.search(name) and ('test' in name.lower() or 'test' in read(os.path.join(root, f), 4000).lower()):
                hits.append(f)
    for mk in ('Makefile', 'justfile', 'Taskfile.yml'):
        text = read(os.path.join(root, mk))
        for target in re.findall(r'^([A-Za-z0-9_.-]*test[A-Za-z0-9_.-]*)\s*:', text, re.M | re.I):
            if HELPER_NAME.search(target):
                hits.append(f'{mk}:{target}')
    return hits


def test_hooks(root):
    out = []
    for rel in ('.claude/settings.json', '.claude/settings.local.json'):
        text = read(os.path.join(root, rel))
        try:
            data = json.loads(text) if text else {}
        except ValueError:
            continue
        for event, groups in (data.get('hooks') or {}).items():
            for group in groups or []:
                for hook in group.get('hooks') or []:
                    cmd = hook.get('command') or ''
                    if re.search(r'test', cmd, re.I):
                        out.append(f'{rel}: {event}: {cmd}')
    return out


def load_json(path):
    try:
        return json.loads(read(path))
    except ValueError:
        return {}


def detect(root, files):
    """Stacks, runners and commands found in one project root."""
    info = {'stacks': [], 'runners': [], 'test_script': None, 'scripts': {}, 'watch_trap': None,
            'lint_cache': None, 'ts_incremental': None, 'jest_setup': []}
    pkg_path = os.path.join(root, 'package.json')
    if os.path.isfile(pkg_path):
        pkg = load_json(pkg_path)
        deps = {**(pkg.get('dependencies') or {}), **(pkg.get('devDependencies') or {})}
        scripts = pkg.get('scripts') or {}
        info['stacks'].append('js')
        info['scripts'] = scripts
        test = scripts.get('test') or ''
        info['test_script'] = test or None
        if 'react-scripts' in test or ('react-scripts' in deps and not test):
            info['runners'].append('jest-cra')
        elif 'jest' in deps or re.search(r'\bjest\b', test):
            info['runners'].append('jest')
        if 'vitest' in deps or re.search(r'\bvitest\b', test):
            info['runners'].append('vitest')
        if re.search(r'node (--\S+ )*--test\b', test):
            info['runners'].append('node-test')
        if 'mocha' in deps or re.search(r'\bmocha\b', test):
            info['runners'].append('mocha')
        if '@playwright/test' in deps:
            info['runners'].append('playwright')
        if 'cypress' in deps:
            info['runners'].append('cypress')
        if 'react-scripts test' in test and '--watchAll=false' not in test and 'CI=true' not in test:
            info['watch_trap'] = f'"test": "{test}" starts Jest watch mode unless CI=true or --watchAll=false'
        elif re.search(r'jest .*--watch', test):
            info['watch_trap'] = f'"test": "{test}" runs Jest in watch mode'
        elif re.fullmatch(r'\s*vitest\s*', test):
            info['watch_trap'] = '"test": "vitest" watches when attached to a terminal; "vitest run" runs once'
        if 'eslint' in deps:
            lint = ' '.join(v for k, v in scripts.items() if 'lint' in k)
            info['lint_cache'] = '--cache' in lint
        if 'typescript' in deps and os.path.isfile(os.path.join(root, 'tsconfig.json')):
            ts = read(os.path.join(root, 'tsconfig.json'))
            info['ts_incremental'] = bool(re.search(r'"(incremental|composite)"\s*:\s*true', ts))
        jest_cfg = pkg.get('jest') or {}
        info['jest_setup'] = list(jest_cfg.get('setupFiles') or []) + list(jest_cfg.get('setupFilesAfterEnv') or [])
    if os.path.isfile(os.path.join(root, 'pubspec.yaml')):
        spec = read(os.path.join(root, 'pubspec.yaml'))
        info['stacks'].append('dart')
        info['runners'].append('flutter' if re.search(r'^\s*flutter:\s*$', spec, re.M) or 'sdk: flutter' in spec else 'dart')
    py = ''.join(read(os.path.join(root, n)) for n in ('pyproject.toml', 'setup.cfg', 'pytest.ini', 'tox.ini',
                                                        'requirements.txt', 'requirements-dev.txt', 'setup.py'))
    if py:
        info['stacks'].append('python')
        info['runners'].append('pytest' if 'pytest' in py or os.path.isfile(os.path.join(root, 'conftest.py')) else 'unittest')
        if 'testmon' in py:
            info['runners'].append('pytest-testmon')
    if os.path.isfile(os.path.join(root, 'go.mod')):
        info['stacks'].append('go')
        info['runners'].append('go')
    if os.path.isfile(os.path.join(root, 'Cargo.toml')):
        info['stacks'].append('rust')
        info['runners'].append('nextest' if os.path.isfile(os.path.join(root, '.config/nextest.toml')) else 'cargo')
    if any(f.endswith(('.csproj', '.sln')) for f in files):
        info['stacks'].append('dotnet')
        info['runners'].append('dotnet')
    if any(os.path.isfile(os.path.join(root, n)) for n in ('build.gradle', 'build.gradle.kts')):
        info['stacks'].append('jvm')
        info['runners'].append('gradle')
    elif os.path.isfile(os.path.join(root, 'pom.xml')):
        info['stacks'].append('jvm')
        info['runners'].append('maven')
    gem = read(os.path.join(root, 'Gemfile'))
    if gem:
        info['stacks'].append('ruby')
        info['runners'].append('rspec' if 'rspec' in gem else 'minitest')
    if os.path.isfile(os.path.join(root, 'composer.json')):
        info['stacks'].append('php')
        info['runners'].append('pest' if 'pestphp' in read(os.path.join(root, 'composer.json')) else 'phpunit')
    native_shell = ('ios/', 'macos/') if 'dart' in info['stacks'] else ()
    if os.path.isfile(os.path.join(root, 'Package.swift')) or any(
            f.endswith('.xcodeproj/project.pbxproj') and not f.startswith(native_shell) for f in files):
        info['stacks'].append('swift')
        info['runners'].append('swift')
    return info


NATIVE = {
    'jest': 'native', 'jest-cra': 'native', 'vitest': 'native', 'playwright': 'native', 'pytest-testmon': 'native',
    'go': 'package', 'cargo': 'package', 'nextest': 'package', 'dotnet': 'project', 'gradle': 'module',
    'maven': 'module', 'swift': 'target',
    'node-test': 'none', 'mocha': 'none', 'cypress': 'none', 'flutter': 'none', 'dart': 'none', 'pytest': 'none',
    'unittest': 'none', 'rspec': 'none', 'minitest': 'none', 'phpunit': 'none', 'pest': 'none',
}

COMMANDS = {
    'jest': ('npx jest --findRelatedTests <changed files> --passWithNoTests', 'npx jest <test file> -t "<name>"', 'npx jest'),
    'jest-cra': ('CI=true npm test -- --findRelatedTests <changed files> --passWithNoTests',
                 'CI=true npm test -- <test file> -t "<name>"', 'CI=true npm test'),
    'vitest': ('npx vitest related --run <changed files> --passWithNoTests', 'npx vitest run <test file> -t "<name>"', 'npx vitest run'),
    'node-test': ('node --test <test files that import the changed modules>', 'node --test --test-name-pattern="<name>" <test file>', 'npm test'),
    'mocha': ('npx mocha <test files that import the changed modules>', 'npx mocha <test file> --grep "<name>"', 'npm test'),
    'flutter': ('flutter test <test files that import the changed files>', 'flutter test <test file> --plain-name "<name>"', 'flutter test'),
    'dart': ('dart test <test files that import the changed files>', 'dart test <test file> --plain-name "<name>"', 'dart test'),
    'pytest': ('pytest <test files for the changed modules>', 'pytest <test file>::<test name>', 'pytest'),
    'pytest-testmon': ('pytest --testmon', 'pytest <test file>::<test name>', 'pytest'),
    'unittest': ('python -m unittest <test modules>', 'python -m unittest <module>.<Class>.<test>', 'python -m unittest'),
    'go': ('go test ./<changed package>/... (and the packages that import it)', "go test ./<package> -run '^<TestName>$'", 'go test ./...'),
    'cargo': ('cargo test -p <changed crate>', 'cargo test -p <crate> <test name>', 'cargo test'),
    'nextest': ('cargo nextest run -p <changed crate>', "cargo nextest run -E 'test(<name>)'", 'cargo nextest run'),
    'dotnet': ('dotnet test <test project for the changed project>', 'dotnet test --filter "FullyQualifiedName~<Class>"', 'dotnet test'),
    'gradle': ("./gradlew :<module>:test --tests '<Class>'", "./gradlew :<module>:test --tests '<Class>.<method>'", './gradlew test'),
    'maven': ('mvn -pl <module> -am test -Dtest=<Class>', 'mvn -pl <module> test -Dtest=<Class>#<method>', 'mvn test'),
    'rspec': ('bundle exec rspec <spec files for the changed code>', 'bundle exec rspec <spec file>:<line>', 'bundle exec rspec'),
    'minitest': ('bin/rails test <test files>', 'bin/rails test <test file>:<line>', 'bin/rails test'),
    'phpunit': ('vendor/bin/phpunit <test files>', 'vendor/bin/phpunit --filter <name>', 'vendor/bin/phpunit'),
    'pest': ('vendor/bin/pest <test files>', 'vendor/bin/pest --filter <name>', 'vendor/bin/pest'),
    'swift': ('swift test --filter <Target>', 'swift test --filter <Target>.<Class>/<test>', 'swift test'),
}
UNIT_RUNNERS = [r for r in COMMANDS]


def test_files(files, stacks):
    out = {}
    for stack in stacks:
        pat = TEST_PATTERNS.get(stack)
        if pat:
            hits = [f for f in files if pat.search(f) and not f.startswith(('e2e/', 'cypress/', 'playwright/'))]
            if hits:
                out[stack] = hits
    return out


def scanners(root, tests):
    out = []
    for stack, paths in tests.items():
        pat = SCANNER.get(stack)
        if not pat:
            continue
        for p in paths:
            if pat.search(read(os.path.join(root, p), 200_000)):
                out.append(p)
    return sorted(out)


def run_all_files(root, files, info):
    names = set(files)
    found = [f for f in ['package.json', 'pubspec.yaml', 'go.mod', 'Cargo.toml', 'pyproject.toml'] + LOCK_FILES
             if f in names or os.path.isfile(os.path.join(root, f))]
    for g in SETUP_GLOBS:
        found += [f for f in files if fnmatch.fnmatch(f, g)]
    found += [s.replace('<rootDir>/', '') for s in info.get('jest_setup', [])]
    if 'jest-cra' in info['runners'] and os.path.isfile(os.path.join(root, 'src/setupTests.js')):
        found.append('src/setupTests.js')
    return sorted(set(found))


def ci_files(root, files):
    hits = []
    for f in files:
        if f.startswith('.github/workflows/') and f.endswith(('.yml', '.yaml')) or \
                os.path.basename(f).startswith('Jenkinsfile') or f in ('.gitlab-ci.yml', 'azure-pipelines.yml',
                                                                      'bitbucket-pipelines.yml', '.circleci/config.yml',
                                                                      'amplify.yml', 'buildspec.yml'):
            text = read(os.path.join(root, f))
            hits.append({'file': f, 'runs_tests': bool(CI_TEST.search(text))})
    return hits


def finding(fid, level, message, recommendation, evidence=None):
    return {'id': fid, 'level': level, 'message': message, 'recommendation': recommendation, 'evidence': evidence or []}


def audit_project(root, workspace=None):
    files = list_files(root)
    info = detect(root, files)
    tests = test_files(files, info['stacks'])
    n_tests = sum(len(v) for v in tests.values())
    unit = [r for r in info['runners'] if r in UNIT_RUNNERS]
    native = {r: NATIVE.get(r, 'none') for r in info['runners']}
    own_rules = guidance(root)
    ws_rules = guidance(workspace) if workspace else {}
    own_helpers = helpers(root, files)
    ws_helpers = helpers(workspace, list_files(workspace)) if workspace else []
    scoped_scripts = sorted(k for k in info['scripts'] if SCOPED_SCRIPT.search(k))
    hooks = test_hooks(root)
    ws_hooks = test_hooks(workspace) if workspace else []
    scans = scanners(root, tests)
    triggers = run_all_files(root, files, info)
    ci = ci_files(root, files)
    out = []

    if not info['stacks']:
        out.append(finding('L10', 'INFO', 'No language manifest or test runner found; nothing to audit here.', 'None.'))
    elif n_tests == 0:
        out.append(finding('L10', 'MED', 'No unit test files found, so there is nothing to select and no automatic check.',
                           'Add tests at the layer changes touch most; until then the loop is lint, types and manual checks.'))

    own_scoped = any(v['scoped'] for v in own_rules.values())
    own_full = any(v['full_at_end'] for v in own_rules.values())
    ws_scoped = any(v['scoped'] for v in ws_rules.values())
    if n_tests and not (own_scoped and own_full):
        missing = ' and '.join(x for x, ok in (('run only affected tests while working', own_scoped),
                                               ('run the full suite once at the end', own_full)) if not ok)
        if not own_rules:
            msg = 'No agent rule file in the repository.'
        else:
            msg = f'Rule files ({", ".join(own_rules)}) do not say to {missing}.'
        if ws_scoped:
            msg += (f' The workspace rule files ({", ".join(k for k, v in ws_rules.items() if v["scoped"])}) do, '
                    'but a session opened inside this repository does not load them.')
        out.append(finding('L1', 'HIGH', msg, 'Add the suggested rule lines to the repository\'s own rule file.',
                           list(own_rules) or ['(none)']))

    if info['watch_trap']:
        flagged = [k for k in own_rules if SINGLE_RUN.search(read(os.path.join(root, k)))]
        if flagged:
            out.append(finding('L2', 'LOW', info['watch_trap'] + f'; the rule file ({", ".join(flagged)}) names the '
                               'single-run flag, so agents that read it are safe.',
                               'Optional: a single-run script removes the trap for agents that skip the rule file.',
                               ['package.json'] + flagged))
        else:
            out.append(finding('L2', 'HIGH', info['watch_trap'] + '; an agent run never ends.',
                               'Add a single-run script or name the single-run flag in every rule line.', ['package.json']))

    no_native = [r for r in unit if native.get(r) == 'none']
    if no_native and n_tests >= TEST_THRESHOLD and not own_helpers and not ws_helpers:
        out.append(finding('L3', 'MED', f'{", ".join(no_native)} cannot select tests related to a change, and no '
                           f'selection helper was found ({n_tests} test files).',
                           'If the full suite is slow, add a helper that follows imports from changed files back to '
                           'tests; otherwise name the convention (test file per source file) in the rule lines.'))
    elif no_native and n_tests >= TEST_THRESHOLD and not own_helpers and ws_helpers:
        out.append(finding('L3', 'LOW', f'{", ".join(no_native)} cannot select related tests; a helper exists only in '
                           f'the workspace ({", ".join(ws_helpers)}).',
                           'Sessions opened inside the repository do not know it: name the runner\'s own file-level '
                           'command in the repository rule file, or the helper where the project allows.'))

    has_native = [r for r in unit if native.get(r) == 'native']
    if has_native and not scoped_scripts and not own_helpers:
        out.append(finding('L4', 'LOW', f'{", ".join(has_native)} can select related tests, but no package script '
                           'exposes it.', 'Add a "test:related" script, or name the command in the rule lines.',
                           ['package.json'] if info['scripts'] else []))

    if scans:
        out.append(finding('L5', 'MED', f'{len(scans)} test file(s) read files from disk (source as text, or assets); an '
                           'import-graph selection cannot see what they read. Check each: some read only assets.', 'Run them on every source change (list them in any helper and '
                           'in the rule lines).', scans[:15] + (['...'] if len(scans) > 15 else [])))

    if triggers and n_tests:
        out.append(finding('L6', 'INFO', 'A change to these files reaches every test: any selection should run the '
                           'whole suite for them.', 'Name them in the rule lines and in any helper.', triggers))

    if info['lint_cache'] is False and not any(SCOPED_LINT.search(k) for k in info['scripts']):
        out.append(finding('L7', 'LOW', 'ESLint runs without --cache.', 'Add --cache to the lint script (and '
                           'gitignore .eslintcache), and lint changed files while working.', ['package.json']))
    if info['ts_incremental'] is False:
        out.append(finding('L7', 'LOW', 'tsconfig.json has no incremental build.', 'Set "incremental": true, or use '
                           'project references with tsc -b.', ['tsconfig.json']))

    if n_tests and not any(c['runs_tests'] for c in ci):
        where = ', '.join(c['file'] for c in ci) or 'no CI file found'
        out.append(finding('L8', 'INFO', f'No CI file runs the tests ({where}).',
                           'The agent\'s final full run is the only gate: make it mandatory in the rule lines, or add '
                           'a CI job.'))

    if n_tests and not hooks and not ws_hooks:
        out.append(finding('L9', 'INFO', 'No agent hook mentions tests.', 'Optional: a non-blocking hook that notes a '
                           'full-suite run on a dirty tree (see references/repo-changes.md).'))
    elif n_tests and not hooks and ws_hooks:
        out.append(finding('L9', 'INFO', 'A test hook exists only in the workspace settings.',
                           'It fires only for sessions started from the workspace, unless the project copies it.',
                           ws_hooks))

    return {
        'root': root,
        'name': os.path.basename(root),
        'stacks': info['stacks'],
        'runners': info['runners'],
        'selection': native,
        'test_files': n_tests,
        'test_script': info['test_script'],
        'scoped_scripts': scoped_scripts,
        'rule_files': own_rules,
        'helpers': own_helpers,
        'hooks': hooks,
        'ci': ci,
        'findings': out,
        'suggested_rule_lines': rule_lines(unit, triggers, scans),
    }


def rule_lines(unit, triggers, scans):
    if not unit:
        return ''
    lines = ['## Tests while working', '']
    for r in unit:
        scoped, one, full = COMMANDS[r]
        label = f' ({r})' if len(unit) > 1 else ''
        lines.append(f'- After each edit, run only the tests your change can reach{label}: `{scoped}`.')
        lines.append(f'- When a test fails, rerun only that test: `{one}`.')
    shown = [t for t in triggers if not t.endswith(('.lock', '-lock.json', '.sum', '-lock.yaml'))][:6]
    if shown:
        lines.append(f'- A change to {", ".join(f"`{t}`" for t in shown)} reaches every test: run the full suite then.')
    if scans:
        lines.append(f'- {len(scans)} test file(s) read source as text; run them on every source change.')
    fulls = ', '.join(f'`{COMMANDS[r][2]}`' for r in unit)
    lines.append(f'- Run the full suite ({fulls}) once, on the final commit, before opening a PR or handing off, '
                 'and say in the PR which commands ran.')
    return '\n'.join(lines)


def render(results, workspaces):
    out = ['# Agent loop audit', '']
    for ws in workspaces:
        g = guidance(ws)
        out.append(f'Workspace `{ws}`: rule files {", ".join(g) or "none"}; helpers '
                   f'{", ".join(helpers(ws, list_files(ws))) or "none"}; test hooks {len(test_hooks(ws))}.')
        out.append('')
    for r in results:
        out.append(f'## {r["name"]}')
        out.append('')
        sel = ', '.join(f'{k}: {v}' for k, v in r['selection'].items()) or 'none'
        out.append(f'- Stack: {", ".join(r["stacks"]) or "unknown"}; runners: {", ".join(r["runners"]) or "none found"}')
        out.append(f'- Test files: {r["test_files"]}; related-test selection: {sel}')
        out.append(f'- Test script: `{r["test_script"]}`' if r['test_script'] else '- Test script: none')
        out.append(f'- Rule files: {", ".join(r["rule_files"]) or "none"}; helpers: {", ".join(r["helpers"]) or "none"}; '
                   f'scoped scripts: {", ".join(r["scoped_scripts"]) or "none"}')
        out.append('')
        if r['findings']:
            out.append('| Id | Level | Finding | Recommendation |')
            out.append('| --- | --- | --- | --- |')
            for f in r['findings']:
                ev = f' ({", ".join(f["evidence"][:6])})' if f['evidence'] else ''
                out.append(f'| {f["id"]} | {f["level"]} | {f["message"]}{ev} | {f["recommendation"]} |'.replace('\n', ' '))
        else:
            out.append('No findings.')
        if r['suggested_rule_lines']:
            out += ['', 'Suggested rule lines:', '', '```markdown', r['suggested_rule_lines'], '```']
        out.append('')
    return '\n'.join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('paths', nargs='+')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--out')
    args = ap.parse_args(argv)
    results, workspaces = [], []
    for p in args.paths:
        if not os.path.isdir(p):
            print(f'not a folder: {p}', file=sys.stderr)
            return 2
        ws, roots = roots_for(p)
        if ws:
            workspaces.append(ws)
        results += [audit_project(r, ws) for r in roots]
    text = json.dumps({'workspaces': workspaces, 'projects': results}, indent=2) if args.json else render(results, workspaces)
    if args.out:
        with open(args.out, 'w', encoding='utf-8') as f:
            f.write(text + '\n')
        print(f'wrote {args.out}')
    else:
        print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())

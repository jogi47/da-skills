#!/usr/bin/env python3
"""test_audit.py: language-neutral helper for auditing a project's unit tests.

Python 3 standard library only. It finds test files in every repo under a root, counts test
cases, flags smells per file, splits the files into review slices with ready-made briefs,
compares repeated suite runs to find flaky and always-failing tests, and turns the reviewers'
TSVs into one statistics report.

Commands (run with --help on any of them):
  inventory   find repos, stacks, test files and test counts
  scan        per-file smell signals (signals.tsv)
  slices      split test files into review slices and write one brief per slice
  commands    print the run command per repo with machine-readable output
  compare     compare repeated run result files (JUnit XML, TRX, Jest/Vitest JSON,
              flutter --reporter json, go test -json)
  aggregate   merge reviewer TSVs, run results and signals into report.md and stats.json,
              including the property-test candidates (tests a property would replace)

Every command writes under --out (default: <root>/tmp/skills/test-audit/<YYYY-MM-DD>).
"""
from __future__ import annotations

import argparse
import collections
import csv
import datetime as _dt
import glob
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent

EXCLUDE_DIRS = {
    "node_modules", ".git", "bin", "obj", "build", "dist", ".dart_tool", "vendor", ".next",
    "coverage", "target", "venv", ".venv", "Pods", ".gradle", ".idea", ".vs", "out",
    "__pycache__", ".pytest_cache", ".turbo", ".nuxt", ".svelte-kit", "tmp", ".tox",
}

# ---------------------------------------------------------------------------------------------
# Languages: how to recognise a test file, and how to count test cases in it.
# Counts are definitions: a parameterised test (it.each, [Theory], @pytest.mark.parametrize,
# for-loops that generate tests) counts once. Runtime counts from `compare` will be higher.
# ---------------------------------------------------------------------------------------------

JS_EXT = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts")
JS_TEST = re.compile(r"^\s*(?:it|test|t\.test|specify)(?:\.(?:each|skip|only|todo|concurrent|failing|skipIf\([^)]*\)|runIf\([^)]*\)))*\s*(?:\(|`)")
JS_TITLE = re.compile(r"^\s*(?:it|test|t\.test|specify)(?:\.[\w]+(?:\([^)]*\))?)*\s*\(\s*(['\"`])(.*?)\1")
CS_TEST_ATTR = re.compile(r"^\s*\[(?:[\w.]+\.)?(Fact|Theory|Test|TestMethod|DataTestMethod|TestCase|TestCaseSource|SkippableFact|SkippableTheory)\b", re.M)
CS_METHOD = re.compile(r"^\s*(?:public|private|internal|protected)?\s*(?:async\s+)?(?:static\s+)?[\w<>\[\],. ?]+\s+(\w+)\s*\(")
PY_TEST = re.compile(r"^\s*(?:async\s+)?def\s+(test\w*)\s*\(")
DART_TEST = re.compile(r"^\s*(?:test|testWidgets|blocTest|testGoldens|patrolTest)\s*(?:<[^>]*>)?\s*\(")
DART_TITLE = re.compile(r"^\s*(?:test|testWidgets|blocTest|testGoldens|patrolTest)\s*(?:<[^>]*>)?\s*\(\s*(['\"])(.*?)\1")
GO_TEST = re.compile(r"^func\s+(Test\w*)\s*\(\s*\w+\s+\*testing\.T\s*\)")
GO_SUB = re.compile(r"\bt\.Run\(\s*\"(.*?)\"")
JVM_TEST = re.compile(r"^\s*@(Test|ParameterizedTest|RepeatedTest|TestFactory)\b", re.M)
JVM_METHOD = re.compile(r"^\s*(?:public|private|protected|internal)?\s*(?:fun|void|suspend fun|[\w<>]+)\s+`?([\w ]+?)`?\s*\(")
RB_TEST = re.compile(r"^\s*(?:it|specify|scenario|test)\s*(?:\(|['\"])")
RB_TITLE = re.compile(r"^\s*(?:it|specify|scenario|test)\s*\(?\s*(['\"])(.*?)\1")
PHP_TEST = re.compile(r"^\s*(?:public\s+)?function\s+(test\w+)\s*\(|@test\b|#\[Test\]")
SWIFT_TEST = re.compile(r"^\s*(?:func\s+(test\w+)\s*\(|@Test\b)")

INTEGRATION_HINT = re.compile(
    r"(?i)(^|[/\\._-])(e2e|integration|integrationtests|playwright|cypress|acceptance|functional|"
    r"smoke|system|ui-?tests|uitests|contract-?tests|load|perf|benchmark)s?([/\\._-]|$)")


def lang_of(path: str, text: str | None = None) -> str | None:
    p = path.replace("\\", "/")
    name = p.rsplit("/", 1)[-1]
    low = name.lower()
    if low.endswith(JS_EXT):
        if re.search(r"\.(test|spec)\.[mc]?[jt]sx?$", low) or "/__tests__/" in p or re.search(r"(^|/)(test|tests)/", p):
            return "js"
        return None
    if low.endswith(".cs"):
        return "csharp" if text is not None and CS_TEST_ATTR.search(text) else None
    if low.endswith(".py"):
        return "python" if (low.startswith("test_") or low.endswith("_test.py")) else None
    if low.endswith("_test.dart"):
        return "dart"
    if low.endswith("_test.go"):
        return "go"
    if low.endswith((".java", ".kt")):
        return "jvm" if text is not None and JVM_TEST.search(text) else None
    if low.endswith("_spec.rb") or (low.endswith("_test.rb")):
        return "ruby"
    if low.endswith("test.php"):
        return "php"
    if low.endswith("tests.swift") or low.endswith("test.swift"):
        return "swift"
    return None


def needs_text(path: str) -> bool:
    return path.lower().endswith((".cs", ".java", ".kt"))


def count_tests(lang: str, text: str) -> tuple[int, list[str]]:
    """Return (number of test definitions, titles)."""
    lines = text.splitlines()
    titles: list[str] = []
    n = 0
    if lang == "js":
        for ln in lines:
            if JS_TEST.match(ln):
                n += 1
                m = JS_TITLE.match(ln)
                if m:
                    titles.append(m.group(2))
    elif lang == "csharp":
        counted_block = False
        pending_title = False
        for ln in lines:
            s = ln.strip()
            if CS_TEST_ATTR.match(ln):
                if not counted_block:
                    n += 1
                    counted_block = True
                    pending_title = True
                continue
            if s.startswith("[") or not s or s.startswith("//"):
                continue
            if pending_title:
                m = CS_METHOD.match(ln)
                if m:
                    titles.append(m.group(1))
                pending_title = False
            counted_block = False
    elif lang == "python":
        for ln in lines:
            m = PY_TEST.match(ln)
            if m:
                n += 1
                titles.append(m.group(1))
    elif lang == "dart":
        for ln in lines:
            if DART_TEST.match(ln):
                n += 1
                m = DART_TITLE.match(ln)
                if m:
                    titles.append(m.group(2))
    elif lang == "go":
        for ln in lines:
            m = GO_TEST.match(ln)
            if m:
                n += 1
                titles.append(m.group(1))
            for sm in GO_SUB.finditer(ln):
                n += 1
                titles.append(sm.group(1))
    elif lang == "jvm":
        pending = False
        for ln in lines:
            if JVM_TEST.match(ln):
                n += 1
                pending = True
                continue
            if pending and ln.strip() and not ln.strip().startswith("@"):
                m = JVM_METHOD.match(ln)
                if m:
                    titles.append(m.group(1).strip())
                pending = False
    elif lang == "ruby":
        for ln in lines:
            if RB_TEST.match(ln):
                n += 1
                m = RB_TITLE.match(ln)
                if m:
                    titles.append(m.group(2))
    elif lang == "php":
        for ln in lines:
            m = PHP_TEST.search(ln)
            if m:
                n += 1
                if m.group(1):
                    titles.append(m.group(1))
    elif lang == "swift":
        for ln in lines:
            m = SWIFT_TEST.match(ln)
            if m:
                n += 1
                if m.group(1):
                    titles.append(m.group(1))
    return n, titles


# ---------------------------------------------------------------------------------------------
# Smell signals. Each is a lead for a reviewer, never a verdict.
# ---------------------------------------------------------------------------------------------

SIGNALS: dict[str, tuple[str, re.Pattern]] = {
    "skipped": ("disabled, focused or todo tests (never run, or hide the rest)", re.compile(
        r"\b(?:it|test|describe|context)\.(?:skip|only|todo)\b|\bx(?:it|describe|test)\s*\(|\bf(?:it|describe)\s*\(|"
        r"\{\s*(?:todo|skip)\s*:|\bt\.(?:skip|todo)\(|"
        r"Skip\s*=\s*\"|\[Ignore\b|\[Explicit\b|@pytest\.mark\.(?:skip|skipif|xfail)|@unittest\.skip|"
        r"\bskip:\s*(?:true|['\"])|\bt\.Skip(?:Now|f)?\(|@Disabled\b|@Ignore\b|(?m:^\s*pending\b)|markTestSkipped", re.M)),
    "conditional_skip": ("runs only in some environments (CI flag, env var, optional sample file): a silent skip", re.compile(
        r"\.(?:runIf|skipIf)\s*\(|@pytest\.mark\.skipif|\[SkippableFact|\[SkippableTheory|Skip\.If(?:Not)?\(|"
        r"\bskip:\s*!?\s*process\.env\.|@EnabledIf|@DisabledIf|@EnabledOnOs|@DisabledOnOs")),
    "expected_fail_label": ("title or comment says the test is expected to fail or a bug is known", re.compile(
        r"(?i)expected to fail|known (?:bug|defect|issue)|currently fails|fails today|BUG:")),
    "source_as_text": ("reads application source as text instead of running it (belongs in lint)", re.compile(
        r"(?:readFileSync|readFile|ReadAllText|ReadAllLines|File\.ReadAll|open\(|readAsString(?:Sync)?|"
        r"Files\.readString|File\.read|file_get_contents|os\.ReadFile|ioutil\.ReadFile|Path\([^)]*\)\.read_text)"
        r"[^\n]*(?:\.(?:js|jsx|ts|tsx|cs|py|dart|go|java|kt|rb|php|swift|scss|css|vue|svelte)['\"`]|['\"`/\\](?:src|lib|app)[/\\])")),
    "real_sleep": ("waits on real time (slow, and flaky under load)", re.compile(
        r"\bsetTimeout\s*\(|\bsleep\s*\(|Thread\.Sleep|Task\.Delay|time\.sleep|asyncio\.sleep|Future\.delayed|"
        r"time\.Sleep|Thread\.sleep|delay\(\d|new Promise\(\s*\(?\s*r(?:es(?:olve)?)?\s*\)?\s*=>\s*setTimeout|usleep\(")),
    "real_clock": ("reads the real clock (breaks near midnight, month end, DST, other time zones)", re.compile(
        r"Date\.now\(|new Date\(\s*\)|DateTime\.(?:Now|UtcNow|Today)\b|DateTimeOffset\.(?:Now|UtcNow)\b|"
        r"datetime\.(?:now|utcnow|today)\(|date\.today\(|DateTime\.now\(\)|time\.Now\(\)|LocalDate(?:Time)?\.now\(|"
        r"Instant\.now\(|System\.currentTimeMillis|Time\.now\b|\btime\(\)|Date\(\)\s*$")),
    "randomness": ("uses randomness without a seed", re.compile(
        r"Math\.random\(|new Random\(\s*\)|\brandom\.(?:random|randint|choice|shuffle)\(|Random\(\)\.|rand\.(?:Int|Intn|Float)|"
        r"\bfaker\.|Faker\(")),
    "raised_timeout": ("per-test or global timeout raised (often hides a slow or racing test)", re.compile(
        r"(?i)timeout\W{1,4}\d{4,}|jest\.setTimeout\(|@pytest\.mark\.timeout|\[Timeout\(\d{4,}|Timeout\s*=\s*\d{4,}|"
        r"timeout:\s*(?:const\s+)?Timeout\(|\.timeout\(\d{4,}")),
    "loose_assert": ("assertion that passes for almost any value", re.compile(
        r"toBeTruthy\(\)|toBeDefined\(\)|toBeFalsy\(\)|not\.toBeNull\(\)|not\.toBeUndefined\(\)|"
        r"\bassert(?:\.ok)?\(\s*[\w.$\[\]'\"]+\s*\)|Assert\.NotNull\(|Assert\.IsNotNull\(|Should\(\)\.NotBeNull\(\)|"
        r"assertIsNotNone\(|assertTrue\(\s*[\w.]+\s*\)|Assert\.True\(\s*[\w.]+\s*\)|\bassert\s+[\w.]+\s*$|isNotNull\b|"
        r"findsWidgets\b|Assert\.NotEmpty\(|assertNotNull\(|toBeGreaterThan\(0\)|\.length\)\.toBeGreaterThan\(", re.M)),
    "mock_interaction": ("asserts calls on a mock (fine at an outside boundary, a smell on internals)", re.compile(
        r"toHaveBeenCalled(?:Times|With)?\(|toBeCalled|calledOnce|callCount|\.Verify\(|\.Received\(|"
        r"DidNotReceive\(|assert_called|assert_not_called|\bverify\(|verifyNever\(|\btimes\(\d\)|\.mock\.calls")),
    "snapshot": ("snapshot or golden file (passes whatever was recorded)", re.compile(
        r"toMatchSnapshot|toMatchInlineSnapshot|matchesGoldenFile|Snapshot\.Match|\.verified\.|assert_match_snapshot|snapshot\.assert")),
    "dom_structure": ("pins markup or CSS classes instead of what the user sees", re.compile(
        r"querySelector(?:All)?\(|\.className\b|toHaveClass\(|container\.firstChild|nextElementSibling|"
        r"\.children\[\d|find\.byType\(|childNodes\[")),
    "real_io": ("may reach a real network, database, filesystem or process", re.compile(
        r"new HttpClient\(\)|\bfetch\(['\"`]https?://(?!localhost|127\.0\.0\.1)|axios\.(?:get|post)\(['\"`]https?://|"
        r"requests\.(?:get|post)\(|net\.connect\(|createConnection\(|mongoose\.connect\(|new SqlConnection\(|"
        r"child_process|spawnSync|execSync|Process\.Start\(|subprocess\.")),
    "example_table": ("table of examples run through one test (a property-test lead)", re.compile(
        r"\b(?:it|test|describe)\.each\b|@pytest\.mark\.parametrize|\[InlineData\(|\[TestCase\(|\[MemberData\(|"
        r"\[ClassData\(|@ParameterizedTest|@CsvSource|@ValueSource|@MethodSource|"
        r"for\s*\(\s*const\s*[\[{][^)]*\bof\b|\.forEach\(\s*\(?\s*[\[{]|for\s+_,\s*tt\s*:=\s*range|"
        r"for\s+\(final\s+\w+\s+in\s+(?:cases|examples|table)")),
    "property_test": ("existing property-based test (check seed, generator boundaries, oracle)", re.compile(
        r"\bfc\.(?:assert|property|asyncProperty|check)\(|from\s+['\"]fast-check['\"]|require\(['\"]fast-check['\"]\)|"
        r"@given\(|from\s+hypothesis\b|\[Property\b|Prop\.ForAll|Gen\.Select|\bGen\.\w+\.Sample\(|"
        r"@Property\b|\bcheckAll\(|\bforAll\(|rapid\.Check\(|quick\.Check\(|gopter\.|\bGlados\b|package:glados|"
        r"\bRantly\b|\bEris\\|SwiftCheck|\bproperty\(\s*['\"]")),
}

# Markers of UI tests, which are almost never property-test candidates (used for pbt_lead only).
UI_TEST = re.compile(r"\brender\(|\bpumpWidget\(|\btestWidgets\(|\bmount\(|\bscreen\.|\bshallow\(")

READ_CALL = re.compile(
    r"readFileSync|readFile\(|ReadAllText|ReadAllLines|readAsString|Files\.readString|file_get_contents|"
    r"os\.ReadFile|ioutil\.ReadFile|\.read_text\(|open\([^)]*\)\.read\(")
SRC_PATH = re.compile(
    r"['\"`][\w./\\-]*\.(?:js|jsx|ts|tsx|mjs|cs|py|dart|go|java|kt|rb|php|swift|scss|css|vue|svelte)['\"`]|"
    r"['\"`](?:\.\./)*(?:src|lib|app)['\"`/]")

ASSERTION = re.compile(
    r"\bexpect\s*[(.]|\bassert\w*\b|\bAssert\.|\.Should\(|\bShould\.|\bverify\w*\(|\bt\.(?:Error|Errorf|Fatal|Fatalf|Fail)\b|"
    r"\brequire\.\w+\(|\bXCTAssert|\bthrows\(|\bmust\b|\bshould\b|\bexpectLater\(|\bcheck\(")
FAKE_CLOCK = re.compile(
    r"useFakeTimers|setSystemTime|mock\.timers|vi\.setSystemTime|FakeTimeProvider|TimeProvider|freezegun|freeze_time|"
    r"time_machine|fakeAsync|withClock|Clock\.fixed|clock\s*[:=]|\bnow\s*[:=]|ISystemClock|IClock|FakeClock|"
    r"MockClock|sinon\.useFakeTimers|jest\.advanceTimersByTime|tick\(")


def norm_title(t: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w ]", " ", t.lower())).strip()


# ---------------------------------------------------------------------------------------------
# Discovery
# ---------------------------------------------------------------------------------------------

def find_repos(root: Path, max_depth: int = 3) -> list[Path]:
    """Git repos under root (root itself counts). Nested repos are separate entries."""
    repos = []
    for dirpath, dirnames, _ in os.walk(root):
        d = Path(dirpath)
        depth = len(d.relative_to(root).parts)
        if (d / ".git").exists():
            repos.append(d)
        dirnames[:] = [x for x in dirnames if x not in EXCLUDE_DIRS and not x.startswith(".")] if depth < max_depth else []
    return repos or [root]


def git_files(repo: Path) -> list[str] | None:
    """Tracked and untracked-but-not-ignored files, relative to repo; None when git is unavailable.

    Using git keeps worktree copies (.claude/worktrees, .git/worktrees), build output and other
    ignored folders out of the counts, which a plain directory walk would count again."""
    if not (repo / ".git").exists():
        return None
    try:
        res = subprocess.run(["git", "-C", str(repo), "ls-files", "-co", "--exclude-standard", "-z"],
                             capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    rels = []
    for p in res.stdout.decode(errors="ignore").split("\0"):
        if not p or p.endswith("/"):  # a trailing slash is a nested repo, listed as its own entry
            continue
        if any(part in EXCLUDE_DIRS for part in Path(p).parts[:-1]):
            continue
        rels.append(p)
    return rels


def workspace_dirs(repo: Path) -> list[Path]:
    """Package folders of a JS monorepo (pnpm-workspace.yaml or package.json workspaces)."""
    pats: list[str] = []
    y = repo / "pnpm-workspace.yaml"
    if y.exists():
        in_pkgs = False
        for ln in y.read_text(errors="ignore").splitlines():
            if re.match(r"^packages\s*:", ln):
                in_pkgs = True
                continue
            if in_pkgs:
                m = re.match(r"^\s+-\s*['\"]?([^'\"#]+?)['\"]?\s*(?:#.*)?$", ln)
                if m:
                    pats.append(m.group(1))
                elif ln.strip() and not ln.startswith((" ", "\t")):
                    in_pkgs = False
    pj = repo / "package.json"
    if pj.exists():
        try:
            ws = json.loads(pj.read_text(errors="ignore")).get("workspaces", [])
        except Exception:
            ws = []
        pats += ws.get("packages", []) if isinstance(ws, dict) else list(ws)
    dirs = set()
    for pat in pats:
        if pat.startswith("!"):
            continue
        for d in glob.glob(str(repo / pat)):
            dp = Path(d)
            if dp.is_dir() and (dp / "package.json").exists() and not (set(dp.relative_to(repo).parts) & EXCLUDE_DIRS):
                dirs.add(dp)
    return sorted(dirs, key=lambda p: -len(p.parts))


def detect_stack(repo: Path, rels: list[str] | None = None) -> list[str]:
    s = []
    pj = repo / "package.json"
    if pj.exists():
        try:
            data = json.loads(pj.read_text(errors="ignore"))
        except Exception:
            data = {}
        deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
        scripts = data.get("scripts", {})
        test_script = " ".join(v for k, v in scripts.items() if k.startswith("test"))
        for fw in ("vitest", "jest", "mocha", "ava", "jasmine", "@playwright/test", "cypress"):
            if fw in deps:
                s.append(fw)
        if "react-scripts" in deps and "jest" not in s:
            s.append("jest(react-scripts)")
        if "node --test" in test_script:
            s.append("node:test")
        if not s:
            s.append("node")
    if rels is not None:
        has_dotnet = any(r.endswith((".sln", ".csproj")) for r in rels)
    else:
        has_dotnet = bool(list(repo.glob("*.sln"))) or any(
            not (set(p.relative_to(repo).parts) & EXCLUDE_DIRS) for p in repo.glob("**/*.csproj"))
    if has_dotnet:
        s.append("dotnet")
    if (repo / "pubspec.yaml").exists():
        s.append("flutter/dart")
    if (repo / "go.mod").exists():
        s.append("go")
    if any((repo / f).exists() for f in ("pyproject.toml", "pytest.ini", "setup.cfg", "requirements.txt", "tox.ini")):
        s.append("python")
    if (repo / "pom.xml").exists() or list(repo.glob("build.gradle*")):
        s.append("jvm")
    if (repo / "Gemfile").exists():
        s.append("ruby")
    if (repo / "composer.json").exists():
        s.append("php")
    if (repo / "Package.swift").exists() or list(repo.glob("*.xcodeproj")):
        s.append("swift")
    return s


def iter_files(repo: Path, nested: set[Path]):
    rels = git_files(repo)
    if rels is not None:
        for r in rels:
            p = repo / r
            if not any(n == p or n in p.parents for n in nested):
                yield p
        return
    for dirpath, dirnames, filenames in os.walk(repo):
        d = Path(dirpath)
        # Hidden folders hold tool state and worktree copies (.claude, .idea), not the project's tests.
        dirnames[:] = [x for x in dirnames if x not in EXCLUDE_DIRS and not x.startswith(".") and not (d / x) in nested]
        for f in filenames:
            yield d / f


def discover(root: Path, include_integration: bool) -> dict:
    """One entry per repo, or per workspace package when the repo is a JS monorepo."""
    repos = find_repos(root)
    repo_set = set(repos)
    out = {"root": str(root), "generated": _dt.datetime.now().isoformat(timespec="seconds"), "repos": []}
    for repo in repos:
        nested = {r for r in repo_set if r != repo and repo in r.parents}
        all_files = list(iter_files(repo, nested))
        units = [*workspace_dirs(repo), repo]  # deepest first; the repo takes what no package owns
        owned: dict[Path, list[Path]] = collections.defaultdict(list)
        for f in all_files:
            owner = next(u for u in units if u == repo or u in f.parents)
            owned[owner].append(f)
        for unit in units:
            entry = _discover_unit(root, unit, owned.get(unit, []), include_integration)
            out["repos"].append(entry)
    return out


def _discover_unit(root: Path, repo: Path, paths: list[Path], include_integration: bool) -> dict:
    files = []
    for f in paths:
        rel = str(f.relative_to(repo))
        text = None
        if needs_text(rel):
            try:
                text = f.read_text(errors="ignore")
            except Exception:
                continue
        lang = lang_of(rel, text)
        if not lang:
            continue
        if text is None:
            try:
                text = f.read_text(errors="ignore")
            except Exception:
                continue
        n, titles = count_tests(lang, text)
        if n == 0 and lang in ("js",):
            continue  # helper inside __tests__ or a test/ folder
        kind = "integration" if INTEGRATION_HINT.search(rel) else "unit"
        files.append({"file": rel, "lang": lang, "kind": kind, "tests": n, "titles": titles})
    unit = [x for x in files if x["kind"] == "unit"]
    integ = [x for x in files if x["kind"] == "integration"]
    return {
        "repo": str(repo.relative_to(root)) if repo != root else ".",
        "path": str(repo),
        "stack": detect_stack(repo, [str(p.relative_to(repo)) for p in paths]),
        "unit_files": len(unit), "unit_tests": sum(x["tests"] for x in unit),
        "integration_files": len(integ), "integration_tests": sum(x["tests"] for x in integ),
        "files": files if include_integration else unit,
        "integration_paths": sorted({str(Path(x["file"]).parent) for x in integ})[:20],
    }


# ---------------------------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------------------------

def unit_tag(r: dict) -> str:
    """File-name-safe label for an inventory entry: run files are named <tag>-<n>.<ext>."""
    return re.sub(r"[^\w-]+", "-", r["repo"] if r["repo"] != "." else Path(r["path"]).name).strip("-")


def default_out(root: Path) -> Path:
    return root / "tmp" / "skills" / "test-audit" / _dt.date.today().isoformat()


def load_inventory(out: Path) -> dict:
    p = out / "inventory.json"
    if not p.exists():
        sys.exit(f"no {p}; run `inventory` first")
    return json.loads(p.read_text())


def cmd_inventory(a):
    root = Path(a.root).resolve()
    out = Path(a.out).resolve() if a.out else default_out(root)
    out.mkdir(parents=True, exist_ok=True)
    inv = discover(root, a.include_integration)
    (out / "inventory.json").write_text(json.dumps(inv, indent=1))
    rows = [r for r in inv["repos"] if r["unit_files"] or r["integration_files"]]
    print(f"root: {root}\nout:  {out}\n")
    print(f"| Repo | Stack | Unit files | Unit tests | Integration/e2e files (not audited{' - included' if a.include_integration else ''}) |")
    print("|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['repo']} | {', '.join(r['stack']) or '?'} | {r['unit_files']} | {r['unit_tests']} | {r['integration_files']} |")
    print(f"| **Total** | | **{sum(r['unit_files'] for r in rows)}** | **{sum(r['unit_tests'] for r in rows)}** | {sum(r['integration_files'] for r in rows)} |")
    empty = [r["repo"] for r in inv["repos"] if not (r["unit_files"] or r["integration_files"])]
    if empty:
        print(f"\nRepos with no test files found: {', '.join(empty)}")
    print("\nTest counts are definitions (a parameterised test counts once). Check a sample against the real runner.")


def cmd_scan(a):
    root = Path(a.root).resolve()
    out = Path(a.out).resolve() if a.out else default_out(root)
    inv = load_inventory(out)
    names = list(SIGNALS)
    title_index: dict[str, list[str]] = collections.defaultdict(list)
    rows = []
    for r in inv["repos"]:
        for f in r["files"]:
            p = Path(r["path"]) / f["file"]
            try:
                text = p.read_text(errors="ignore")
            except Exception:
                continue
            counts = {k: len(rx.findall(text)) for k, (_, rx) in SIGNALS.items()}
            if not counts["source_as_text"] and READ_CALL.search(text) and SRC_PATH.search(text):
                counts["source_as_text"] = 1  # path built on another line, then read
            fake = bool(FAKE_CLOCK.search(text))
            if fake:
                counts["real_clock"] = 0
            asserts = len(ASSERTION.findall(text))
            for t in f["titles"]:
                nt = norm_title(t)
                if len(nt) > 8:
                    title_index[nt].append(f"{r['repo']}/{f['file']}")
            risk = (3 * counts["source_as_text"] + 2 * counts["real_sleep"] + 2 * counts["real_clock"]
                    + 2 * counts["skipped"] + 2 * counts["expected_fail_label"] + counts["loose_assert"]
                    + counts["dom_structure"] + counts["snapshot"] + counts["raised_timeout"] + counts["real_io"]
                    + counts["randomness"] + (5 if f["tests"] and asserts == 0 else 0))
            # Property-test lead: example tables and long runs of tests on logic. UI files score 0,
            # files that already use a property library are judged as such and not re-proposed, and
            # assertions on mock calls lower the score, since wiring tests are rarely candidates.
            ui = bool(UI_TEST.search(text))
            pbt_lead = 0 if ui or counts["property_test"] else max(
                0, 3 * counts["example_table"] + f["tests"] // 5 - counts["mock_interaction"])
            rows.append({"repo": r["repo"], "file": f["file"], "lang": f["lang"], "kind": f["kind"],
                         "tests": f["tests"], "assertions": asserts, "no_assert": int(f["tests"] > 0 and asserts == 0),
                         **counts, "fake_clock": int(fake), "ui": int(ui), "pbt_lead": pbt_lead, "risk": risk})
    dups = {t: fs for t, fs in title_index.items() if len(fs) > 1}
    dup_by_file = collections.Counter()
    for fs in dups.values():
        for x in fs:
            dup_by_file[x] += 1
    for row in rows:
        row["dup_titles"] = dup_by_file.get(f"{row['repo']}/{row['file']}", 0)
    cols = ["repo", "file", "lang", "kind", "tests", "assertions", "no_assert", *names, "fake_clock", "ui", "dup_titles",
            "pbt_lead", "risk"]
    with open(out / "signals.tsv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, delimiter="\t")
        w.writeheader()
        for row in sorted(rows, key=lambda x: (x["repo"], x["file"])):
            w.writerow(row)
    (out / "duplicate-titles.json").write_text(json.dumps(
        dict(sorted(dups.items(), key=lambda kv: -len(kv[1]))), indent=1))
    # summary
    print(f"wrote {out/'signals.tsv'} ({len(rows)} files) and duplicate-titles.json ({len(dups)} repeated titles)\n")
    print("| Signal | Files | Hits | Meaning |\n|---|---|---|---|")
    for k in [*names, "no_assert"]:
        files = sum(1 for x in rows if x[k])
        hits = sum(x[k] for x in rows)
        meaning = SIGNALS[k][0] if k in SIGNALS else "file has tests but no assertion call"
        print(f"| {k} | {files} | {hits} | {meaning} |")
    print("\nHighest-risk files (read these first):")
    for x in sorted(rows, key=lambda x: -x["risk"])[:15]:
        hot = ", ".join(f"{k}={x[k]}" for k in [*names, "no_assert"] if x[k])
        print(f"  {x['risk']:>4}  {x['repo']}/{x['file']}  ({hot})")
    print("\nStrongest property-test leads (example tables and long runs of logic tests; a lead, not a verdict):")
    for x in [x for x in sorted(rows, key=lambda x: -x["pbt_lead"]) if x["pbt_lead"]][:15]:
        print(f"  {x['pbt_lead']:>4}  {x['repo']}/{x['file']}  (tests={x['tests']}, example_table={x['example_table']})")
    existing = [x for x in rows if x["property_test"]]
    print(f"\nFiles that already use a property-test library: {len(existing)}"
          + ("".join(f"\n  {x['repo']}/{x['file']}" for x in existing[:15])))


def cmd_slices(a):
    root = Path(a.root).resolve()
    out = Path(a.out).resolve() if a.out else default_out(root)
    inv = load_inventory(out)
    sig, lead = {}, {}
    sp = out / "signals.tsv"
    if sp.exists():
        for row in csv.DictReader(open(sp), delimiter="\t"):
            sig[(row["repo"], row["file"])] = int(row["risk"])
            lead[(row["repo"], row["file"])] = int(row.get("pbt_lead") or 0)
    tmpl = (SKILL_DIR / "references" / "reviewer-brief.md").read_text()
    tmpl = tmpl.split("<!-- BRIEF START -->", 1)[-1].strip()
    (out / "slices").mkdir(exist_ok=True)
    (out / "briefs").mkdir(exist_ok=True)
    (out / "reviews").mkdir(exist_ok=True)
    manifest = []
    for r in inv["repos"]:
        files = sorted(r["files"], key=lambda f: f["file"])
        if not files:
            continue
        budget = a.max_tests
        chunks, cur, cur_n = [], [], 0
        for f in files:
            if cur and (cur_n + f["tests"] > budget or len(cur) >= a.max_files):
                chunks.append(cur)
                cur, cur_n = [], 0
            cur.append(f)
            cur_n += f["tests"]
        if cur:
            chunks.append(cur)
        base = unit_tag(r)
        for i, ch in enumerate(chunks):
            sid = base if len(chunks) == 1 else f"{base}-{i:02d}"
            lst = out / "slices" / f"{sid}.txt"
            lst.write_text("\n".join(f["file"] for f in ch) + "\n")
            n = sum(f["tests"] for f in ch)
            risky = sorted(ch, key=lambda f: -sig.get((r["repo"], f["file"]), 0))[:15]
            leads = [f for f in sorted(ch, key=lambda f: -lead.get((r["repo"], f["file"]), 0))
                     if lead.get((r["repo"], f["file"]), 0)][:10]
            leads_txt = ("\n".join(f"  - {f['file']} (lead {lead[(r['repo'], f['file'])]}, {f['tests']} tests)" for f in leads)
                         or "  (none flagged by the scanner; still look for runs of same-function tests)")
            brief = (tmpl.replace("{SLICE_ID}", sid).replace("{REPO_PATH}", r["path"])
                     .replace("{STACK}", ", ".join(r["stack"]) or "unknown")
                     .replace("{FILE_LIST}", str(lst)).replace("{N_FILES}", str(len(ch))).replace("{N_TESTS}", str(n))
                     .replace("{OUT_DIR}", str(out / "reviews"))
                     .replace("{RUBRIC}", str(SKILL_DIR / "references" / "rubric.md"))
                     .replace("{SIGNALS}", str(sp) if sp.exists() else "(no signals.tsv; run scan)")
                     .replace("{RISKY}", "\n".join(f"  - {f['file']} (risk {sig.get((r['repo'], f['file']), 0)})" for f in risky))
                     .replace("{PBT_LEADS}", leads_txt)
                     .replace("{REPO}", r["repo"]))
            (out / "briefs" / f"{sid}.md").write_text(brief + "\n")
            manifest.append({"slice": sid, "repo": r["repo"], "repo_path": r["path"], "files": len(ch), "tests": n,
                             "list": str(lst), "brief": str(out / "briefs" / f"{sid}.md")})
    (out / "slices.json").write_text(json.dumps(manifest, indent=1))
    print(f"{len(manifest)} slices (max {a.max_tests} tests / {a.max_files} files each); briefs in {out/'briefs'}\n")
    print("| Slice | Repo | Files | Tests |\n|---|---|---|---|")
    for m in manifest:
        print(f"| {m['slice']} | {m['repo']} | {m['files']} | {m['tests']} |")


RUN_HINTS = {
    "jest": "npx jest --ci --json --outputFile={out}/runs/{repo}-{i}.json",
    "jest(react-scripts)": "CI=true npx react-scripts test --watchAll=false --json --outputFile={out}/runs/{repo}-{i}.json",
    "vitest": "npx vitest run --reporter=json --outputFile={out}/runs/{repo}-{i}.json",
    "mocha": "npx mocha --reporter xunit --reporter-option output={out}/runs/{repo}-{i}.xml",
    "node:test": "node --test --test-reporter=junit --test-reporter-destination={out}/runs/{repo}-{i}.xml <the repo's test glob>",
    "dotnet": "dotnet test --logger \"trx;LogFileName={out}/runs/{repo}-{i}.trx\" <the unit test project or solution>",
    "flutter/dart": "flutter test --reporter json > {out}/runs/{repo}-{i}.jsonl   (pure Dart: dart test --reporter json)",
    "go": "go test -json ./... > {out}/runs/{repo}-{i}.gojson",
    "python": "python -m pytest -q -p no:cacheprovider --junitxml={out}/runs/{repo}-{i}.xml <unit test path>",
    "jvm": "mvn -q test  (then copy target/surefire-reports/*.xml)  |  ./gradlew test (build/test-results/test/*.xml) into {out}/runs/{repo}-{i}/",
    "ruby": "bundle exec rspec --format RspecJunitFormatter --out {out}/runs/{repo}-{i}.xml",
    "php": "vendor/bin/phpunit --log-junit {out}/runs/{repo}-{i}.xml",
    "swift": "swift test --xunit-output {out}/runs/{repo}-{i}.xml",
}


def cmd_commands(a):
    root = Path(a.root).resolve()
    out = Path(a.out).resolve() if a.out else default_out(root)
    inv = load_inventory(out)
    (out / "runs").mkdir(exist_ok=True)
    print("Run each command 3 times (i = 1, 2, 3) from the repo folder, one repo at a time, with the project's own\n"
          "test script and environment where it has one (read its package.json, README or CI file first). These are\n"
          "starting points: keep the project's flags, change only the reporter and the output path.\n")
    for r in inv["repos"]:
        if not r["files"]:
            continue
        tag = unit_tag(r)
        print(f"## {r['repo']}  ({', '.join(r['stack'])})  cd {r['path']}")
        shown = False
        pj = Path(r["path"]) / "package.json"
        if pj.exists():
            try:
                scripts = json.loads(pj.read_text(errors="ignore")).get("scripts", {})
            except Exception:
                scripts = {}
            for k, v in scripts.items():
                if k == "test" or k.startswith("test:"):
                    print(f"   project script `{k}`: {v}")
        for st in r["stack"]:
            if st in RUN_HINTS:
                print("   " + RUN_HINTS[st].format(out=out, repo=tag, i="{i}"))
                shown = True
        if not shown:
            print("   (no known runner: find the project's test command and a JUnit XML or JSON reporter)")
        print()
    print(f"Then: test_audit.py compare --out {out}")


# ----- run result parsing ------------------------------------------------------------------

def _status(s: str) -> str:
    s = (s or "").lower()
    if s in ("passed", "pass", "success", "ok"):
        return "pass"
    if s in ("failed", "fail", "failure", "error", "timedout", "aborted"):
        return "fail"
    if s in ("skipped", "pending", "todo", "disabled", "notexecuted", "inconclusive", "skip"):
        return "skip"
    return s or "unknown"


def parse_result_file(p: Path) -> dict[str, str]:
    name = p.name.lower()
    text = p.read_text(errors="ignore")
    res: dict[str, str] = {}
    if name.endswith(".trx"):
        root = ET.fromstring(text)
        ns = {"t": root.tag.split("}")[0].strip("{")} if root.tag.startswith("{") else {}
        q = ".//t:UnitTestResult" if ns else ".//UnitTestResult"
        for e in root.findall(q, ns):
            res[e.get("testName")] = _status(e.get("outcome"))
        return res
    if name.endswith(".xml"):
        root = ET.fromstring(text)
        for tc in root.iter("testcase"):
            key = f"{tc.get('classname', '')}::{tc.get('name')}"
            failed = tc.find("failure") is not None or tc.find("error") is not None
            skipped = tc.find("skipped") is not None
            if failed and skipped:
                res[key] = "fail-todo"  # node:test reports a failing { todo } like this; it never fails the run
            else:
                res[key] = "fail" if failed else ("skip" if skipped else "pass")
        return res
    if name.endswith(".gojson"):
        for ln in text.splitlines():
            try:
                e = json.loads(ln)
            except Exception:
                continue
            if e.get("Test") and e.get("Action") in ("pass", "fail", "skip"):
                res[f"{e.get('Package')}::{e['Test']}"] = _status(e["Action"])
        return res
    if name.endswith(".jsonl"):  # flutter / dart test --reporter json
        names, groups = {}, {}
        for ln in text.splitlines():
            try:
                e = json.loads(ln)
            except Exception:
                continue
            if e.get("type") == "testStart":
                t = e["test"]
                names[t["id"]] = f"{(t.get('url') or t.get('root_url') or '').rsplit('/', 1)[-1]}::{t['name']}"
            elif e.get("type") == "testDone" and not e.get("hidden"):
                st = "skip" if e.get("skipped") else ("pass" if e.get("result") == "success" else "fail")
                res[names.get(e["testID"], str(e["testID"]))] = st
        return res
    if name.endswith(".json"):  # Jest / Vitest JSON
        d = json.loads(text)
        for s in d.get("testResults", []):
            fname = s.get("name", "") or s.get("testFilePath", "")
            ar = s.get("assertionResults") or s.get("testResults") or []
            for t in ar:
                res[f"{fname}::{t.get('fullName') or t.get('title')}"] = _status(t.get("status"))
            if not ar:
                res[f"{fname}::<suite>"] = _status(s.get("status"))  # suite failed to load
        return res
    raise ValueError(f"unknown result format: {p}")


def _never_ran(unit: dict | None, keys: set[str]) -> list[str] | None:
    """Inventoried JS test files that appear in no run. Only Jest/Vitest JSON names files by
    absolute path, so other formats return None rather than a false list. A file here usually
    sits outside the runner's include pattern (wrong suffix, wrong folder) and has never run."""
    if not unit:
        return None
    ran = set()
    for k in keys:
        f = k.split("::", 1)[0]
        if os.path.isabs(f):
            ran.add(str(Path(f).resolve()))
    if not ran:
        return None
    base = Path(unit["path"])
    return sorted(f["file"] for f in unit["files"]
                  if f["lang"] == "js" and str((base / f["file"]).resolve()) not in ran)


def cmd_compare(a):
    root = Path(a.root).resolve()
    out = Path(a.out).resolve() if a.out else default_out(root)
    rd = out / "runs"
    files = sorted(Path(x) for x in glob.glob(str(rd / "*")) if not x.endswith(".log"))
    groups: dict[str, list[Path]] = collections.defaultdict(list)
    for f in files:
        tag = re.sub(r"-\d+(\.\w+)?$", "", f.stem if f.is_file() else f.name)
        if f.is_dir():
            groups[tag].append(f)
        else:
            groups[tag].append(f)
    summary = {}
    inv_path = out / "inventory.json"
    units = {unit_tag(r): r for r in json.loads(inv_path.read_text())["repos"]} if inv_path.exists() else {}
    print("| Repo | Runs | Tests (runtime) | Always pass | Always fail | Flipped (flaky seen) | Failing todo | Skipped |\n|---|---|---|---|---|---|---|---|")
    for tag, fs in sorted(groups.items()):
        runs = []
        for f in fs:
            try:
                if f.is_dir():
                    merged = {}
                    for x in sorted(f.glob("*.xml")):
                        merged.update(parse_result_file(x))
                    runs.append(merged)
                else:
                    runs.append(parse_result_file(f))
            except Exception as ex:
                print(f"  ! {f}: {ex}", file=sys.stderr)
        if not runs:
            continue
        keys = set().union(*[r.keys() for r in runs])
        cat = collections.defaultdict(list)
        for k in sorted(keys):
            st = [r.get(k, "missing") for r in runs]
            uniq = set(st)
            if uniq == {"pass"}:
                cat["always_pass"].append(k)
            elif uniq <= {"skip"}:
                cat["skipped"].append(k)
            elif "fail-todo" in uniq:
                cat["failing_todo"].append(k)
            elif uniq <= {"fail"}:
                cat["always_fail"].append(k)
            else:
                cat["flipped"].append((k, st))
        summary[tag] = {"runs": len(runs), "tests": len(keys), **{c: v for c, v in cat.items()}}
        never = _never_ran(units.get(tag), keys)
        if never is not None:
            summary[tag]["never_ran"] = never
        print(f"| {tag} | {len(runs)} | {len(keys)} | {len(cat['always_pass'])} | {len(cat['always_fail'])} | "
              f"{len(cat['flipped'])} | {len(cat['failing_todo'])} | {len(cat['skipped'])} |")
    (out / "runs.json").write_text(json.dumps(summary, indent=1, default=list))
    for tag, s in summary.items():
        for c in ("never_ran", "always_fail", "flipped", "failing_todo"):
            for item in s.get(c, [])[:20]:
                print(f"  {tag} {c}: {item if isinstance(item, str) else item[0] + '  ' + str(item[1])}")
    print(f"\nwrote {out/'runs.json'}. One flip is proof of a flaky test; zero flips in 3 runs is not proof of none.")


# ----- aggregate ---------------------------------------------------------------------------

CATS = ["good", "weak", "impl_pinned", "unnecessary", "duplicate", "flaky_risk"]
CAT_LABEL = {"good": "Good", "weak": "Weak", "impl_pinned": "Impl-pinned", "unnecessary": "Unnecessary",
             "duplicate": "Duplicate", "flaky_risk": "Flaky risk"}
# Second verdict, separate from the categories: example tests a property would replace, and properties to add.
# Optional in the TSV so reviews written before these columns existed still aggregate.
PBT_COLS = ["pbt_replace", "pbt_props"]


def cmd_aggregate(a):
    root = Path(a.root).resolve()
    out = Path(a.out).resolve() if a.out else default_out(root)
    manifest = {m["slice"]: m for m in json.loads((out / "slices.json").read_text())} if (out / "slices.json").exists() else {}
    tsvs = sorted(glob.glob(str(out / "reviews" / "*.tsv")))
    if not tsvs:
        sys.exit(f"no reviewer TSVs in {out/'reviews'}")
    per_repo = collections.defaultdict(collections.Counter)
    actions = collections.defaultdict(collections.Counter)
    reads = collections.defaultdict(collections.Counter)
    worst = []
    pbt = []
    problems = []
    for t in tsvs:
        sid = Path(t).stem
        repo = manifest.get(sid, {}).get("repo", sid)
        for i, row in enumerate(csv.DictReader(open(t), delimiter="\t"), 2):
            try:
                vals = {c: int(row.get(c) or 0) for c in ["tests", *CATS, "skipped", *PBT_COLS]}
            except ValueError:
                problems.append(f"{sid}:{i} non-numeric count")
                continue
            if sum(vals[c] for c in CATS) != vals["tests"]:
                problems.append(f"{sid}:{i} {row.get('file')} categories sum {sum(vals[c] for c in CATS)} != tests {vals['tests']}")
            if vals["pbt_replace"] > vals["tests"]:
                problems.append(f"{sid}:{i} {row.get('file')} pbt_replace {vals['pbt_replace']} > tests {vals['tests']}")
            if vals["pbt_replace"] and not vals["pbt_props"]:
                problems.append(f"{sid}:{i} {row.get('file')} pbt_replace {vals['pbt_replace']} with no property proposed")
            if vals["pbt_replace"] or vals["pbt_props"]:
                per_repo[repo]["pbt_files"] += 1
                pbt.append((vals["pbt_replace"], vals["pbt_props"], repo, row.get("file"), row.get("note", "")))
            per_repo[repo]["files"] += 1
            per_repo[repo].update(vals)
            act = (row.get("action") or "").strip().upper() or "?"
            actions[repo][act] += 1
            rd = (row.get("read") or "").strip() or "?"
            reads[repo][rd] += 1
            if rd == "scan":
                per_repo[repo]["tests_scan_only"] += vals["tests"]
            bad = vals["tests"] - vals["good"]
            if bad:
                worst.append((bad, repo, row.get("file"), act, row.get("note", "")))
    runs = json.loads((out / "runs.json").read_text()) if (out / "runs.json").exists() else {}
    total = collections.Counter()
    lines = [f"# Unit test audit: {root.name}", "",
             f"Generated {_dt.datetime.now():%Y-%m-%d %H:%M}. Tests are definitions (a parameterised test counts once).", "",
             "## Statistics", "",
             "| Repo | Files | Tests | " + " | ".join(CAT_LABEL[c] for c in CATS) + " | Good % | Read in full |",
             "|---|" + "---|" * (len(CATS) + 4)]
    for repo in sorted(per_repo):
        c = per_repo[repo]
        total.update(c)
        full = reads[repo].get("full", 0)
        lines.append(f"| {repo} | {c['files']} | {c['tests']} | " + " | ".join(str(c[x]) for x in CATS)
                     + f" | {100 * c['good'] / max(c['tests'], 1):.0f}% | {full}/{c['files']} files |")
    lines.append(f"| **Total** | **{total['files']}** | **{total['tests']}** | " + " | ".join(f"**{total[x]}**" for x in CATS)
                 + f" | **{100 * total['good'] / max(total['tests'], 1):.0f}%** | |")
    bad_total = total["tests"] - total["good"]
    lines += ["", "## What needs doing", "",
              "| Action | Tests |", "|---|---|",
              f"| Remove (unnecessary + duplicate) | {total['unnecessary'] + total['duplicate']} |",
              f"| Rewrite (weak + impl-pinned) | {total['weak'] + total['impl_pinned']} |",
              f"| Fix the timing (flaky risk) | {total['flaky_risk']} |",
              f"| Disabled, todo or focused (decide: fix, ticket or delete) | {total['skipped']} |",
              f"| **Total needing work** | **{bad_total}** |", "",
              "| Repo | " + " | ".join(["KEEP", "FIX", "MERGE", "SPLIT", "REMOVE", "MOVE"]) + " |",
              "|---|" + "---|" * 6]
    for repo in sorted(actions):
        lines.append(f"| {repo} | " + " | ".join(str(actions[repo].get(x, 0)) for x in ["KEEP", "FIX", "MERGE", "SPLIT", "REMOVE", "MOVE"]) + " |")
    lines += ["", "## Property-test candidates", "",
              "Example tests that one property each (plus kept anchor and past-bug examples) would replace. An estimate "
              "from reading: removal waits until mutation testing shows the new suite kills at least every mutant the "
              "old one did (rubric, \"When the examples a property covers may be removed\").", "",
              "| Repo | Candidate files | Tests replaceable | Properties to add | Net change in tests |", "|---|---|---|---|---|"]
    for repo in sorted(per_repo):
        c = per_repo[repo]
        lines.append(f"| {repo} | {c['pbt_files']} | {c['pbt_replace']} | {c['pbt_props']} | "
                     f"{c['pbt_props'] - c['pbt_replace']:+d} |")
    lines.append(f"| **Total** | **{total['pbt_files']}** | **{total['pbt_replace']}** | **{total['pbt_props']}** | "
                 f"**{total['pbt_props'] - total['pbt_replace']:+d}** |")
    if pbt:
        lines += ["", "| Replaceable | Properties | Repo | File | Rule |", "|---|---|---|---|---|"]
        for rep, props, repo, f, note in sorted(pbt, key=lambda x: (-x[0], -x[1]))[:a.top]:
            lines.append(f"| {rep} | {props} | {repo} | `{f}` | {note.replace('|', '/')} |")
    else:
        lines += ["", "No reviewer proposed a property test (or the TSVs predate the `pbt_replace` and `pbt_props` columns)."]
    scan_only = total["tests_scan_only"]
    lines += ["", "## Confidence", ""]
    for repo in sorted(reads):
        r = reads[repo]
        lines.append(f"- {repo}: full {r.get('full', 0)}, partial {r.get('partial', 0)}, scan only {r.get('scan', 0)} files.")
    if scan_only:
        lines.append(f"- {scan_only} tests ({100 * scan_only / max(total['tests'], 1):.0f}%) were judged from titles and signals only; "
                     "their Good count is an upper bound.")
    if runs:
        lines += ["", "## Repeated runs", "",
                  "| Suite | Runs | Runtime tests | Always fail | Flipped (flaky seen) | Failing todo | Skipped |",
                  "|---|---|---|---|---|---|---|"]
        for tag, s in runs.items():
            lines.append(f"| {tag} | {s['runs']} | {s['tests']} | {len(s.get('always_fail', []))} | {len(s.get('flipped', []))} | "
                         f"{len(s.get('failing_todo', []))} | {len(s.get('skipped', []))} |")
    lines += ["", "## Worst files", "", "| Bad tests | Repo | File | Action | Note |", "|---|---|---|---|---|"]
    for bad, repo, f, act, note in sorted(worst, key=lambda x: -x[0])[:a.top]:
        lines.append(f"| {bad} | {repo} | `{f}` | {act} | {note.replace('|', '/')} |")
    lines += ["", "Per-slice findings with file:line examples: `reviews/*.md`. Per-file verdicts: `reviews/*.tsv`."]
    if problems:
        lines += ["", "## Data problems in reviewer TSVs", ""] + [f"- {p}" for p in problems[:30]]
    (out / "report.md").write_text("\n".join(lines) + "\n")
    stats = {"per_repo": {k: dict(v) for k, v in per_repo.items()}, "total": dict(total),
             "actions": {k: dict(v) for k, v in actions.items()}, "reads": {k: dict(v) for k, v in reads.items()}}
    (out / "stats.json").write_text(json.dumps(stats, indent=1))
    print("\n".join(lines))
    print(f"\nwrote {out/'report.md'} and stats.json")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--root", default=".", help="project root (a repo or a folder of repos)")
        p.add_argument("--out", help="output folder (default <root>/tmp/skills/test-audit/<date>)")
        return p

    p = common(sub.add_parser("inventory", help="find repos, stacks, test files and counts"))
    p.add_argument("--include-integration", action="store_true", help="also audit integration/e2e test files")
    p.set_defaults(fn=cmd_inventory)
    common(sub.add_parser("scan", help="per-file smell signals")).set_defaults(fn=cmd_scan)
    p = common(sub.add_parser("slices", help="split files into review slices and write briefs"))
    p.add_argument("--max-tests", type=int, default=900, help="test budget per slice (default 900)")
    p.add_argument("--max-files", type=int, default=120, help="file budget per slice (default 120)")
    p.set_defaults(fn=cmd_slices)
    common(sub.add_parser("commands", help="print run commands with machine-readable output")).set_defaults(fn=cmd_commands)
    common(sub.add_parser("compare", help="compare repeated run results in <out>/runs")).set_defaults(fn=cmd_compare)
    p = common(sub.add_parser("aggregate", help="merge reviewer TSVs into report.md"))
    p.add_argument("--top", type=int, default=25)
    p.set_defaults(fn=cmd_aggregate)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()

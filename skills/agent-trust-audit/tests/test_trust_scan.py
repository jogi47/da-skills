"""Tests for the agent trust audit scan.

Run from the skill folder: python3 -m unittest discover -s tests
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.dont_write_bytecode = True
import trust_scan as ts  # noqa: E402


def write(root, rel, text=""):
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def found(result, layer, signal):
    for row in result["layers"][layer]:
        if row["signal"] == signal:
            return row["found"]
    raise KeyError(signal)


def git_init(root):
    subprocess.run(["git", "init", "-q", root], check=True)


class TypeScriptRepo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = self.tmp.name
        git_init(root)
        write(root, "package.json", '{"scripts": {"test": "vitest"}, "devDependencies": {"fast-check": "1", "@sentry/node": "1"}}')
        write(root, "tsconfig.json", '{"compilerOptions": {"strict": true, "noUncheckedIndexedAccess": true}}')
        write(root, "eslint.config.mjs", "export default [...tseslint.configs.strictTypeChecked, {rules: {'no-restricted-imports': 'error'}}]")
        write(root, "eslint/no-raw-sql.mjs", "export default { create(context) { return {}; } };")
        write(root, ".github/workflows/ci.yml", "jobs:\n  ci:\n    steps:\n      - run: pnpm lint\n      - run: pnpm test\n        continue-on-error: true\n")
        write(root, "pnpm-lock.yaml", "opentelemetry: 1\n")
        write(root, "src/a.ts", "// eslint-disable-next-line\nexport const a = 1 as any;\n")
        write(root, "src/a.test.ts", "test('a', () => {});\n")
        write(root, "test/db/users.e2e-spec.ts", "test('db', () => {});\n")
        write(root, "fixtures/data.json", '{"deal": "otel"}')
        write(root, "CLAUDE.md", "rules\n")
        self.result = ts.scan(root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_finds_strict_types_and_type_aware_lint(self):
        self.assertTrue(found(self.result, "1 codebase shape", "TS strict"))
        self.assertTrue(found(self.result, "2 static analysis", "ESLint type-aware"))
        self.assertTrue(found(self.result, "2 static analysis", "import/architecture boundaries"))
        self.assertTrue(found(self.result, "2 static analysis", "custom lint rules"))

    def test_libraries_count_from_manifests_not_lockfiles_or_fixtures(self):
        self.assertTrue(found(self.result, "3 testing", "property-based"))
        self.assertTrue(found(self.result, "5 runtime", "error tracking"))
        self.assertFalse(found(self.result, "5 runtime", "tracing/metrics"))
        self.assertFalse(found(self.result, "4 formal methods", "design by contract"))

    def test_counts_tests_by_kind_and_suppressions(self):
        counts = self.result["counts"]
        self.assertEqual(counts["test_files"], 2)
        self.assertEqual(counts["test_kinds_by_path"].get("integration/db"), 1)
        self.assertEqual(self.result["suppressions"]["total"], 2)

    def test_reads_ci_steps_and_soft_gates(self):
        self.assertTrue(self.result["ci"]["steps_seen"]["lint"])
        self.assertFalse(self.result["ci"]["steps_seen"]["mutation"])
        self.assertEqual(self.result["ci"]["soft_gates"], 1)

    def test_lists_agent_rule_files(self):
        self.assertEqual([a["file"] for a in self.result["agent_rules"]], ["CLAUDE.md"])


class OtherStacks(unittest.TestCase):
    def test_python_and_go_signals(self):
        with tempfile.TemporaryDirectory() as root:
            write(root, "pyproject.toml", "[tool.mypy]\nstrict = true\n[tool.ruff]\n[project]\ndependencies = ['hypothesis', 'structlog']\n")
            write(root, "pkg/test_core.py", "from hypothesis import given\n")
            write(root, "svc/go.mod", "module x\n")
            write(root, "svc/core_test.go", "package x\n")
            write(root, "svc/.golangci.yml", "linters: {}\n")
            result = ts.scan(root)
            self.assertIn("python", result["stacks"])
            self.assertTrue(found(result, "1 codebase shape", "mypy/pyright strict"))
            self.assertTrue(found(result, "2 static analysis", "Ruff/flake8/pylint"))
            self.assertTrue(found(result, "2 static analysis", "golangci-lint"))
            self.assertTrue(found(result, "3 testing", "property-based"))
            self.assertEqual(result["counts"]["test_files"], 2)


class WorkspaceMode(unittest.TestCase):
    def test_scans_each_child_repository(self):
        with tempfile.TemporaryDirectory() as root:
            for name in ("api", "web"):
                git_init(os.path.join(root, name))
                write(root, f"{name}/package.json", "{}")
            out = os.path.join(root, "report.md")
            self.assertEqual(ts.main([root, "--out", out]), 0)
            text = Path(out).read_text(encoding="utf-8")
            self.assertEqual(text.count("# Trust scan:"), 2)

    def test_usage_error_for_missing_folder(self):
        self.assertEqual(ts.main(["/no/such/folder"]), 2)


if __name__ == "__main__":
    unittest.main()

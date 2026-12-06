"""Tests for the fast-feedback-loop audit script.

Run from the skill folder: python3 -m unittest discover -s tests
"""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.dont_write_bytecode = True
import loop_audit as la  # noqa: E402


def write(root, rel, text=""):
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def ids(result):
    return [f["id"] for f in result["findings"]]


def node_test_repo(root, n=12):
    write(root, "package.json", json.dumps({"scripts": {"test": "node --test tests/*.test.js"}}))
    for i in range(n):
        write(root, f"tests/m{i}.test.js", f"const m = require('../src/m{i}');\n")


class Detection(unittest.TestCase):
    def test_cra_watch_trap_and_missing_rules(self):
        with tempfile.TemporaryDirectory() as root:
            write(root, "package.json", json.dumps({"scripts": {"test": "react-scripts test"},
                                                    "dependencies": {"react-scripts": "5"}}))
            write(root, "src/a.test.js", "test('x', () => {});")
            write(root, "src/setupTests.js", "")
            r = la.audit_project(root)
            self.assertEqual(r["runners"], ["jest-cra"])
            self.assertIn("L1", ids(r))
            self.assertIn("L2", ids(r))
            self.assertIn("L4", ids(r))
            self.assertIn("CI=true npm test -- --findRelatedTests", r["suggested_rule_lines"])
            l6 = next(f for f in r["findings"] if f["id"] == "L6")
            self.assertIn("src/setupTests.js", l6["evidence"])

    def test_single_run_cra_script_is_not_a_trap(self):
        with tempfile.TemporaryDirectory() as root:
            write(root, "package.json", json.dumps({"scripts": {"test": "react-scripts test --watchAll=false"}}))
            write(root, "src/a.test.js")
            self.assertNotIn("L2", ids(la.audit_project(root)))

    def test_rule_file_naming_the_flag_downgrades_the_trap(self):
        with tempfile.TemporaryDirectory() as root:
            write(root, "package.json", json.dumps({"scripts": {"test": "react-scripts test"}}))
            write(root, "src/a.test.js")
            write(root, "CLAUDE.md", "Run `CI=true npm test`; bare npm test watches.\n")
            l2 = next(f for f in la.audit_project(root)["findings"] if f["id"] == "L2")
            self.assertEqual(l2["level"], "LOW")

    def test_scoped_lint_script_clears_cache_finding(self):
        with tempfile.TemporaryDirectory() as root:
            write(root, "package.json", json.dumps({"scripts": {"test": "jest", "lint": "eslint ."},
                                                    "devDependencies": {"eslint": "9", "jest": "29"}}))
            write(root, "a.test.js")
            self.assertIn("L7", ids(la.audit_project(root)))
            write(root, "package.json", json.dumps({"scripts": {"test": "jest", "lint": "eslint .",
                                                                "lint:changed": "node lint-changed.js"},
                                                    "devDependencies": {"eslint": "9", "jest": "29"}}))
            self.assertNotIn("L7", ids(la.audit_project(root)))

    def test_node_test_without_helper_needs_selection(self):
        with tempfile.TemporaryDirectory() as root:
            node_test_repo(root)
            r = la.audit_project(root)
            self.assertEqual(r["selection"], {"node-test": "none"})
            l3 = next(f for f in r["findings"] if f["id"] == "L3")
            self.assertEqual(l3["level"], "MED")

    def test_small_suite_does_not_ask_for_a_helper(self):
        with tempfile.TemporaryDirectory() as root:
            node_test_repo(root, n=3)
            self.assertNotIn("L3", ids(la.audit_project(root)))

    def test_repo_helper_satisfies_selection(self):
        with tempfile.TemporaryDirectory() as root:
            node_test_repo(root)
            write(root, "scripts/test-affected", "#!/bin/sh\n# runs tests\n")
            r = la.audit_project(root)
            self.assertNotIn("L3", ids(r))
            self.assertEqual(r["helpers"], ["scripts/test-affected"])

    def test_scanner_tests_are_reported(self):
        with tempfile.TemporaryDirectory() as root:
            node_test_repo(root, n=2)
            write(root, "tests/routes.test.js", "const src = fs.readFileSync('routes.js');")
            l5 = next(f for f in la.audit_project(root)["findings"] if f["id"] == "L5")
            self.assertEqual(l5["evidence"], ["tests/routes.test.js"])

    def test_flutter_app_ignores_its_ios_shell(self):
        with tempfile.TemporaryDirectory() as root:
            write(root, "pubspec.yaml", "name: app\ndependencies:\n  flutter:\n    sdk: flutter\n")
            write(root, "ios/Runner.xcodeproj/project.pbxproj")
            write(root, "test/a_test.dart")
            r = la.audit_project(root)
            self.assertEqual(r["runners"], ["flutter"])
            self.assertIn("flutter test <test files", r["suggested_rule_lines"])

    def test_go_and_python(self):
        with tempfile.TemporaryDirectory() as root:
            write(root, "go.mod", "module x\n")
            write(root, "pkg/a_test.go")
            self.assertEqual(la.audit_project(root)["selection"], {"go": "package"})
        with tempfile.TemporaryDirectory() as root:
            write(root, "pyproject.toml", "[tool.pytest.ini_options]\n")
            write(root, "tests/test_a.py")
            r = la.audit_project(root)
            self.assertEqual(r["runners"], ["pytest"])
            self.assertEqual(r["test_files"], 1)

    def test_no_manifest_is_not_flagged_for_missing_tests(self):
        with tempfile.TemporaryDirectory() as root:
            write(root, "Jenkinsfile", "pipeline {}")
            r = la.audit_project(root)
            self.assertEqual([(f["id"], f["level"]) for f in r["findings"]], [("L10", "INFO")])


class RuleGuidance(unittest.TestCase):
    def test_rule_file_with_both_lines_clears_l1(self):
        with tempfile.TemporaryDirectory() as root:
            node_test_repo(root)
            write(root, "AGENTS.md", "While working, run only the tests your change can reach.\n"
                                     "Run the full suite once, before the PR.\n")
            self.assertNotIn("L1", ids(la.audit_project(root)))

    def test_files_affected_heading_is_not_test_guidance(self):
        with tempfile.TemporaryDirectory() as root:
            node_test_repo(root)
            write(root, "CLAUDE.md", "A plan covers **Files affected** and **Risks**.\n")
            l1 = next(f for f in la.audit_project(root)["findings"] if f["id"] == "L1")
            self.assertIn("run only affected tests while working", l1["message"])

    def test_guidance_only_in_workspace_is_called_out(self):
        with tempfile.TemporaryDirectory() as ws:
            write(ws, "CLAUDE.md", "Run test-affected after each edit; the full suite once before the PR.\n")
            write(ws, "scripts/helpers/test-affected", "# test selection\n")
            os.makedirs(Path(ws) / "api" / ".git")
            node_test_repo(Path(ws) / "api")
            workspace, roots = la.roots_for(ws)
            self.assertEqual(workspace, os.path.abspath(ws))
            r = la.audit_project(roots[0], workspace)
            l1 = next(f for f in r["findings"] if f["id"] == "L1")
            self.assertIn("does not load them", l1["message"])
            l3 = next(f for f in r["findings"] if f["id"] == "L3")
            self.assertEqual(l3["level"], "LOW")


class Cli(unittest.TestCase):
    def test_json_and_markdown(self):
        with tempfile.TemporaryDirectory() as root:
            node_test_repo(root)
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(la.main([root, "--json"]), 0)
            data = json.loads(buf.getvalue())
            self.assertEqual(len(data["projects"]), 1)
            buf = io.StringIO()
            with redirect_stdout(buf):
                la.main([root])
            self.assertIn("Suggested rule lines", buf.getvalue())

    def test_missing_folder_is_a_usage_error(self):
        self.assertEqual(la.main(["/no/such/folder"]), 2)


if __name__ == "__main__":
    unittest.main()

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "scripts" / "upkeep.py"


def git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True).stdout.strip()


CLOCK = [1_700_000_000]


def commit(repo, path, text, message):
    p = Path(repo) / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    git(repo, "add", path)
    CLOCK[0] += 60
    stamp = f"@{CLOCK[0]} +0000"
    env = {**os.environ, "GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp}
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com",
                    "commit", "-q", "-m", message], check=True, env=env)
    return git(repo, "rev-parse", "HEAD")


def run(*args):
    r = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)
    if r.returncode not in (0, 1):
        raise AssertionError(r.stderr)
    return r


class Fixture:
    """A workspace with a product repo, an agent-test checkout and an agent-dev checkout, side by side."""

    def __init__(self, root):
        self.root = Path(root)
        self.ws = self.root / "ws"
        self.at = self.root / "agent-test"
        self.ad = self.root / "agent-dev"
        for repo in (self.ws, self.at, self.ad):
            repo.mkdir()
            git(repo, "init", "-q", "-b", "main")
        commit(self.ws, "README.md", "ws\n", "init")
        commit(self.at, "README.md", "at\n", "init")
        commit(self.ad, "README.md", "ad\n", "init")
        (self.ws / ".claude" / "skills" / "local-run").mkdir(parents=True)
        (self.ws / ".claude" / "skills" / "local-run" / "SKILL.md").write_text("---\nname: local-run\n---\n")
        (self.ws / "docs" / "issues-info-docs").mkdir(parents=True)
        self.manifest = {
            "version": 1,
            "project": "demo",
            "rules": [],
            "suite": {"skills": {"run": ".claude/skills/local-run"}, "feature_map": {"dir": "docs/feature-map"}},
            "tools": [
                {"id": "seed", "kind": "seed", "repo": ".", "path": "seed", "run_from": ".",
                 "gap_report": [{"what": "says ok", "command": "echo ok", "needs": "none"},
                                {"what": "needs an api", "command": "echo api", "needs": "api"}]},
                {"id": "agent-test", "kind": "runner", "repo": "../agent-test",
                 "path": "../agent-test/integrations/demo", "run_from": "../agent-test",
                 "attached_skills": ["../agent-test/skills/test-session", ".claude/skills/local-run"]},
            ],
            "upkeep": {"issues": "docs/issues-info-docs", "agent_test": "demo",
                       "agent_dev": {"repo": "../agent-dev", "project": "demo"}},
        }
        self.write_manifest()

    def write_manifest(self):
        (self.ws / ".claude" / "cli-tools.json").write_text(json.dumps(self.manifest), encoding="utf-8")


class DeltaTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.f = Fixture(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_delta_lists_only_files_changed_since_the_recorded_pass(self):
        run("record", str(self.f.ws))
        commit(self.f.ws, "src/routes/new.ts", "x\n", "add a route")
        out = json.loads(run("delta", str(self.f.ws)).stdout)
        ws = next(r for r in out["repos"] if r["name"] == ".")
        self.assertEqual(ws["files"], ["src/routes/new.ts"])
        self.assertEqual(len(ws["commits"]), 1)
        at = next(r for r in out["repos"] if r["name"] == "../agent-test")
        self.assertEqual(at["files"], [])

    def test_with_no_recorded_pass_a_repo_younger_than_the_window_lists_every_file(self):
        commit(self.f.ws, "src/a.ts", "x\n", "a")
        out = json.loads(run("delta", str(self.f.ws), "--days", "3000").stdout)
        ws = next(r for r in out["repos"] if r["name"] == ".")
        self.assertIn("src/a.ts", ws["files"])
        self.assertIn("README.md", ws["files"])

    def test_the_last_pass_is_kept_under_the_workspaces_tmp_folder(self):
        run("record", str(self.f.ws))
        self.assertTrue((self.f.ws / "tmp" / "skills" / "project-upkeep" / "state.json").exists())


class GapsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.f = Fixture(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def gaps(self, *extra):
        return json.loads(run("gaps", str(self.f.ws), *extra).stdout)

    def keys(self, out):
        return {g["key"] for g in out["findings"]}

    def test_missing_agent_test_and_agent_dev_profiles_are_findings(self):
        out = self.gaps()
        self.assertIn("agent-test-profile-missing:demo", self.keys(out))
        self.assertIn("agent-dev-profile-missing:demo", self.keys(out))
        row = next(g for g in out["findings"] if g["key"] == "agent-dev-profile-missing:demo")
        self.assertEqual((row["prefix"], row["repo"]), ("TL", "agent-dev"))

    def test_gap_commands_run_only_when_their_needs_are_allowed(self):
        out = self.gaps()
        self.assertEqual([r["output"] for r in out["reports"] if r["what"] == "says ok"], ["ok"])
        self.assertIn("needs an api", [u["what"] for u in out["unmeasured"]])

    def test_a_path_named_twice_in_a_skill_is_one_finding(self):
        (self.f.ws / ".claude" / "skills" / "local-run" / "SKILL.md").write_text(
            "---\nname: local-run\n---\nSee `gone/where.md` and again `gone/where.md`.\n")
        keys = [g["key"] for g in self.gaps()["findings"]]
        self.assertEqual(keys.count("skill-ref:run:gone/where.md"), 1)

    def test_runner_without_the_run_skill_is_a_finding(self):
        self.assertNotIn("runner-missing-run-skill", self.keys(self.gaps()))
        self.f.manifest["tools"][1]["attached_skills"] = ["../agent-test/skills/test-session"]
        self.f.write_manifest()
        self.assertIn("runner-missing-run-skill", self.keys(self.gaps()))

    def test_agent_dev_profile_naming_a_missing_skill_or_checkout(self):
        (self.f.ad / "projects").mkdir()
        (self.f.ad / "projects" / "demo.json").write_text(json.dumps({
            "workspace": {"path": "../ws", "skills": ["local-run", "no-such-skill"]},
            "repositories": {"app": {"checkout": "../ws"}, "gone": {"checkout": "../ws/gone"}},
        }))
        keys = self.keys(self.gaps())
        self.assertNotIn("agent-dev-profile-missing:demo", keys)
        self.assertIn("agent-dev-skill-missing:no-such-skill", keys)
        self.assertNotIn("agent-dev-skill-missing:local-run", keys)
        self.assertIn("agent-dev-checkout-missing:gone", keys)

    def test_agent_test_profile_older_than_a_seed_change_is_a_finding(self):
        commit(self.f.at, "skills/test-session/projects/demo.md", "# Demo\n\nSeed: `seed/profiles.ts`\n", "profile")
        commit(self.f.ws, "seed/profiles.ts", "x\n", "seed")
        keys = self.keys(self.gaps())
        self.assertNotIn("agent-test-profile-missing:demo", keys)
        self.assertIn("agent-test-profile-behind:demo", keys)


BACKLOG = """---
status: open
updated: 2026-12-01
---
# Tooling issues backlog

| ID | Sev | Area | Repo | Finding | Fix wanted | Status | Checked | Source |
|---|---|---|---|---|---|---|---|---|
| TL-001 | Medium | agent-test | agent-test | old | write it | Open | x | project-upkeep `agent-test-profile-missing:demo` |
"""


class StageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.f = Fixture(self.tmp.name)
        (self.f.ws / "docs" / "issues-info-docs" / "tooling-issues-backlog.md").write_text(BACKLOG)
        self.out = Path(self.tmp.name) / "stage"
        found = {"findings": [
            {"key": "agent-test-profile-missing:demo", "prefix": "TL", "sev": "Medium", "area": "agent-test",
             "repo": "agent-test", "finding": "old", "fix": "f", "evidence": "e"},
            {"key": "agent-dev-profile-missing:demo", "prefix": "TL", "sev": "High", "area": "agent-dev",
             "repo": "agent-dev", "finding": "no file | here", "fix": "write it", "evidence": "e"},
            {"key": "route-bug:x", "prefix": "FN", "sev": "High", "area": "audits", "repo": ".",
             "finding": "bug", "fix": "fix", "evidence": "e"},
        ]}
        self.findings = Path(self.tmp.name) / "findings.json"
        self.findings.write_text(json.dumps(found))

    def tearDown(self):
        self.tmp.cleanup()

    def test_stage_writes_new_rows_in_the_backlogs_column_order_and_skips_logged_ones(self):
        result = json.loads(run("stage", str(self.f.ws), str(self.findings), str(self.out)).stdout)
        rows = [line for line in (self.out / "TL.md").read_text().splitlines() if line.startswith("| ?")]
        self.assertEqual(len(rows), 1)
        cells = [c.strip() for c in rows[0].strip("|").split("|")]
        self.assertEqual(cells[1:4], ["High", "agent-dev", "agent-dev"])
        self.assertIn("no file \\| here", rows[0])
        self.assertIn("project-upkeep `agent-dev-profile-missing:demo`", rows[0])
        self.assertIn("Open", cells)
        self.assertEqual(result["skipped"], ["agent-test-profile-missing:demo"])
        self.assertEqual(result["no_backlog"], ["FN"])

    def test_checked_names_the_workspace_commit_for_a_workspace_row(self):
        found = {"findings": [{"key": "k", "prefix": "TL", "sev": "Low", "area": "a", "repo": "workspace",
                               "finding": "f", "fix": "x", "evidence": "e"}]}
        self.findings.write_text(json.dumps(found))
        run("stage", str(self.f.ws), str(self.findings), str(self.out))
        head = git(self.f.ws, "rev-parse", "--short=9", "HEAD")
        self.assertIn(f"workspace `{head}`", (self.out / "TL.md").read_text())

    def test_issues_option_reads_backlogs_from_another_checkout(self):
        other = Path(self.tmp.name) / "worktree-issues"
        other.mkdir()
        (other / "functional-issues-backlog.md").write_text(
            "# F\n\n| ID | Severity | Area | Finding | Fix | Status |\n|---|---|---|---|---|---|\n")
        result = json.loads(run("stage", str(self.f.ws), str(self.findings), str(self.out),
                                "--issues", str(other)).stdout)
        self.assertEqual(result["staged"], {"FN": 1})
        self.assertEqual(result["no_backlog"], ["TL"])

    def test_without_a_source_column_the_key_rides_in_the_finding_and_is_recognised_next_time(self):
        (self.f.ws / "docs" / "issues-info-docs" / "functional-issues-backlog.md").write_text(
            "# Functional issues backlog\n\n| ID | Severity | Area | Finding | Fix | Status |\n|---|---|---|---|---|---|\n")
        run("stage", str(self.f.ws), str(self.findings), str(self.out))
        row = (self.out / "FN.md").read_text().strip()
        self.assertIn("project-upkeep `route-bug:x`", row.split("|")[4])
        backlog = self.f.ws / "docs" / "issues-info-docs" / "functional-issues-backlog.md"
        backlog.write_text(backlog.read_text() + row.replace("| ?", "| FN-001", 1) + "\n")
        result = json.loads(run("stage", str(self.f.ws), str(self.findings), str(self.out / "again")).stdout)
        self.assertIn("route-bug:x", result["skipped"])


if __name__ == "__main__":
    unittest.main()

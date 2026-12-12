import datetime
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "instr_audit.py"


def run(home, *args):
    env = dict(os.environ, HOME=str(home))
    out = subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True, env=env, check=True)
    return json.loads(out.stdout)


class FixtureBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name).resolve()
        self.home = base / "home"
        self.root = base / "ws"
        (self.home / ".claude/skills").mkdir(parents=True)
        (self.home / ".claude/CLAUDE.md").write_text("global rule\n")
        repo = self.root / "api"
        (repo / ".git").mkdir(parents=True)
        (repo / "src").mkdir()
        (repo / "src/app.js").write_text("")
        (self.root / "repo-rules/api").mkdir(parents=True)
        shared = "Never write to the production database from a local session without asking first.\n"
        (self.root / "repo-rules/api/rules.md").write_text(shared + "Read `src/app.js` and `src/gone.js`.\n")
        (repo / "CLAUDE.local.md").symlink_to("../repo-rules/api/rules.md")
        (self.root / "CLAUDE.md").write_text("# Root\n" + shared + "Run `/ghost-skill` after a change.\n" + "line\n" * 210)
        (self.root / "opencode.json").write_text(json.dumps({"instructions": ["CLAUDE.local.md"]}))
        skill = self.root / ".claude/skills/local-run"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("---\nname: local-run\ndescription: Starts the app.\n---\nSee `references/missing.md`.\n")
        for name in ("a", "b"):
            d = self.root / name / ".claude"
            d.mkdir(parents=True)
            (self.root / name / ".git").mkdir()
            (d / "settings.json").write_text(json.dumps({"permissions": {"allow": [name]}}))

    def tearDown(self):
        self.tmp.cleanup()


class Fixture(FixtureBase):
    def test_inventory_finds_chains_and_problems(self):
        d = run(self.home, "inventory", str(self.root))
        kinds = {(f["kind"], str(f["detail"])) for f in d["findings"]}
        details = " ".join(k[1] for k in kinds)
        self.assertIn("src/gone.js", details)
        self.assertNotIn("src/app.js", details)
        self.assertIn("references/missing.md", details)
        self.assertIn("/ghost-skill", details)
        self.assertIn("OpenCode instruction file CLAUDE.local.md", details)
        self.assertTrue(any(k == "over-guide" for k, _ in kinds))
        self.assertTrue(any(k == "no-trigger" for k, _ in kinds))
        self.assertTrue(any(k == "copy-drift" for k, _ in kinds))
        api = next(c for c in d["load_chains"] if c["start"] == "api")
        self.assertEqual(api["claude"]["files"], ["~/.claude/CLAUDE.md", "CLAUDE.md", "api/CLAUDE.local.md"])
        self.assertEqual(api["codex"]["files"], [])
        self.assertTrue(any(k == "codex-blind" for k, _ in kinds))
        self.assertTrue(any(len(paths) == 2 for _, paths in d["duplicate_lines"]))
        self.assertEqual(d["project_skills"][0]["mentioned_in"], [])

    def test_history_reads_claude_and_codex(self):
        now = datetime.datetime.now(datetime.timezone.utc)
        ts = lambda days=0, mins=0: (now - datetime.timedelta(days=days, minutes=-mins)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        enc = "".join(c if c.isalnum() else "-" for c in str(self.root))
        pdir = self.home / ".claude/projects" / enc
        pdir.mkdir(parents=True)
        wt = self.root / "tmp/worktrees/login/api/src/app.js"
        lines = [
            {"type": "user", "uuid": "u0", "timestamp": ts(90), "cwd": str(self.root), "message": {"content": "No, months ago"}},
            {"type": "user", "uuid": "u1", "timestamp": ts(1), "cwd": str(self.root), "message": {"content": "fix the login page"}},
            {"type": "assistant", "uuid": "a1", "timestamp": ts(1, 1), "message": {"content": [
                {"type": "text", "text": "Done, I edited it."},
                {"type": "tool_use", "id": "t1", "name": "Grep", "input": {}},
                {"type": "tool_use", "id": "t2", "name": "Skill", "input": {"skill": "local-run"}},
                {"type": "tool_use", "id": "t3", "name": "Edit", "input": {"file_path": str(wt)}},
                {"type": "tool_use", "id": "t4", "name": "Bash", "input": {"command": "N24=$(ls -d x) && export PATH=y; pnpm test:affected"}}]}},
            {"type": "user", "uuid": "u2", "timestamp": ts(1, 2), "message": {"content": [
                {"type": "tool_result", "tool_use_id": "t1", "is_error": True, "content": "No such tool available: Grep"},
                {"type": "tool_result", "tool_use_id": "t4", "is_error": True,
                 "content": "Permission for this action was denied by the Claude Code auto mode classifier. Reason: [Destructive]"}]}},
            {"type": "user", "uuid": "u3", "timestamp": ts(1, 3), "message": {"content": "No, I told you to use the local-run skill first"}},
            {"type": "user", "uuid": "u3", "timestamp": ts(1, 3), "message": {"content": "No, I told you to use the local-run skill first"}},
            {"type": "user", "uuid": "u4", "timestamp": ts(1, 4), "message": {"content": "Commit it. Don't push."}},
            {"type": "assistant", "uuid": "a2", "timestamp": ts(1, 4), "message": {"content": [
                {"type": "tool_use", "id": "t5", "name": "mcp__ccd_turn__wrap_up", "input": {}}]}},
            {"type": "user", "uuid": "u6", "timestamp": ts(1, 4), "message": {"content": "no its fine"}},
            {"type": "user", "uuid": "u5", "timestamp": ts(1, 5), "isMeta": True, "message": {"content": "<system-reminder>x</system-reminder>"}},
        ]
        (pdir / "s1.jsonl").write_text("\n".join(json.dumps(l) for l in lines) + "\n")
        sub = pdir / "s1" / "subagents"
        sub.mkdir(parents=True)
        (sub / "agent-a.jsonl").write_text(json.dumps({"type": "assistant", "uuid": "x1", "timestamp": ts(1, 6), "isSidechain": True,
            "message": {"content": [{"type": "tool_use", "id": "z", "name": "Bash", "input": {"command": "pnpm ex check"}}]}}) + "\n")
        cdir = self.home / ".codex/sessions/2026/12/01"
        cdir.mkdir(parents=True)
        clines = [
            {"type": "session_meta", "payload": {"cwd": str(self.root / "api")}},
            {"type": "response_item", "timestamp": ts(2), "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "don't touch prod"}]}},
            {"type": "response_item", "timestamp": ts(2, 1), "payload": {"type": "function_call", "name": "shell", "call_id": "c1",
                                                                       "arguments": json.dumps({"command": ["bash", "-lc", "git status"]})}},
        ]
        (cdir / "r.jsonl").write_text("\n".join(json.dumps(l) for l in clines) + "\n")
        old = self.home / ".claude/projects" / "".join(c if c.isalnum() else "-" for c in str(self.root.parent / "old-name"))
        old.mkdir()
        (old / "s0.jsonl").write_text(json.dumps({"type": "user", "uuid": "o1", "timestamp": ts(3), "message": {"content": "stop using cat for reading files please"}}) + "\n")

        d = run(self.home, "history", str(self.root), "--per-session", "--marker", "pnpm ex", "--marker", "test:affected")
        self.assertEqual(d["sessions"], {"claude": 1, "codex": 1})
        self.assertEqual(d["sessions_by_start"], {".": 1, "api": 1})
        self.assertEqual(d["sessions_with_subagents"], 1)
        self.assertEqual(d["user_prompts"], 5)
        said = [c["said"] for c in d["corrections"]]
        self.assertEqual(said, ["No, I told you to use the local-run skill first", "don't touch prod"])
        self.assertEqual(d["corrections_total"], 2)
        self.assertFalse(d["corrections_truncated"])
        self.assertEqual(d["corrections"][0]["agent_before"], "Done, I edited it.")
        self.assertTrue(d["corrections"][0]["last_action"].startswith("Bash"))
        self.assertEqual(d["edits_by_area"], {"tmp/worktrees/*/api": 1})
        self.assertEqual([e["tool"] for e in d["tool_errors"]], ["Grep"])
        self.assertEqual(d["policy_blocks"][0]["reason"], "Destructive")
        self.assertEqual(d["markers_total"], {"pnpm ex": {"calls": 1, "sessions": 1}, "test:affected": {"calls": 1, "sessions": 1}})
        self.assertEqual(d["edits_by_folder"], {"tmp/worktrees/*/api/src": 1})
        self.assertEqual(d["skills_used"]["local-run"]["installed"], True)
        self.assertEqual(d["bash_heads"], {"pnpm test:affected": 1, "pnpm ex": 1, "git status": 1})
        row = next(r for r in d["per_session"] if r["host"] == "claude")
        self.assertEqual(row["markers"], {"test:affected": 1, "pnpm ex": 1})
        self.assertEqual(row["subagents"], 1)

        both = run(self.home, "history", str(self.root), "--also", str(self.root.parent / "old-name"))
        self.assertEqual(both["sessions"], {"claude": 2, "codex": 1})
        self.assertIn("stop using cat for reading files please", [c["said"] for c in both["corrections"]])

class ShellHeads(unittest.TestCase):
    def test_counts_every_command_in_a_chain(self):
        sys.path.insert(0, str(SCRIPT.parent))
        import instr_audit
        heads = instr_audit.shell_heads('N24=$(ls -d ~/.nvm/versions/node/v24*/bin) && export PATH="$N24:$PATH"; cd x && sed -n 1,5p a; sleep 5 | cat > out')
        self.assertEqual(heads, ["sed -n", "sleep"])


class Snapshot(FixtureBase):
    def test_readme_gaps_and_snapshot_compare(self):
        (self.root / "api/README.md").write_text("Run `npm run dev`.\n")
        (self.root / "api/package.json").write_text(json.dumps({"scripts": {"dev": "x", "check:source": "y"}}))
        snap = Path(self.tmp.name) / "snap"
        env = dict(os.environ, HOME=str(self.home))
        subprocess.run([sys.executable, "-I", str(SCRIPT), "inventory", str(self.root), "--snapshot", str(snap), "--out", str(snap.parent / "i.json")],
                       check=True, env=env, capture_output=True)
        with open(self.root / "repo-rules/api/rules.md", "a") as f:
            f.write("## New section\nA new rule.\n")
        d = run(self.home, "inventory", str(self.root), "--compare", str(snap))
        readme = next(r for r in d["readmes"] if r["path"] == "api/README.md")
        self.assertEqual(readme["unmentioned"], {"package.json scripts": ["check:source"]})
        self.assertEqual(d["changed_since_snapshot"]["api/CLAUDE.local.md"]["added"], 2)
        self.assertEqual(d["changed_since_snapshot"]["api/CLAUDE.local.md"]["headings_touched"], ["## New section"])


if __name__ == "__main__":
    unittest.main()

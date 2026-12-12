"""Fixture tests for doc_tidy.py: each signal on a tree that has it and one that does not, and each apply step.

Run: python3 -m unittest test_doc_tidy   (from this folder)
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import doc_tidy  # noqa: E402

TODAY = "2026-11-28"
OLD = "2026-09-01T12:00:00"
RECENT = "2026-11-25T12:00:00"
BODY = "\nWords about this plan that make a body long enough.\n"


def git(root: Path, *args: str, date: str | None = None) -> None:
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = date
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, env=env)


class Project:
    """A throwaway project: a workspace git repo, one product repo, a memory folder and a config."""

    def __init__(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.root = base / "ws"
        self.memory = base / "memory"
        self.repo = self.root / "app-repo"
        for d in (self.root, self.memory, self.repo):
            d.mkdir(parents=True)
        git(self.root, "init", "-q")
        git(self.repo, "init", "-q")
        (self.root / ".git" / "info").mkdir(parents=True, exist_ok=True)
        (self.root / ".git" / "info" / "exclude").write_text("app-repo/\n")
        (self.root / ".gitignore").write_text("tmp/\n")  # scratch, as in a real project
        self.config = {
            "areas": [
                {"path": "docs/implementation-plans", "kind": "plan"},
                {"path": "docs/issues-info-docs", "kind": "audit"},
                {"path": "docs/readme-docs", "kind": "explainer"},
            ],
            "stray_root": "docs",
            "repos": [{"path": "app-repo", "base": "dev", "stray_root": "docs", "areas": [
                {"path": "docs/implementation-plans", "kind": "plan"},
                {"path": "docs/readme-docs", "kind": "explainer"}]}],
            "index_files": ["docs/readme-docs/README.md"],
            "link_roots": ["docs", "CLAUDE.md", str(self.memory)],
            "repo_link_roots": ["docs", "README.md"],
            "memory_index": str(self.memory / "MEMORY.md"),
            "hold_section": "Live holds",
            "holds": [],
            "name_prefix": "proj-",
            "out_dir": "tmp/doc-tidy",
            "enforce_status": False,
        }
        self.write_config()

    def write_config(self) -> None:
        self.write("docs/doc-tidy/config.json", json.dumps(self.config, indent=2))

    def write(self, rel: str, text: str) -> Path:
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8")
        return p

    def commit(self, date: str, repo: Path | None = None) -> None:
        where = repo or self.root
        git(where, "add", "-A")
        git(where, "commit", "-q", "-m", "c", "--allow-empty", date=date)

    def scan(self, *scope: str) -> dict:
        os.environ["DOC_TIDY_TODAY"] = TODAY
        cfg = doc_tidy.load_config(self.root)
        return doc_tidy.scan(cfg, list(scope))

    def doc(self, report: dict, rel: str) -> dict:
        [d] = [d for d in report["docs"] if d["path"] == rel]
        return d

    def signals(self, report: dict, rel: str) -> set[str]:
        return {s["type"] for s in self.doc(report, rel)["signals"]}


class StatusTests(unittest.TestCase):
    def setUp(self):
        self.p = Project()
        self.addCleanup(self.p.tmp.cleanup)

    def test_status_line_styles_and_a_legacy_suggestion(self):
        self.p.write("docs/implementation-plans/a-plan.md", "# A\n\nStatus: merged-dev, 27 Oct 2026, backend #103\n")
        self.p.write("docs/implementation-plans/b-plan.md", "# B\n\n**Status:** approved 23 Oct 2026\n")
        self.p.write("docs/implementation-plans/c-plan.md", "# C\n\nStatus: not pursued (30 Sep 2026)\n")
        self.p.write("docs/implementation-plans/d-plan.md", "# D\n\nNo status here.\n")
        self.p.commit(RECENT)
        r = self.p.scan()
        a = self.p.doc(r, "docs/implementation-plans/a-plan.md")
        self.assertEqual((a["status_word"], a["status_valid"]), ("merged-dev", True))
        self.assertIn("103", " ".join(a["refs"]))
        b = self.p.doc(r, "docs/implementation-plans/b-plan.md")
        self.assertEqual((b["status_word"], b["status_valid"]), ("approved", True))
        c = self.p.doc(r, "docs/implementation-plans/c-plan.md")
        self.assertFalse(c["status_valid"])
        self.assertEqual(c["suggested_status"], "dropped")
        self.assertIn("invalid-status", self.p.signals(r, "docs/implementation-plans/c-plan.md"))
        self.assertIn("missing-status", self.p.signals(r, "docs/implementation-plans/d-plan.md"))

    def test_explainers_need_no_status(self):
        self.p.write("docs/readme-docs/README.md", "# Index\n\n- x.md\n")
        self.p.write("docs/readme-docs/x.md", "# X\n\nAn explainer with enough words to not be empty.\n")
        self.p.commit(RECENT)
        self.assertNotIn("missing-status", self.p.signals(self.p.scan(), "docs/readme-docs/x.md"))

    def test_archive_candidate_needs_a_finished_status_and_fourteen_quiet_days(self):
        self.p.write("docs/implementation-plans/old-done-plan.md", "# P\n\nStatus: done, 12 Oct 2026\n")
        self.p.write("docs/implementation-plans/old-merged-plan.md", "# P\n\nStatus: merged-dev, 12 Oct 2026\n")
        self.p.write("docs/implementation-plans/old-staging-plan.md", "# P\n\nStatus: on-stag, 12 Oct 2026\n")
        self.p.write("docs/implementation-plans/old-built-plan.md", "# P\n\nStatus: built, 12 Oct 2026\n")
        self.p.write("docs/implementation-plans/old-parked-plan.md", "# P\n\nStatus: parked, 1 Oct 2026\n")
        self.p.write("docs/implementation-plans/old-draft-plan.md", "# P\n\nStatus: draft, 1 Sep 2026\n")
        self.p.commit(OLD)
        self.p.write("docs/implementation-plans/new-done-plan.md", "# P\n\nStatus: done, 25 Nov 2026\n")
        self.p.commit(RECENT)
        r = self.p.scan()
        for finished in ("old-done-plan", "old-merged-plan", "old-staging-plan"):
            self.assertIn("archive-candidate", self.p.signals(r, f"docs/implementation-plans/{finished}.md"))
        self.assertNotIn("archive-candidate", self.p.signals(r, "docs/implementation-plans/new-done-plan.md"))
        self.assertNotIn("archive-candidate", self.p.signals(r, "docs/implementation-plans/old-built-plan.md"))
        self.assertEqual(self.p.signals(r, "docs/implementation-plans/old-parked-plan.md"), set())
        self.assertIn("stale-status", self.p.signals(r, "docs/implementation-plans/old-draft-plan.md"))

    def test_moving_a_plan_to_another_folder_does_not_restart_its_quiet_days(self):
        self.p.write("docs/implementation-plans/moved-plan.md", "# P\n\nStatus: merged-dev, 12 Oct 2026\n")
        self.p.commit(OLD)
        self.p.write("docs/implementation-plans/product/edited-plan.md", "# E\n\nStatus: merged-dev, 12 Oct 2026\n")
        git(self.p.root, "mv", "docs/implementation-plans/moved-plan.md", "docs/implementation-plans/product/moved-plan.md")
        self.p.commit(RECENT)
        r = self.p.scan()
        self.assertIn("archive-candidate", self.p.signals(r, "docs/implementation-plans/product/moved-plan.md"))
        self.assertNotIn("archive-candidate", self.p.signals(r, "docs/implementation-plans/product/edited-plan.md"))
        cfg = doc_tidy.load_config(self.p.root)
        self.assertEqual(doc_tidy.content_date(cfg, "docs/implementation-plans/product/moved-plan.md"), OLD[:10])

    def test_a_project_can_keep_merged_plans_live_until_production(self):
        self.p.config["archive_statuses"] = ["done", "superseded", "dropped"]
        self.p.write_config()
        self.p.write("docs/implementation-plans/old-merged-plan.md", "# P\n\nStatus: merged-dev, 12 Oct 2026\n")
        self.p.write("docs/implementation-plans/old-done-plan.md", "# P\n\nStatus: done, 12 Oct 2026\n")
        self.p.commit(OLD)
        r = self.p.scan()
        self.assertNotIn("archive-candidate", self.p.signals(r, "docs/implementation-plans/old-merged-plan.md"))
        self.assertIn("archive-candidate", self.p.signals(r, "docs/implementation-plans/old-done-plan.md"))

    def test_archive_statuses_refuses_a_word_outside_the_set_or_a_held_status(self):
        for bad in (["merged"], ["parked"], ["done", "open"]):
            self.p.config["archive_statuses"] = bad
            self.p.write_config()
            with self.assertRaises(SystemExit):
                doc_tidy.load_config(self.p.root)

    def test_a_status_only_commit_does_not_reset_the_quiet_days(self):
        f = self.p.write("docs/implementation-plans/old-plan.md",
                         "# P\n\nStatus: approved 1 Sep 2026. Built the same day.\n\nWords about p that make a body long enough.\n")
        self.p.commit(OLD)
        f.write_text(doc_tidy.set_status(f.read_text(), "done, 28 Nov 2026, app #7"))
        self.p.commit(RECENT)
        r = self.p.scan()
        d = self.p.doc(r, "docs/implementation-plans/old-plan.md")
        self.assertEqual(d["last_edit"], OLD[:10])
        self.assertIn("archive-candidate", self.p.signals(r, "docs/implementation-plans/old-plan.md"))

    def test_a_content_commit_after_the_status_still_counts(self):
        f = self.p.write("docs/implementation-plans/old-plan.md",
                         "---\nstatus: done\nupdated: 2026-09-01\n---\n# P\n\nWords about p that make a body long enough.\n")
        self.p.commit(OLD)
        f.write_text(f.read_text() + "\nA review line added later.\n")
        self.p.commit(RECENT)
        r = self.p.scan()
        self.assertEqual(self.p.doc(r, "docs/implementation-plans/old-plan.md")["last_edit"], RECENT[:10])

    def test_a_held_doc_is_never_proposed_for_archive(self):
        self.p.write("docs/implementation-plans/held-plan.md", "# P\n\nStatus: done, 12 Oct 2026\n")
        (self.p.memory / "MEMORY.md").write_text("## Live holds\n- [Held](held-note.md) - keep it\n\n## Other\n- [x](x.md)\n")
        (self.p.memory / "held-note.md").write_text("Do not touch held-plan.md until the client answers.\n")
        self.p.commit(OLD)
        r = self.p.scan()
        d = self.p.doc(r, "docs/implementation-plans/held-plan.md")
        self.assertTrue(d["held"])
        self.assertNotIn("archive-candidate", self.p.signals(r, "docs/implementation-plans/held-plan.md"))

    def test_a_vague_or_reused_plan_name_is_proposed_for_a_rename(self):
        self.p.config["vague_name_words"] = ["sweep", "bugfix"]
        self.p.write_config()
        plans = "docs/implementation-plans"
        self.p.write(f"{plans}/sweep-a.md", "# Upload and file handling bugs (tickets 29028 to 29033)\n\n"
                                            "Status: built, 1 Nov 2026\n" + BODY)
        self.p.write(f"{plans}/upload-2.md", "# Plan: The second upload change\n\nStatus: draft, 1 Nov 2026\n" + BODY)
        self.p.write(f"{plans}/bugfix-parked.md", "# Parked work\n\nStatus: parked, 1 Nov 2026\n" + BODY)
        self.p.write(f"{plans}/review-layout.md", "# R\n\nStatus: draft, 1 Nov 2026\n" + BODY)
        self.p.write(f"{plans}/share-links.md", "# Share links again\n\nStatus: draft, 1 Nov 2026\n" + BODY)
        self.p.write(f"{plans}/archive/share-links.md", "# Share links\n\nStatus: done, 1 Oct 2026\n" + BODY)
        self.p.commit(RECENT)
        r = self.p.scan()
        sweep = self.p.doc(r, f"{plans}/sweep-a.md")
        self.assertIn("vague-name", {s["type"] for s in sweep["signals"]})
        [move] = [row for row in doc_tidy.proposals(sweep) if row[0] == "move"]
        self.assertEqual(move[1], f"{plans}/upload-and-file-handling-bugs-29028-to-29033.md")
        self.assertIn("outside", move[2])
        second = self.p.doc(r, f"{plans}/upload-2.md")
        self.assertIn("vague-name", {s["type"] for s in second["signals"]})
        self.assertEqual([row[1] for row in doc_tidy.proposals(second) if row[0] == "move"],
                         [f"{plans}/second-upload-change.md"])
        self.assertEqual(self.p.signals(r, f"{plans}/bugfix-parked.md"), set())
        self.assertEqual(self.p.signals(r, f"{plans}/review-layout.md"), set())
        self.assertIn("name-reused", self.p.signals(r, f"{plans}/share-links.md"))

    def test_the_default_vague_words_match_plan_works_naming_rule(self):
        naming = Path(__file__).resolve().parents[2] / "plan-work" / "references" / "naming.md"
        if not naming.is_file():
            self.skipTest("plan-work is not beside doc-tidy")
        rule = re.search(r"^4\. No word.*?(?=^\d\. )", naming.read_text(), re.S | re.M).group(0)
        self.assertEqual(re.findall(r"`([a-z]+)`", rule), doc_tidy.DEFAULT_VAGUE_WORDS)

    def test_a_plans_readme_is_not_a_plan(self):
        self.p.write("docs/implementation-plans/README.md", "# Plans\n\nHow plans are written, with no status.\n")
        self.p.commit(RECENT)
        self.assertEqual(self.p.signals(self.p.scan(), "docs/implementation-plans/README.md"), set())

    def test_superseded_must_name_a_doc_that_exists(self):
        self.p.write("docs/implementation-plans/new-plan.md", "# N\n\nStatus: draft, 1 Nov 2026\n")
        self.p.write("docs/implementation-plans/a-plan.md", "# A\n\nStatus: superseded, by new-plan.md\n")
        self.p.write("docs/implementation-plans/b-plan.md", "# B\n\nStatus: superseded, by gone-plan.md\n")
        self.p.commit(RECENT)
        r = self.p.scan()
        self.assertNotIn("superseded-target-missing", self.p.signals(r, "docs/implementation-plans/a-plan.md"))
        self.assertIn("superseded-target-missing", self.p.signals(r, "docs/implementation-plans/b-plan.md"))


class FactTests(unittest.TestCase):
    def setUp(self):
        self.p = Project()
        self.addCleanup(self.p.tmp.cleanup)
        self.p.write("docs/readme-docs/README.md", "# Index\n\n- guide.md\n- other.md\n")

    def test_broken_links_and_paths_are_found_and_good_ones_are_not(self):
        self.p.write("scripts/run.sh", "echo\n")
        self.p.write("docs/readme-docs/other.md", "# O\n\nSome words so it is not empty at all.\n")
        self.p.write("docs/readme-docs/guide.md", """
            # Guide

            See [other](other.md), [gone](gone.md) and [web](https://example.com).
            Run `scripts/run.sh` or `scripts/missing.sh`; `not a path` and `foo/bar` are prose.
            """)
        self.p.commit(RECENT)
        sig = self.p.doc(self.p.scan(), "docs/readme-docs/guide.md")["signals"]
        details = " ".join(s["detail"] for s in sig)
        self.assertIn("gone.md", details)
        self.assertIn("scripts/missing.sh", details)
        self.assertNotIn("other.md", details)
        self.assertNotIn("run.sh", details)
        self.assertNotIn("foo/bar", details)

    def test_plans_keep_history_and_repo_relative_or_ignored_paths_are_not_broken(self):
        self.p.write("docs/readme-docs/other.md", "# O\n\nSome words so it is not empty at all.\n")
        self.p.write("app-repo/lib/main.dart", "x\n")
        self.p.write("app-repo/.gitignore", "build/\n")
        self.p.write("docs/implementation-plans/a-plan.md", "# A\n\nStatus: done, 1 Oct 2026\n\nTouched `docs/gone.md`.\n")
        self.p.write("docs/readme-docs/guide.md", "# G\n\nThe app starts in `lib/main.dart`; the bundle is `build/app.aab`.\n")
        self.p.commit(RECENT)
        self.p.commit(RECENT, self.p.repo)
        r = self.p.scan()
        self.assertNotIn("broken-path", self.p.signals(r, "docs/implementation-plans/a-plan.md"))
        self.assertNotIn("broken-path", self.p.signals(r, "docs/readme-docs/guide.md"))

    def test_same_named_docs_that_differ_by_design_are_not_drift(self):
        self.p.write("docs/readme-docs/arch.md", "# Architecture\n\nThe workspace holds docs, scripts and the rule masters only.\n")
        self.p.write("app-repo/docs/readme-docs/arch.md", "# Architecture\n\nFlutter, bloc for state, get_it for wiring, dio for HTTP calls.\n")
        self.p.commit(RECENT)
        self.p.commit(RECENT, self.p.repo)
        self.assertNotIn("copy-drift", self.p.signals(self.p.scan(), "app-repo/docs/readme-docs/arch.md"))

    def test_an_explainer_older_than_the_code_it_names_is_flagged(self):
        self.p.write("src/app.js", "1\n")
        self.p.write("docs/readme-docs/guide.md", "# G\n\nThe app lives in `src/app.js`, read it first.\n")
        self.p.write("docs/readme-docs/other.md", "# O\n\nNames nothing, so nothing can drift under it.\n")
        self.p.commit(OLD)
        self.p.write("src/app.js", "2\n")
        self.p.commit(RECENT)
        r = self.p.scan()
        self.assertIn("subject-changed", self.p.signals(r, "docs/readme-docs/guide.md"))
        self.assertNotIn("subject-changed", self.p.signals(r, "docs/readme-docs/other.md"))

    def test_stray_root_doc_duplicate_empty_and_index(self):
        self.p.write("docs/readme-docs/guide.md", "# G\n\nSame body in two places, word for word here.\n")
        self.p.write("docs/readme-docs/copy.md", "# G\n\nSame body in two places, word for word here.\n")
        self.p.write("docs/readme-docs/other.md", "# Empty\n\n")
        self.p.write("docs/STRAY_NOTE.md", "# Stray\n\nThis sits at the docs root, which the rules forbid.\n")
        self.p.commit(RECENT)
        r = self.p.scan()
        self.assertIn("duplicate", self.p.signals(r, "docs/readme-docs/copy.md"))
        self.assertIn("missing-from-index", self.p.signals(r, "docs/readme-docs/copy.md"))
        self.assertNotIn("missing-from-index", self.p.signals(r, "docs/readme-docs/guide.md"))
        self.assertIn("empty", self.p.signals(r, "docs/readme-docs/other.md"))
        stray = self.p.doc(r, "docs/STRAY_NOTE.md")
        self.assertIn("stray-root", {s["type"] for s in stray["signals"]})

    def test_copies_of_one_doc_in_two_repos_that_differ_are_flagged(self):
        shared = "".join(f"Step {n}: the same instruction in both copies.\n" for n in range(1, 10))
        self.p.write("docs/readme-docs/deploy.md", "# Deploy\n\n" + shared + "Last step: version one.\n")
        self.p.write("app-repo/docs/readme-docs/deploy.md", "# Deploy\n\n" + shared + "Last step: version two.\n")
        self.p.commit(RECENT)
        self.p.commit(RECENT, self.p.repo)
        r = self.p.scan()
        self.assertIn("copy-drift", self.p.signals(r, "app-repo/docs/readme-docs/deploy.md"))

    def test_scope_limits_the_scan_to_one_area(self):
        self.p.write("docs/readme-docs/guide.md", "# G\n\nWords enough to count as a real doc here.\n")
        self.p.write("docs/implementation-plans/a-plan.md", "# A\n\nNo status.\n")
        self.p.commit(RECENT)
        paths = {d["path"] for d in self.p.scan("docs/implementation-plans")["docs"]}
        self.assertEqual(paths, {"docs/implementation-plans/a-plan.md"})


class ApplyTests(unittest.TestCase):
    def setUp(self):
        self.p = Project()
        self.addCleanup(self.p.tmp.cleanup)
        p = self.p
        p.write("docs/implementation-plans/x-plan.md", "# X\n\nStatus: done, 12 Oct 2026\n\nSee [guide](../readme-docs/guide.md).\n")
        p.write("docs/implementation-plans/y-plan.md", "# Y\n\nBuilt on [x](x-plan.md).\n")
        p.write("docs/implementation-plans/z-plan.md", "# Z\n\n**Status:** approved 23 Oct 2026\n")
        p.write("docs/readme-docs/guide.md", "# Guide\n\nThe X work: `docs/implementation-plans/x-plan.md`.\n")
        p.write("CLAUDE.md", "Read [x](docs/implementation-plans/x-plan.md).\n")
        (p.memory / "note.md").write_text(f"Plan at {p.root}/docs/implementation-plans/x-plan.md and docs/implementation-plans/x-plan.md\n")
        p.commit(OLD)

    def triage(self, rows: list[tuple[str, str, str, str]]) -> Path:
        lines = ["# Triage", "", "| ok | # | File | Action | Value | Evidence | Confidence |", "|---|---|---|---|---|---|---|"]
        for n, (ok, path, action, value) in enumerate(rows, 1):
            lines.append(f"| {ok} | {n} | {path} | {action} | {value} | e | high |")
        t = self.p.root / "tmp" / "triage.md"
        t.parent.mkdir(parents=True, exist_ok=True)
        t.write_text("\n".join(lines) + "\n")
        return t

    def apply(self, rows) -> dict:
        os.environ["DOC_TIDY_TODAY"] = TODAY
        return doc_tidy.apply(doc_tidy.load_config(self.p.root), self.triage(rows))

    def read(self, rel: str) -> str:
        return (self.p.root / rel).read_text()

    def test_archive_moves_the_file_and_rewrites_every_inbound_link(self):
        report = self.apply([("y", "docs/implementation-plans/x-plan.md", "archive", "")])
        self.assertFalse((self.p.root / "docs/implementation-plans/x-plan.md").exists())
        moved = self.read("docs/implementation-plans/archive/x-plan.md")
        self.assertIn("](../../readme-docs/guide.md)", moved)
        self.assertIn("](archive/x-plan.md)", self.read("docs/implementation-plans/y-plan.md"))
        self.assertIn("`docs/implementation-plans/archive/x-plan.md`", self.read("docs/readme-docs/guide.md"))
        self.assertIn("](docs/implementation-plans/archive/x-plan.md)", self.read("CLAUDE.md"))
        note = (self.p.memory / "note.md").read_text()
        self.assertIn(f"{self.p.root}/docs/implementation-plans/archive/x-plan.md", note)
        self.assertIn(" docs/implementation-plans/archive/x-plan.md", note)
        self.assertNotIn("archive/archive", note)
        self.assertEqual(report["blocked"], [])

    def test_a_backticked_relative_path_is_rewritten_both_ways(self):
        audit = self.p.write("docs/issues-info-docs/hunt.md", "Fixes in `../implementation-plans/x-plan.md`.\n")
        self.p.write("docs/implementation-plans/x-plan.md", "# X\n\nSee `../readme-docs/guide.md`.\n")
        self.apply([("y", "docs/implementation-plans/x-plan.md", "archive", "")])
        self.assertIn("`../implementation-plans/archive/x-plan.md`", audit.read_text())
        self.assertIn("`../../readme-docs/guide.md`", self.read("docs/implementation-plans/archive/x-plan.md"))

    def test_a_workspace_doc_naming_a_repo_doc_by_its_in_repo_path_is_rewritten_unless_ambiguous(self):
        self.p.write("app-repo/docs/implementation-plans/q-plan.md", "---\nstatus: done\n---\n# Q\n\nWords about q here.\n")
        self.p.write("docs/implementation-plans/w-plan.md", "# W\n\nSee `docs/implementation-plans/y-plan.md` here, "
                     "and the app's `docs/implementation-plans/q-plan.md` in the app repo.\n")
        report = self.apply([("y", "app-repo/docs/implementation-plans/q-plan.md", "archive", ""),
                             ("y", "app-repo/docs/readme-docs/arch.md", "edit", "by hand")])
        w = self.read("docs/implementation-plans/w-plan.md")
        self.assertIn("`docs/implementation-plans/archive/q-plan.md` in the app repo", w)
        self.assertIn("`docs/implementation-plans/y-plan.md` here", w)  # a workspace file of that path: left alone
        self.assertEqual([r for r in report["refused"] if r["action"] == "edit"], [])

    def test_a_folder_owned_by_another_tool_is_never_edited_but_its_reference_is_reported(self):
        self.p.config["link_exclude"] = ["docs/feature-map"]
        self.p.write_config()
        entry = self.p.write("docs/feature-map/features/x.md", "Plan: `docs/implementation-plans/x-plan.md`.\n")
        report = self.apply([("y", "docs/implementation-plans/x-plan.md", "archive", "")])
        self.assertEqual(entry.read_text(), "Plan: `docs/implementation-plans/x-plan.md`.\n")
        self.assertEqual(len(report["excluded_refs"]), 1)
        self.assertIn("docs/feature-map/features/x.md", report["excluded_refs"][0])

    def test_status_is_replaced_or_inserted_and_unapproved_rows_are_skipped(self):
        self.apply([
            ("y", "docs/implementation-plans/z-plan.md", "status", "approved, 23 Oct 2026"),
            ("y", "docs/implementation-plans/y-plan.md", "status", "built, 1 Nov 2026, app #12"),
            ("", "docs/implementation-plans/x-plan.md", "archive", ""),
        ])
        z = self.read("docs/implementation-plans/z-plan.md")
        self.assertTrue(z.startswith("---\nstatus: approved\nupdated: 2026-10-23\n---\n"), z)
        self.assertNotIn("Status:", z)
        y = self.read("docs/implementation-plans/y-plan.md")
        self.assertTrue(y.startswith('---\nstatus: built\nupdated: 2026-11-01\nevidence: "app #12"\n---\n# Y\n\nBuilt on'), y)
        self.assertTrue((self.p.root / "docs/implementation-plans/x-plan.md").exists())

    def test_frontmatter_status_keeps_other_keys_and_is_read_back(self):
        f = self.p.write("docs/implementation-plans/w-plan.md",
                         "---\ntitle: W\nstatus: draft\n---\n# W\n\nWords about w that make a body long enough.\n")
        self.apply([("y", "docs/implementation-plans/w-plan.md", "status", 'superseded, 2 Nov 2026, by y-plan.md "v2"')])
        text = f.read_text()
        self.assertTrue(text.startswith('---\ntitle: W\nstatus: superseded\nupdated: 2026-11-02\n'
                                        'evidence: "by y-plan.md \\"v2\\""\n---\n# W\n'), text)
        value, word = doc_tidy.parse_status(text)
        self.assertEqual(word, "superseded")
        self.assertIn('y-plan.md "v2"', value)
        self.assertEqual(doc_tidy.status_place(text), "frontmatter")

    def test_migrate_dates_an_undated_line_from_the_file_not_today(self):
        f = self.p.write("docs/implementation-plans/t-plan.md",
                         "# T\n\nStatus: parked\n\nWords about t that make a body long enough.\n")
        when = 1760000000  # 2025-10-09
        os.utime(f, (when, when))
        doc_tidy.migrate(doc_tidy.load_config(self.p.root), None)["changed"]
        self.assertTrue(f.read_text().startswith("---\nstatus: parked\nupdated: 2025-10-09\n---\n"), f.read_text())

    def test_a_body_status_line_is_a_check_problem_and_migrate_moves_it(self):
        self.p.write("docs/implementation-plans/v-plan.md",
                     "# V\n\nStatus: done, 3 Nov 2026, backend #9\n\nWords about v that make a body long enough.\n")
        self.p.write("docs/implementation-plans/u-plan.md",
                     "# U\n\nStatus: half done\n\nWords about u that make a body long enough.\n")
        cfg = doc_tidy.load_config(self.p.root)
        probs = {p["path"]: p["problem"] for p in doc_tidy.check(cfg)}
        self.assertIn("frontmatter", probs["docs/implementation-plans/v-plan.md"])
        moved = doc_tidy.migrate(cfg, None)["changed"]
        self.assertIn("docs/implementation-plans/v-plan.md", moved)
        self.assertNotIn("docs/implementation-plans/u-plan.md", moved)  # word not in the set: left for judgment
        self.assertTrue(self.read("docs/implementation-plans/v-plan.md").startswith(
            '---\nstatus: done\nupdated: 2026-11-03\nevidence: "backend #9"\n---\n# V\n\nWords about v'))
        self.assertNotIn("docs/implementation-plans/v-plan.md", {p["path"] for p in doc_tidy.check(cfg)})

    def test_a_wrapped_status_paragraph_is_kept_as_an_approval_note(self):
        self.p.write("docs/implementation-plans/w-plan.md",
                     "# W\n\n**Status:** approved by the owner on 2 Nov 2026, with the default answers. Built the\n"
                     "same day; see the Review section.\n**Ticket:** 123\n\nWords about w.\n")
        self.p.write("docs/implementation-plans/s-plan.md",
                     "# S\n\n**Status:** approved 2 Nov 2026.\n**Ticket:** 124\n\nWords about s.\n")
        self.apply([("y", "docs/implementation-plans/w-plan.md", "status", "done, 28 Nov 2026, app #12"),
                    ("y", "docs/implementation-plans/s-plan.md", "status", "done, 28 Nov 2026, app #13")])
        w = self.read("docs/implementation-plans/w-plan.md")
        self.assertIn("\n**Approval note:** approved by the owner on 2 Nov 2026, with the default answers. Built the\n"
                      "same day; see the Review section.\n**Ticket:** 123\n", w)
        self.assertNotIn("Status:", w)
        s = self.read("docs/implementation-plans/s-plan.md")
        self.assertIn("# S\n\n**Ticket:** 124\n", s)  # a one-line status is removed as before
        self.assertNotIn("Approval note", s)

    def test_status_then_archive_of_one_file_in_one_run(self):
        self.apply([
            ("y", "docs/implementation-plans/z-plan.md", "status", "dropped, 28 Nov 2026"),
            ("y", "docs/implementation-plans/z-plan.md", "archive", ""),
        ])
        self.assertIn("\nstatus: dropped\nupdated: 2026-11-28\n", self.read("docs/implementation-plans/archive/z-plan.md"))

    def test_move_puts_a_file_where_the_value_says(self):
        self.p.write("docs/STRAY.md", "# Stray\n\nWords.\n")
        self.apply([("y", "docs/STRAY.md", "move", "docs/readme-docs/stray.md")])
        self.assertTrue((self.p.root / "docs/readme-docs/stray.md").exists())

    def test_delete_refuses_a_file_that_is_neither_empty_nor_a_duplicate(self):
        self.p.write("docs/readme-docs/a.md", "# A\n\nSame words in both files right here.\n")
        self.p.write("docs/readme-docs/b.md", "# A\n\nSame words in both files right here.\n")
        self.p.write("docs/readme-docs/e.md", "# E\n")
        report = self.apply([
            ("y", "docs/readme-docs/guide.md", "delete", ""),
            ("y", "docs/readme-docs/b.md", "delete", "docs/readme-docs/a.md"),
            ("y", "docs/readme-docs/e.md", "delete", ""),
        ])
        self.assertTrue((self.p.root / "docs/readme-docs/guide.md").exists())
        self.assertFalse((self.p.root / "docs/readme-docs/b.md").exists())
        self.assertFalse((self.p.root / "docs/readme-docs/e.md").exists())
        self.assertEqual(len(report["refused"]), 1)


class CheckAndTriageTests(unittest.TestCase):
    def setUp(self):
        self.p = Project()
        self.addCleanup(self.p.tmp.cleanup)

    def test_check_warns_until_enforced(self):
        self.p.write("docs/implementation-plans/a-plan.md", "# A\n\nNo status.\n")
        self.p.write("docs/implementation-plans/archive/old-plan.md", "# Old\n\nNo status either, but archived.\n")
        self.p.commit(RECENT)
        os.environ["DOC_TIDY_TODAY"] = TODAY
        problems = doc_tidy.check(doc_tidy.load_config(self.p.root))
        self.assertEqual([x["path"] for x in problems], ["docs/implementation-plans/a-plan.md"])

    def test_triage_skeleton_proposes_actions_from_signals(self):
        self.p.write("docs/implementation-plans/old-done-plan.md", "# P\n\nStatus: done, 12 Oct 2026\n")
        self.p.write("docs/implementation-plans/legacy-plan.md", "# P\n\nStatus: parked, 1 Oct 2026, waiting\n")
        self.p.write("docs/implementation-plans/odd-plan.md", "# P\n\nStatus: not pursued (30 Sep 2026)\n")
        self.p.commit(OLD)
        text = doc_tidy.triage_markdown(self.p.scan(), "plans")
        self.assertRegex(text, r"\|\s*\|\s*\d+\s*\| docs/implementation-plans/old-done-plan.md \| archive \|")
        self.assertIn("| status | dropped, not pursued (30 Sep 2026) |", text)
        self.assertNotIn("legacy-plan.md", text)


class MigrateSafetyTests(unittest.TestCase):
    """migrate is mechanical, so it must skip anything that needs judgment: held docs and mixed statuses."""

    def setUp(self):
        self.p = Project()
        self.addCleanup(self.p.tmp.cleanup)

    def test_migrate_leaves_a_held_doc_alone_and_says_so(self):
        f = self.p.write("docs/implementation-plans/held-plan.md",
                         "# H\n\nStatus: parked, 1 Oct 2026, waiting on the client\n\nWords about h here.\n")
        before = f.read_text()
        self.p.config["holds"] = ["held-plan.md"]
        self.p.write_config()
        out = doc_tidy.migrate(doc_tidy.load_config(self.p.root), None)
        self.assertEqual(f.read_text(), before)
        self.assertEqual(out["changed"], [])
        self.assertIn("held", out["skipped"]["docs/implementation-plans/held-plan.md"])

    def test_migrate_skips_a_status_that_names_a_later_state(self):
        mixed = self.p.write("docs/implementation-plans/m-plan.md",
                             "# M\n\nStatus: Approved 2 Nov 2026 with the default answers. Built the same day.\n\nWords.\n")
        same = self.p.write("docs/implementation-plans/s-plan.md",
                            "# S\n\nStatus: merged-dev, 27 Oct 2026, merged as backend #103\n\nWords about s.\n")
        before = mixed.read_text()
        out = doc_tidy.migrate(doc_tidy.load_config(self.p.root), None)
        self.assertEqual(mixed.read_text(), before)
        self.assertIn("built", out["skipped"]["docs/implementation-plans/m-plan.md"])
        self.assertEqual(out["changed"], ["docs/implementation-plans/s-plan.md"])  # merged agrees with merged-dev
        self.assertTrue(same.read_text().startswith("---\nstatus: merged-dev\n"))

    def test_migrate_dry_run_writes_nothing(self):
        f = self.p.write("docs/implementation-plans/v-plan.md", "# V\n\nStatus: done, 3 Nov 2026\n\nWords about v.\n")
        before = f.read_text()
        out = doc_tidy.migrate(doc_tidy.load_config(self.p.root), None, dry_run=True)
        self.assertEqual(out["changed"], ["docs/implementation-plans/v-plan.md"])
        self.assertEqual(f.read_text(), before)

    def test_scan_flags_a_mixed_body_status_for_judgment(self):
        self.p.write("docs/implementation-plans/m-plan.md",
                     "# M\n\nStatus: approved 2 Nov 2026. Built the same day.\n\nWords about m here.\n")
        self.p.commit(RECENT)
        r = self.p.scan()
        self.assertIn("mixed-status", self.p.signals(r, "docs/implementation-plans/m-plan.md"))
        self.assertIn("| flag | status names more than one state", doc_tidy.triage_markdown(r, "plans"))

    def test_check_does_not_hold_a_held_doc_to_frontmatter(self):
        self.p.write("docs/implementation-plans/held-plan.md", "# H\n\nStatus: parked, 1 Oct 2026\n\nWords about h.\n")
        self.p.config["holds"] = ["held-plan.md"]
        self.p.write_config()
        self.assertEqual(doc_tidy.check(doc_tidy.load_config(self.p.root)), [])


class ReviewedDateTests(unittest.TestCase):
    """An explainer someone checked against the code says so with `reviewed:`; older code changes stop flagging it."""

    def setUp(self):
        self.p = Project()
        self.addCleanup(self.p.tmp.cleanup)
        self.p.write("docs/readme-docs/README.md", "# Index\n\n- guide.md\n")

    def test_a_review_after_the_code_change_silences_subject_changed(self):
        self.p.write("src/app.js", "1\n")
        g = self.p.write("docs/readme-docs/guide.md", "# G\n\nThe app lives in `src/app.js`, read it first.\n")
        self.p.commit(OLD)
        self.p.write("src/app.js", "2\n")
        self.p.commit(RECENT)
        self.assertIn("subject-changed", self.p.signals(self.p.scan(), "docs/readme-docs/guide.md"))
        g.write_text("---\nreviewed: 2026-11-27\n---\n" + g.read_text())
        self.assertNotIn("subject-changed", self.p.signals(self.p.scan(), "docs/readme-docs/guide.md"))
        g.write_text(g.read_text().replace("2026-11-27", "2026-11-01"))  # reviewed before the change: still flagged
        self.assertIn("subject-changed", self.p.signals(self.p.scan(), "docs/readme-docs/guide.md"))

    def test_a_reviewed_row_writes_the_date_and_keeps_other_keys(self):
        g = self.p.write("docs/readme-docs/guide.md", "---\ntitle: G\n---\n# G\n\nWords enough for a real doc.\n")
        self.p.write("tmp/t.md", "| ok | # | File | Action | Value | Evidence | Confidence |\n|---|---|---|---|---|---|---|\n"
                     "| y | 1 | docs/readme-docs/guide.md | reviewed |  | read against src | high |\n")
        os.environ["DOC_TIDY_TODAY"] = TODAY
        report = doc_tidy.apply(doc_tidy.load_config(self.p.root), self.p.root / "tmp/t.md")
        self.assertEqual(report["reviewed"], ["docs/readme-docs/guide.md"])
        self.assertTrue(g.read_text().startswith(f"---\ntitle: G\nreviewed: {TODAY}\n---\n# G\n"), g.read_text())

    def test_a_reviewed_only_commit_is_not_a_content_change(self):
        self.assertTrue(doc_tidy.status_only_line("reviewed: 2026-11-27"))


class CodeReferenceTests(unittest.TestCase):
    """A doc named by code, tests or tool files outside the link roots breaks those files when it moves."""

    def setUp(self):
        self.p = Project()
        self.addCleanup(self.p.tmp.cleanup)
        self.p.write("docs/implementation-plans/old-done-plan.md", "---\nstatus: done\nupdated: 2026-09-01\n---\n# P\n\nWords.\n")
        self.p.write("docs/implementation-plans/free-done-plan.md", "---\nstatus: done\nupdated: 2026-09-01\n---\n# F\n\nWords.\n")

    def test_an_archive_candidate_named_in_code_is_flagged_not_proposed(self):
        self.p.write("scripts/check.sh", "grep -q x docs/implementation-plans/old-done-plan.md\n")
        self.p.write("app-repo/src/a.test.js", "// see docs/implementation-plans/old-done-plan.md\n")
        self.p.commit(OLD)
        self.p.commit(OLD, self.p.repo)
        r = self.p.scan()
        sig = {s["type"]: s for s in self.p.doc(r, "docs/implementation-plans/old-done-plan.md")["signals"]}
        self.assertIn("named-in-code", sig)
        self.assertIn("scripts/check.sh", sig["named-in-code"]["detail"])
        self.assertIn("app-repo/src/a.test.js", sig["named-in-code"]["detail"])
        self.assertNotIn("named-in-code", self.p.signals(r, "docs/implementation-plans/free-done-plan.md"))
        text = doc_tidy.triage_markdown(r, "plans")
        self.assertNotRegex(text, r"old-done-plan.md \| archive \|")
        self.assertRegex(text, r"old-done-plan.md \| flag \| named in code")
        self.assertRegex(text, r"free-done-plan.md \| archive \|")

    def test_apply_reports_code_that_still_names_a_moved_doc(self):
        self.p.write("scripts/check.sh", "cat docs/implementation-plans/old-done-plan.md\n")
        self.p.commit(OLD)
        self.p.write("tmp/t.md", "| ok | # | File | Action | Value | Evidence | Confidence |\n|---|---|---|---|---|---|---|\n"
                     "| y | 1 | docs/implementation-plans/old-done-plan.md | archive |  | e | high |\n")
        report = doc_tidy.apply(doc_tidy.load_config(self.p.root), self.p.root / "tmp/t.md")
        self.assertEqual(len(report["code_refs"]), 1)
        self.assertIn("scripts/check.sh", report["code_refs"][0])


class DecisionTests(unittest.TestCase):
    """A row the person declined (`n`) is remembered, so the next scan does not propose it again."""

    def setUp(self):
        self.p = Project()
        self.addCleanup(self.p.tmp.cleanup)
        self.p.write("docs/implementation-plans/old-done-plan.md", "---\nstatus: done\nupdated: 2026-09-01\n---\n# P\n\nWords.\n")
        self.p.commit(OLD)

    def triage(self, ok: str) -> Path:
        return self.p.write("tmp/t.md", "| ok | # | File | Action | Value | Evidence | Confidence |\n|---|---|---|---|---|---|---|\n"
                            f"| {ok} | 1 | docs/implementation-plans/old-done-plan.md | archive |  | e | medium |\n")

    def test_a_declined_row_is_recorded_and_not_proposed_again_until_the_doc_changes(self):
        os.environ["DOC_TIDY_TODAY"] = TODAY
        report = doc_tidy.apply(doc_tidy.load_config(self.p.root), self.triage("n"))
        self.assertEqual(report["declined"], ["docs/implementation-plans/old-done-plan.md archive"])
        self.assertTrue((self.p.root / "docs/implementation-plans/old-done-plan.md").exists())
        self.assertTrue((self.p.root / "docs/doc-tidy/decisions.json").is_file())
        self.assertNotIn("old-done-plan.md | archive", doc_tidy.triage_markdown(self.p.scan(), "plans"))
        f = self.p.root / "docs/implementation-plans/old-done-plan.md"
        f.write_text(f.read_text() + "\nA new paragraph.\n")
        self.p.commit("2026-10-01T09:00:00")  # changed since the decision, and still quiet long enough to archive
        self.assertIn("old-done-plan.md | archive", doc_tidy.triage_markdown(self.p.scan(), "plans"))

    def test_apply_counts_rows_left_undecided(self):
        os.environ["DOC_TIDY_TODAY"] = TODAY
        report = doc_tidy.apply(doc_tidy.load_config(self.p.root), self.triage(""))
        self.assertEqual(report["undecided"], 1)


class StatusListTests(unittest.TestCase):
    README = "docs/implementation-plans/README.md"

    def setUp(self):
        self.p = Project()
        self.addCleanup(self.p.tmp.cleanup)
        self.p.config["status_list"] = self.README
        self.p.write_config()
        self.p.write(self.README, "# Plans\n\nIntro.\n\n<!-- doc-tidy:status-list:start -->\n"
                                  "<!-- doc-tidy:status-list:end -->\n\n## Rules\n\nKept as written.\n")
        plan = "---\nstatus: {s}\nupdated: {d}\n---\n\n# {t}\n"
        self.p.write("docs/implementation-plans/product/b-plan.md", plan.format(s="parked", d="2026-11-01", t="Parked one"))
        self.p.write("docs/implementation-plans/a-plan.md", plan.format(s="in-progress", d="2026-11-20", t="Going"))
        self.p.write("docs/implementation-plans/c-plan.md", plan.format(s="in-progress", d="2026-11-25", t="Newer"))
        self.p.write("docs/implementation-plans/d-plan.md", plan.format(s="merged-dev", d="2026-11-25", t="Merged"))
        self.p.write("docs/implementation-plans/e-plan.md", "# No status\n\nWords.\n")
        self.p.write("docs/implementation-plans/archive/f-plan.md", plan.format(s="draft", d="2026-10-01", t="Old"))
        self.p.write("app-repo/docs/implementation-plans/g-plan.md", plan.format(s="built", d="2026-11-24", t="Repo"))

    def run_cmd(self, *extra: str) -> int:
        with open(os.devnull, "w") as null:
            old, sys.stdout = sys.stdout, null
            try:
                return doc_tidy.main(["status-list", "--root", str(self.p.root), *extra])
            finally:
                sys.stdout = old

    def readme(self) -> str:
        return (self.p.root / self.README).read_text(encoding="utf-8")

    def test_writes_unfinished_plans_by_status_between_the_markers_only(self):
        self.assertEqual(self.run_cmd(), 0)
        text = self.readme()
        self.assertTrue(text.startswith("# Plans\n\nIntro.\n\n<!-- doc-tidy:status-list:start -->"))
        self.assertTrue(text.endswith("<!-- doc-tidy:status-list:end -->\n\n## Rules\n\nKept as written.\n"))
        self.assertIn("### In progress (2)\n\n- [c-plan.md](c-plan.md), 2026-11-25: Newer\n"
                      "- [a-plan.md](a-plan.md), 2026-11-20: Going\n", text)
        self.assertIn("### Parked (1)\n\n- [product/b-plan.md](product/b-plan.md), 2026-11-01: Parked one\n", text)
        self.assertIn("- [../../app-repo/docs/implementation-plans/g-plan.md](../../app-repo/docs/implementation-plans/"
                      "g-plan.md), 2026-11-24: Repo", text)
        self.assertIn("### No valid status (1)\n\n- [e-plan.md](e-plan.md), no date: No status\n", text)
        self.assertIn("### Draft (0)\n\nNone.\n", text)
        self.assertIn("Finished and not yet archived: 1 `merged-dev`.", text)
        self.assertNotIn("f-plan", text)

    def test_check_fails_while_out_of_date_and_passes_after_a_write(self):
        self.assertEqual(self.run_cmd("--check"), 1)
        self.run_cmd()
        self.assertEqual(self.run_cmd("--check"), 0)
        self.p.write("docs/implementation-plans/a-plan.md", "---\nstatus: built\nupdated: 2026-11-27\n---\n\n# Going\n")
        self.assertEqual(self.run_cmd("--check"), 1)

    def test_a_file_without_the_markers_is_refused_and_left_alone(self):
        self.p.write(self.README, "# Plans\n")
        self.assertEqual(self.run_cmd(), 1)
        self.assertEqual(self.readme(), "# Plans\n")


if __name__ == "__main__":
    unittest.main()

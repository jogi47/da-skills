"""Fixture tests for doc_tidy.py: each signal on a tree that has it and one that does not, and each apply step.

Run: python3 -m unittest test_doc_tidy   (from this folder)
"""
from __future__ import annotations

import json
import os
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
        self.p.write("docs/implementation-plans/old-parked-plan.md", "# P\n\nStatus: parked, 1 Oct 2026\n")
        self.p.write("docs/implementation-plans/old-draft-plan.md", "# P\n\nStatus: draft, 1 Sep 2026\n")
        self.p.commit(OLD)
        self.p.write("docs/implementation-plans/new-done-plan.md", "# P\n\nStatus: done, 25 Nov 2026\n")
        self.p.commit(RECENT)
        r = self.p.scan()
        self.assertIn("archive-candidate", self.p.signals(r, "docs/implementation-plans/old-done-plan.md"))
        self.assertNotIn("archive-candidate", self.p.signals(r, "docs/implementation-plans/new-done-plan.md"))
        self.assertNotIn("archive-candidate", self.p.signals(r, "docs/implementation-plans/old-merged-plan.md"))
        self.assertEqual(self.p.signals(r, "docs/implementation-plans/old-parked-plan.md"), set())
        self.assertIn("stale-status", self.p.signals(r, "docs/implementation-plans/old-draft-plan.md"))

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
        doc_tidy.migrate(doc_tidy.load_config(self.p.root), None)
        self.assertTrue(f.read_text().startswith("---\nstatus: parked\nupdated: 2025-10-09\n---\n"), f.read_text())

    def test_a_body_status_line_is_a_check_problem_and_migrate_moves_it(self):
        self.p.write("docs/implementation-plans/v-plan.md",
                     "# V\n\nStatus: done, 3 Nov 2026, backend #9\n\nWords about v that make a body long enough.\n")
        self.p.write("docs/implementation-plans/u-plan.md",
                     "# U\n\nStatus: half done\n\nWords about u that make a body long enough.\n")
        cfg = doc_tidy.load_config(self.p.root)
        probs = {p["path"]: p["problem"] for p in doc_tidy.check(cfg)}
        self.assertIn("frontmatter", probs["docs/implementation-plans/v-plan.md"])
        moved = doc_tidy.migrate(cfg, None)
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


if __name__ == "__main__":
    unittest.main()

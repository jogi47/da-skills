"""Tests for scripts/ado.py that need no Azure DevOps access: the hand-off rules, links, text
conversion and the comment guard. Every call to az is patched out.

Run from the skill folder: python3 -m unittest discover -s tests
"""
import argparse
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.dont_write_bytecode = True
import ado  # noqa: E402

CM, IW = "Clubmatch", "Inspection Worx"
CUR_IW = "Inspection Worx\\Sprint 19 (03 Dec - 16 Dec)"


def item(i, typ, state="Committed", project=CM, title="T", iteration=None, assigned=None,
         parent=None, children=(), fields=None):
    rels = []
    if parent:
        rels.append({"rel": "System.LinkTypes.Hierarchy-Reverse", "url": f"https://x/_apis/wit/workItems/{parent}"})
    for c in children:
        rels.append({"rel": "System.LinkTypes.Hierarchy-Forward", "url": f"https://x/_apis/wit/workItems/{c}"})
    flds = {"System.WorkItemType": typ, "System.State": state, "System.TeamProject": project,
            "System.Title": title,
            "System.IterationPath": iteration or (f"{CM}\\Sprint 2" if project == CM else CUR_IW)}
    if assigned:
        flds["System.AssignedTo"] = {"displayName": assigned, "uniqueName": assigned}
    flds.update(fields or {})
    return {"id": i, "fields": flds, "relations": rels}


def plan(items, related):
    steps, notes = ado.handoff_plan(items, {r["id"]: r for r in related}, {"inspection-worx": CUR_IW})
    return steps, notes


def creates(steps):
    return [(t, d["title"], d["assign"], d["iteration"], d["state"]) for k, t, d in steps if k == "create"]


def moves(steps):
    return [(t, d["to"], d.get("assign")) for k, t, d in steps if k == "state"]


class HandoffRules(unittest.TestCase):
    def test_bug_without_tasks_gets_fix_and_qa_in_parent_sprint(self):
        bug = item(1, "Bug", iteration=f"{CM}\\Sprint 3")
        steps, _ = plan([bug], [])
        self.assertEqual(moves(steps), [(1, "In Review", None)])
        self.assertEqual(creates(steps), [
            (1, "Fix", "jigar@tappable.co.uk", f"{CM}\\Sprint 3", "In Review"),
            (1, "QA", "ryan@tappable.co.uk", f"{CM}\\Sprint 3", None)])

    def test_pbi_gets_implement_task(self):
        steps, _ = plan([item(1, "Product Backlog Item")], [])
        self.assertEqual([c[1] for c in creates(steps)], ["Implement", "QA"])

    def test_story_bug_only_moves_state(self):
        steps, notes = plan([item(1, "Story Bug", state="New")], [])
        self.assertEqual(moves(steps), [(1, "In Review", None)])
        self.assertEqual(creates(steps), [])
        self.assertTrue(any("Story Bug" in n for n in notes))

    def test_bug_under_pbi_gets_no_tasks(self):
        pbi = item(9, "Product Backlog Item")
        steps, _ = plan([item(1, "Bug", parent=9)], [pbi])
        self.assertEqual(creates(steps), [])
        self.assertEqual(moves(steps), [(1, "In Review", None)])

    def test_existing_fix_follows_parent_and_qa_untouched(self):
        fix = item(2, "Task", state="In Progress", title="Fix", assigned="jigar@tappable.co.uk")
        qa = item(3, "Task", state="In Progress", title="QA", assigned="ryan@tappable.co.uk")
        steps, notes = plan([item(1, "Bug", children=(2, 3))], [fix, qa])
        self.assertEqual(moves(steps), [(1, "In Review", None), (2, "In Review", None)])
        self.assertEqual(creates(steps), [])
        self.assertNotIn(3, [t for _, t, _ in steps])
        self.assertTrue(any("QA task 3" in n for n in notes))

    def test_already_in_review_with_tasks_is_a_no_op(self):
        fix = item(2, "Task", state="In Review", title="Fix", assigned="j")
        qa = item(3, "Task", state="To Do", title="QA", assigned="r")
        steps, _ = plan([item(1, "Bug", state="In Review", children=(2, 3))], [fix, qa])
        self.assertEqual(steps, [])

    def test_done_ticket_is_not_moved_back(self):
        steps, notes = plan([item(1, "Bug", state="Done")], [])
        self.assertEqual(steps, [])
        self.assertTrue(any("Done" in n for n in notes))

    def test_task_is_skipped(self):
        steps, notes = plan([item(1, "Task")], [])
        self.assertEqual(steps, [])

    def test_iw_split_tasks_count_and_unassigned_gets_dev(self):
        portal = item(2, "Task", state="To Do", title="Portal", project=IW)
        mobile = item(3, "Task", state="In Review", title="Mobile", project=IW, assigned="x")
        qa = item(4, "Task", state="To Do", title="QA - Retest on Dev: thing", project=IW, assigned="m")
        steps, _ = plan([item(1, "Bug", project=IW, children=(2, 3, 4))], [portal, mobile, qa])
        self.assertEqual(moves(steps), [(1, "In Review", None), (2, "In Review", "jigar@tappable.co.uk")])
        self.assertEqual(creates(steps), [])

    def test_iw_new_tasks_go_to_current_sprint_and_mark(self):
        bug = item(1, "Bug", project=IW, iteration="Inspection Worx\\Sprint 18 (19 Nov - 02 Dec)")
        steps, _ = plan([bug], [])
        self.assertEqual(creates(steps), [
            (1, "Fix", "jigar@tappable.co.uk", CUR_IW, "In Review"),
            (1, "QA", "mark@tappable.co.uk", CUR_IW, None)])

    def test_unknown_project_plans_nothing(self):
        with mock.patch("os.getcwd", return_value="/somewhere/else"):
            steps, notes = plan([item(1, "Bug", project="Other")], [])
        self.assertEqual(steps, [])
        self.assertTrue(any("no profile" in n for n in notes))


class BlockRules(unittest.TestCase):
    S3 = "ERIK\\Sprint 3 (07 Dec-11 Dec)"

    def block(self, items, related=()):
        return ado.handoff_plan(items, {r["id"]: r for r in related}, {"erik": self.S3}, target="Blocked")

    def test_erik_bug_blocked_with_blocked_fix_and_qa_to_do(self):
        steps, _ = self.block([item(1, "Bug", state="New", project="ERIK", iteration=self.S3)])
        self.assertEqual(moves(steps), [(1, "Blocked", None)])
        self.assertEqual(creates(steps), [
            (1, "Fix", "jigar@tappable.co.uk", self.S3, "Blocked"),
            (1, "QA", "mark@tappable.co.uk", self.S3, None)])

    def test_existing_fix_is_blocked_and_qa_left_alone(self):
        fix = item(2, "Task", state="In Progress", title="Fix", project="ERIK", assigned="j")
        qa = item(3, "Task", state="To Do", title="QA", project="ERIK", assigned="m")
        steps, _ = self.block([item(1, "Bug", project="ERIK", iteration=self.S3, children=(2, 3))], [fix, qa])
        self.assertEqual(moves(steps), [(1, "Blocked", None), (2, "Blocked", None)])
        self.assertEqual(creates(steps), [])

    def test_clubmatch_task_has_no_blocked_so_fix_stays_to_do(self):
        steps, notes = self.block([item(1, "Bug", iteration=f"{CM}\\Sprint 3")])
        self.assertEqual(moves(steps), [(1, "Blocked", None)])
        self.assertEqual([(c[1], c[4]) for c in creates(steps)], [("Fix", None), ("QA", None)])
        self.assertTrue(any("no Blocked state" in n for n in notes))

    def test_type_without_blocked_state_plans_nothing(self):
        steps, notes = self.block([item(1, "Product Backlog Item", iteration=f"{CM}\\Sprint 3")])
        self.assertEqual(steps, [])
        self.assertTrue(any("no Blocked state" in n for n in notes))

    def test_story_bug_is_blocked_with_no_tasks(self):
        steps, _ = self.block([item(1, "Story Bug", project="ERIK", iteration=self.S3)])
        self.assertEqual(moves(steps), [(1, "Blocked", None)])
        self.assertEqual(creates(steps), [])


class ErikHandoff(unittest.TestCase):
    S3 = "ERIK\\Sprint 3 (07 Dec-11 Dec)"

    def test_bug_in_sprint_gets_fix_for_jigar_and_qa_for_mark_in_parent_sprint(self):
        steps, _ = plan([item(1, "Bug", project="ERIK", iteration=self.S3)], [])
        self.assertEqual(moves(steps), [(1, "In Review", None)])
        self.assertEqual(creates(steps), [
            (1, "Fix", "jigar@tappable.co.uk", self.S3, "In Review"),
            (1, "QA", "mark@tappable.co.uk", self.S3, None)])

    def test_bug_outside_a_sprint_moves_state_but_creates_no_tasks(self):
        steps, notes = plan([item(1, "Bug", project="ERIK", iteration="ERIK")], [])
        self.assertEqual(moves(steps), [(1, "In Review", None)])
        self.assertEqual(creates(steps), [])
        self.assertTrue(any("not in a sprint" in n for n in notes))

    def test_bug_in_an_old_sprint_is_flagged(self):
        old = "ERIK\\Sprint 2 (30 Nov-04 Dec)"
        steps, notes = ado.handoff_plan([item(1, "Bug", project="ERIK", iteration=old)], {}, {"erik": self.S3})
        self.assertEqual(creates(steps)[0][3], old)
        self.assertTrue(any("not the current sprint" in n for n in notes))

    def test_erik_profile_from_project_and_folder(self):
        self.assertEqual(ado.profile_for(item(1, "Bug", project="ERIK")), "erik")
        for cwd in ("/Users/x/tappable-repos/erik-workspace",
                    "/Users/x/tappable-repos/erik-workspace/erik-platform/tmp/worktrees/fix/erik-platform"):
            with mock.patch("os.getcwd", return_value=cwd):
                self.assertEqual(ado.profile_for(None, None), "erik")

    def test_erik_link_uses_item_sprint(self):
        it = item(29090, "Bug", project="ERIK", iteration=self.S3)
        self.assertEqual(ado.board_link(it, "erik"),
                         "https://dev.azure.com/Tappable/ERIK/_sprints/taskboard/ERIK%20Team/ERIK/"
                         "Sprint%203%20%2807%20Dec-11%20Dec%29?workitem=29090")


class Links(unittest.TestCase):
    def setUp(self):
        ado._sprint_cache.clear()

    def test_clubmatch_uses_item_sprint(self):
        it = item(28021, "Bug", iteration=f"{CM}\\Sprint 2")
        self.assertEqual(ado.board_link(it, "clubmatch"),
                         "https://dev.azure.com/Tappable/Clubmatch/_sprints/taskboard/Clubmatch%20Team/"
                         "Clubmatch/Sprint%202?workitem=28021")

    def test_clubmatch_root_iteration_falls_back_to_edit_link(self):
        it = item(5, "Bug", iteration="Clubmatch")
        self.assertEqual(ado.board_link(it, "clubmatch"), "https://dev.azure.com/Tappable/Clubmatch/_workitems/edit/5")

    def test_iw_uses_current_sprint_with_encoded_brackets(self):
        ado._sprint_cache["inspection-worx"] = {"path": CUR_IW}
        it = item(7, "Bug", project=IW, iteration="Inspection Worx\\Sprint 12 (old)")
        link = ado.board_link(it, "inspection-worx")
        self.assertTrue(link.startswith("https://tappable.visualstudio.com/Inspection%20Worx/_sprints/taskboard/"
                                        "Inspection%20Worx%20Team/Inspection%20Worx/Sprint%2019%20%2803%20Dec"))
        self.assertTrue(link.endswith("%29?workitem=7"))
        self.assertNotIn("(", link)

    def test_profile_from_project_then_flag_then_folder(self):
        self.assertEqual(ado.profile_for(item(1, "Bug", project=IW), "clubmatch"), "inspection-worx")
        self.assertEqual(ado.profile_for(None, "clubmatch"), "clubmatch")
        with mock.patch("os.getcwd", return_value="/Users/x/tappable-repos/inspection-worx-space"):
            self.assertEqual(ado.profile_for(None, None), "inspection-worx")


class Text(unittest.TestCase):
    def test_html_to_text_lists_breaks_entities_images(self):
        h = ('<div>Hi&nbsp;Mark &amp; team</div><ul><li>one</li><li>two</li></ul>'
             '<img src="https://x/_apis/wit/attachments/0123abcd-0000-0000-0000-000000000000?fileName=a.png">')
        t = ado.html_to_text(h)
        self.assertIn("Hi Mark & team", t)
        self.assertIn("- one", t)
        self.assertIn("- two", t)
        self.assertIn("[image 0123abcd-0000-0000-0000-000000000000]", t)

    def test_text_to_html_escapes_and_builds_lists(self):
        h = ado.text_to_html("Shows <b> tags & more.\n\n1. first\n2. second\n\n- a\n- b")
        self.assertIn("&lt;b&gt;", h)
        self.assertIn("&amp;", h)
        self.assertIn("<ol><li>first</li><li>second</li></ol>", h)
        self.assertIn("<ul><li>a</li><li>b</li></ul>", h)

    def test_attachments_from_relations_fields_and_comments(self):
        g1, g2, g3 = ("11111111-1111-1111-1111-111111111111", "22222222-2222-2222-2222-222222222222",
                      "33333333-3333-3333-3333-333333333333")
        it = item(1, "Bug", fields={"System.Description": f'<img src="/_apis/wit/attachments/{g2}">'})
        it["relations"].append({"rel": "AttachedFile", "url": f"https://x/_apis/wit/attachments/{g1}",
                                "attributes": {"name": "shot.png"}})
        found = ado.attachments(it, [{"text": f'<img src="/_apis/wit/attachments/{g3}">'}, {"text": g2}])
        self.assertEqual([g for g, _ in found], [g1, g2, g3])
        self.assertEqual(found[0][1], "shot.png")


class CommentGuard(unittest.TestCase):
    def run_comment(self, text, apply):
        tmp = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False)
        tmp.write(text)
        tmp.close()
        target = item(28846, "Story Bug", project=IW)
        ado._sprint_cache["inspection-worx"] = {"path": CUR_IW}
        args = argparse.Namespace(id=28846, file=tmp.name, apply=apply, profile=None)
        out = io.StringIO()
        with mock.patch.object(ado, "batch", return_value={28846: target}), \
                mock.patch.object(ado, "comments", return_value=([], 0)), \
                mock.patch.object(ado, "invoke") as inv, redirect_stdout(out):
            try:
                ado.cmd_comment(args)
                code = 0
            except SystemExit as e:
                code = e.code
        os.unlink(tmp.name)
        return code, out.getvalue(), inv

    def test_dry_run_never_posts(self):
        code, out, inv = self.run_comment("Hi Mark, the web portal lets any Products user do this. OK?", False)
        self.assertEqual(code, 0)
        self.assertIn("DRY RUN", out)
        inv.assert_not_called()

    @unittest.skipUnless((SCRIPTS.parent.parent / "writing-standard" / "scripts" / "check_writing.py").exists(),
                         "writing-standard not installed beside this skill")
    def test_apply_refused_on_hard_finding(self):
        with mock.patch("sys.stderr", new=io.StringIO()):
            code, out, inv = self.run_comment("Hi Mark, the app lets anyone do this — OK?", True)
        self.assertEqual(code, 2)
        self.assertIn("HARD", out)
        inv.assert_not_called()


class Attach(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.png = os.path.join(self.dir.name, "shot.png")
        Path(self.png).write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 64)

    def tearDown(self):
        self.dir.cleanup()

    def run_attach(self, files, apply, before=None, after=None):
        before = before or item(5, "Bug", project=CM)
        after = after or before
        a = argparse.Namespace(id=5, files=files, apply=apply, profile=None)
        buf = io.StringIO()
        upload = mock.Mock(returncode=0, stdout='{"attached": [{"file": "shot.png", "url": "u"}], "skipped": []}',
                           stderr="")
        with mock.patch.object(ado, "batch", side_effect=[{5: before}, {5: after}]), \
                mock.patch.object(ado, "az_python", return_value="/az/python"), \
                mock.patch.object(ado.subprocess, "run", return_value=upload) as run, \
                redirect_stdout(buf):
            code = 0
            try:
                ado.cmd_attach(a)
            except SystemExit as e:
                code = e.code
        return code, buf.getvalue(), run

    def test_dry_run_uploads_nothing(self):
        code, out, run = self.run_attach([self.png], False)
        self.assertEqual(code, 0)
        self.assertIn("shot.png", out)
        self.assertIn("DRY RUN", out)
        run.assert_not_called()

    def test_apply_calls_helper_under_az_python_and_reads_back(self):
        after = item(5, "Bug", project=CM)
        after["relations"].append({"rel": "AttachedFile", "url": "https://x/_apis/wit/attachments/g",
                                   "attributes": {"name": "shot.png"}})
        code, out, run = self.run_attach([self.png], True, after=after)
        self.assertEqual(code, 0)
        args = run.call_args[0][0]
        self.assertEqual(args[0], "/az/python")
        self.assertTrue(args[2].endswith("ado_upload.py"))
        self.assertEqual(args[3:6], [ado.ORG, CM, "5"])
        self.assertEqual(args[6:], [os.path.abspath(self.png)])
        self.assertIn("read back OK", out)

    def test_missing_file_stops_before_upload(self):
        with mock.patch("sys.stderr", new=io.StringIO()):
            code, _, run = self.run_attach([os.path.join(self.dir.name, "nope.png")], True)
        self.assertNotEqual(code, 0)
        run.assert_not_called()

    def test_file_already_attached_is_flagged(self):
        before = item(5, "Bug", project=CM)
        before["relations"].append({"rel": "AttachedFile", "url": "https://x/_apis/wit/attachments/g",
                                    "attributes": {"name": "shot.png"}})
        _, out, _ = self.run_attach([self.png], False, before=before)
        self.assertIn("already attached", out)


if __name__ == "__main__":
    unittest.main()

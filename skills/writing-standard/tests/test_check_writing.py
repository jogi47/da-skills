"""Tests for the writing-standard checker and publish hook.

Run from the skill folder: python3 -m unittest discover -s tests
"""
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.dont_write_bytecode = True
import check_writing as cw  # noqa: E402

SLOP = """In today's fast-paced world, we're thrilled to announce a robust new feature. \
It's not just a booking tool, it's a game-changer — and that matters.

We delve into how the new flow helps clubs organize their programs. Here's the thing: members love it. \
Honestly, it simply works seamlessly.

Why does this matter? Because clubs can now streamline payments. Fast. Simple. The result? \
Fewer calls. Let's dive in!

This unlocks a whole new level of insight. It's worth noting the colour is gray. \
Furthermore, we utilise the dashboard to facilitate reporting. The platform plays a key role.
"""

CLEAN = """The portal now takes direct debit payments for Danish clubs. Staff choose the plan, \
set the start date and send the invitation; members confirm in the member app.

The fix does not cover bookings made before 1 December 2026. Those stay on the old price, and the \
weekly report lists them. Pages 4–6 of the guide show the new screens.
"""


def findings(text, kind="md", products=()):
    return cw.check_text(text, kind, products)


def rules_hit(found, level=None):
    return [(f[2], f[3].lower()) for f in found if level is None or f[1] == level]


class SlopIsCaught(unittest.TestCase):
    def setUp(self):
        self.found = findings(SLOP)
        self.matches = {m for _, m in rules_hit(self.found)}

    def test_hard_words_and_phrases(self):
        for word in ["in today's fast-paced world", "we're thrilled to announce", "robust", "game-changer",
                     "—", "delve", "organize", "here's the thing", "seamlessly", "streamline",
                     "let's dive in", "unlocks", "a whole new level", "it's worth noting", "gray"]:
            self.assertIn(word, self.matches, word)

    def test_shapes_and_substitutions_are_looked_at(self):
        looks = {m for _, m in rules_hit(self.found, "LOOK")}
        for phrase in ["not just", "and that matters", "why does this matter?", "fast. simple.",
                       "the result?", "furthermore,", "utilise", "facilitate", "plays a key role", "programs"]:
            self.assertTrue(any(phrase in m for m in looks), phrase)

    def test_intensifier_is_cut(self):
        self.assertIn("honestly", {m for _, m in rules_hit(self.found, "CUT")})


class UnslopRulesAreCaught(unittest.TestCase):
    def looks(self, text, kind="md"):
        return " | ".join(f"{f[2]}: {f[3].lower()}" for f in findings(text, kind) if f[1] == "LOOK")

    def test_hard_additions(self):
        for text in ["A vibrant community of clubs.", "Great question. The fix is in.",
                     "You're absolutely right, the date is wrong."]:
            self.assertTrue(any(f[1] == "HARD" for f in findings(text)), text)

    def test_look_additions(self):
        cases = {
            "The page serves as the home screen.": "serves as",
            "The release adds exports, highlighting our focus on schools.": "highlighting",
            "Experts believe the change helps.": "experts believe",
            "We wrote a script in order to save time.": "in order to",
            "The result may potentially change.": "may potentially",
            "In conclusion, the import works.": "in conclusion",
            "Let me know if you need more.": "let me know if",
            "Billing is the flywheel for growth.": "flywheel",
            "The update will enhance the report.": "enhance",
            "Upload → check → review.": "→",
            "The audit’s owner signs it.": "’",
            "She said “yes”.": "“",
        }
        for text, expected in cases.items():
            self.assertIn(expected, self.looks(text), text)

    def test_title_case_heading_is_looked_at(self):
        self.assertIn("sentence case", self.looks("## How The Import Works\n\nText.\n"))
        self.assertNotIn("sentence case", self.looks("## How the import works\n\nText.\n"))
        self.assertNotIn("sentence case", self.looks("## Veridate and Clubmatch\n\nText.\n"))


class CleanTextPasses(unittest.TestCase):
    def test_no_findings(self):
        self.assertEqual(findings(CLEAN), [])

    def test_en_dash_in_range_is_fine_but_not_as_a_dash(self):
        self.assertEqual(findings("Pages 4–6."), [])
        self.assertEqual(findings("It works – mostly.")[0][1], "HARD")

    def test_markdown_table_separator_is_not_a_dash(self):
        self.assertEqual(findings("| Name | Type |\n| --- | :---: |\n| id | uuid |\n"), [])
        self.assertEqual(findings("|---|---|\n"), [])

    def test_uk_ize_exceptions(self):
        self.assertEqual(findings("Resize the image to win a prize, then seize the day."), [])


class HtmlHandling(unittest.TestCase):
    def test_code_and_script_are_skipped(self):
        page = "<p>Use <code>colorize()</code></p><script>var robust = 1;</script><pre>leverage</pre>"
        self.assertEqual(findings(page, "html"), [])

    def test_entities_and_attributes_are_read(self):
        found = findings('<p>One &mdash; two</p><img alt="A seamless flow">', "html")
        self.assertEqual({f[3] for f in found}, {"—", "seamless"})

    def test_allowances(self):
        page = "<!-- writing-ok: unlock --><p>Tap Unlock to open the court gate.</p>"
        self.assertEqual(findings(page, "html"), [])
        page = '<p><span data-writing-ok>Leverage</span> is the button label.</p>'
        self.assertEqual(findings(page, "html"), [])


class Products(unittest.TestCase):
    def test_veridate_rule_applies_when_mentioned(self):
        self.assertEqual(findings("Veridate: open the app.")[0][1], "HARD")
        self.assertEqual(findings("Open the app."), [])
        self.assertEqual(findings("Open the app.", products=("veridate",))[0][1], "HARD")

    def test_clubmatch_rule(self):
        found = findings("In Clubmatch, open the admin portal.")
        self.assertEqual([(f[1], f[3]) for f in found], [("LOOK", "admin portal")])


class Layout(unittest.TestCase):
    def test_bullet_heavy_short_note(self):
        md = "# A\n\n## B\n\n## C\n\n" + "\n".join(f"- item {i}" for i in range(10))
        rules = " ".join(f[2] for f in findings(md))
        self.assertIn("list items", rules)
        self.assertIn("headings", rules)


class CommandLine(unittest.TestCase):
    def run_cli(self, *args, stdin=""):
        return subprocess.run([sys.executable, str(SCRIPTS / "check_writing.py"), *args],
                              input=stdin, capture_output=True, text=True)

    def test_stdin_and_exit_codes(self):
        self.assertEqual(self.run_cli("-", stdin=CLEAN).returncode, 0)
        bad = self.run_cli("-", stdin="This is robust.")
        self.assertEqual(bad.returncode, 1)
        self.assertIn("banned word", bad.stdout)

    def test_format_flag(self):
        out = self.run_cli("--format", "html", "-", stdin="<p>One &mdash; two</p>")
        self.assertEqual(out.returncode, 1)

    def test_unreadable_file(self):
        self.assertEqual(self.run_cli("/no/such/file.md").returncode, 2)


class PublishHook(unittest.TestCase):
    def run_hook(self, event):
        return subprocess.run([sys.executable, str(SCRIPTS / "publish_hook.py")],
                              input=json.dumps(event), capture_output=True, text=True)

    def test_blocks_artifact_with_hard_finding(self):
        r = self.run_hook({"tool_name": "mcp__claude-artifacts__publish_version",
                           "tool_input": {"content": "<!DOCTYPE html><p>A robust page — done.</p>"}})
        self.assertEqual(r.returncode, 2)
        self.assertIn("robust", r.stderr)

    def test_allows_clean_artifact(self):
        r = self.run_hook({"tool_name": "mcp__claude-artifacts__publish_version",
                           "tool_input": {"content": "<!DOCTYPE html><p>" + CLEAN + "</p>"}})
        self.assertEqual(r.returncode, 0)

    def test_edit_version_checks_new_text_only(self):
        event = {"tool_name": "mcp__claude-artifacts__edit_version",
                 "tool_input": {"edits": [{"old_text": "robust", "new_text": "<p>reliable</p>"}]}}
        self.assertEqual(self.run_hook(event).returncode, 0)
        event["tool_input"]["edits"][0]["new_text"] = "<p>seamless</p>"
        self.assertEqual(self.run_hook(event).returncode, 2)

    def test_edit_to_css_is_ignored(self):
        event = {"tool_name": "mcp__claude-artifacts__edit_version",
                 "tool_input": {"path": "site.css", "edits": [{"old_text": "a", "new_text": "/* robust */"}]}}
        self.assertEqual(self.run_hook(event).returncode, 0)

    def test_publish_files_and_client_page(self):
        with tempfile.TemporaryDirectory() as d:
            page = Path(d) / "page.html"
            page.write_text("<p>We leverage data.</p>", encoding="utf-8")
            r = self.run_hook({"tool_name": "mcp__claude-artifacts__publish_files",
                               "tool_input": {"files": [{"as": "index.html", "path": str(page)}]}})
            self.assertEqual(r.returncode, 2)
            r = self.run_hook({"tool_name": "Bash", "cwd": d,
                               "tool_input": {"command": "cd x && scripts/client-page.sh publish page.html"}})
            self.assertEqual(r.returncode, 2)
            r = self.run_hook({"tool_name": "Bash", "cwd": d, "tool_input": {"command": "ls page.html"}})
            self.assertEqual(r.returncode, 0)

    def test_fails_open_on_bad_input(self):
        r = subprocess.run([sys.executable, str(SCRIPTS / "publish_hook.py")],
                           input="not json", capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "worklist.py"

NINE = "| ID | Sev | Area | Repo | Finding | Fix wanted | Status | Checked | Source |\n|---|---|---|---|---|---|---|---|---|\n"
SIX = "| ID | Severity | Area | Finding | Fix | Status |\n| --- | --- | --- | --- | --- | --- |\n"


def run(*args):
    r = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


class QueueTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self.tmp.name)
        self.issues = self.ws / "docs" / "issues-info-docs"
        self.issues.mkdir(parents=True)
        (self.ws / "docs" / "traps").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def backlog(self, name, header, *rows):
        (self.issues / name).write_text("# B\n\n" + header + "".join(r + "\n" for r in rows), encoding="utf-8")

    def register(self, *traps):
        (self.ws / "docs" / "traps" / "register.json").write_text(json.dumps({"traps": list(traps)}))

    def ids(self):
        return [i["id"] for i in run("queue", str(self.ws))["queue"]]

    def test_tiers_run_security_tooling_high_product_traps_then_the_rest(self):
        self.backlog("security-issues-backlog.md", NINE, "| SEC-001 | Low | a | api | f | x | Open | c | s |")
        self.backlog("tooling-issues-backlog.md", NINE, "| TL-002 | Low | a | api | f | x | Open | c | s |")
        self.backlog("functional-issues-backlog.md", NINE,
                     "| FN-003 | High | a | api | f | x | Open | c | s |",
                     "| FN-004 | Medium | a | api | f | x | Open | c | s |")
        self.register({"id": "TRAP-A", "severity": "high", "status": "open", "summary": "s", "repo": "api"})
        self.assertEqual(self.ids(), ["SEC-001", "TL-002", "FN-003", "TRAP-A", "FN-004"])

    def test_severity_then_id_order_inside_a_tier(self):
        self.backlog("tooling-issues-backlog.md", NINE,
                     "| TL-001 | Low | a | api | f | x | Open | c | s |",
                     "| TL-003 | High | a | api | f | x | Open | c | s |",
                     "| TL-002 | **High** | a | api | f | x | Partly: half done | c | s |")
        self.assertEqual(self.ids(), ["TL-002", "TL-003", "TL-001"])

    def test_blocked_parked_planned_and_fixed_items_are_left_out_and_unchecked_listed_apart(self):
        self.backlog("functional-issues-backlog.md", NINE,
                     "| FN-001 | High | a | api | f | x | Blocked: needs a decision | c | s |",
                     "| FN-002 | High | a | api | f | x | Parked (plan x) | c | s |",
                     "| FN-003 | High | a | api | f | x | Unchecked | c | s |")
        self.register({"id": "T1", "severity": "high", "status": "planned"},
                      {"id": "T2", "severity": "high", "status": "fixed"},
                      {"id": "T3", "severity": "low", "status": "accepted"})
        out = run("queue", str(self.ws))
        self.assertEqual(out["queue"], [])
        self.assertEqual([i["id"] for i in out["unchecked"]], ["FN-003"])
        self.assertEqual(sorted(i["id"] for i in out["skipped"]), ["FN-001", "FN-002"])

    def test_a_six_column_backlog_parses_and_a_high_access_row_counts_as_security(self):
        self.backlog("functional-issues-backlog.md", SIX,
                     "| FN-001 | High | Trust dashboard | Another school's audits are reachable from a trust link. | x | Open |",
                     "| FN-002 | High | PDF report | Line height is doubled. | x | Open |")
        self.backlog("tooling-issues-backlog.md", SIX, "| TL-001 | Low | Seed | No seed module. | x | Open |")
        self.assertEqual(self.ids(), ["FN-001", "TL-001", "FN-002"])

    def test_security_words_count_only_where_the_project_keeps_no_security_backlog(self):
        self.backlog("security-issues-backlog.md", NINE, "| SEC-001 | Low | a | api | f | x | Blocked: x | c | s |")
        self.backlog("functional-issues-backlog.md", NINE,
                     "| FN-001 | High | Membership | api | A member loses access to the door after a switch. | x | Open | c | s |")
        self.backlog("tooling-issues-backlog.md", NINE, "| TL-001 | Low | a | api | f | x | Open | c | s |")
        self.assertEqual(self.ids(), ["TL-001", "FN-001"])

    def test_a_missing_scenario_routes_to_the_tools_even_when_the_finding_mentions_the_map(self):
        self.backlog("tooling-issues-backlog.md", NINE,
                     "| TL-001 | High | Sign-in | api | No kept scenario calls the routes, and the feature map entry's step is unseen. | x | Open | c | s |",
                     "| TL-002 | Low | Feature map | workspace | The entry says the old label. | x | Open | c | s |")
        routes = {i["id"]: i["route"] for i in run("queue", str(self.ws))["queue"]}
        self.assertEqual(routes, {"TL-001": "maintain-cli-tools", "TL-002": "feature-map"})

    def bug_hunt_run(self, topic):
        run = self.ws / "tmp" / "keep" / "bug-hunt" / topic
        (run / "shots").mkdir(parents=True)
        (run / "bugs.json").write_text(json.dumps({"bugs": [
            {"id": "BUG-001", "steps": ["a"], "expected": "x", "actual": "y",
             "screenshots": [{"file": "shots/one.jpg", "caption": "c1"}]},
            {"id": "BUG-002", "steps": ["Sign in as Tom", "Press Download"], "expected": "the file",
             "actual": "404", "role": "section user",
             "screenshots": [{"file": "shots/two.jpg", "caption": "Tom sees an error"}]},
        ]}))
        return run

    def test_a_row_from_a_bug_hunt_carries_the_bug_record_and_screenshots(self):
        folder = self.bug_hunt_run("dec")
        self.backlog("functional-issues-backlog.md", SIX,
                     "| FN-001 | High | Library | The download fails. (bug-hunt:dec#BUG-002) | x | Open |")
        self.backlog("ux-issues-backlog.md", NINE,
                     "| UX-001 | Low | a | web | f | x | Open | c | bug-hunt:dec#BUG-001,BUG-002 |")
        items = {i["id"]: i for i in run("queue", str(self.ws))["queue"]}
        ev = items["FN-001"]["evidence"]
        self.assertEqual(ev["run"], str(folder.resolve()))
        self.assertEqual(ev["report"], f"{folder.resolve()}/bug-report.html#BUG-002")
        self.assertEqual([b["id"] for b in ev["bugs"]], ["BUG-002"])
        self.assertEqual(ev["bugs"][0]["steps"], ["Sign in as Tom", "Press Download"])
        self.assertEqual(ev["bugs"][0]["screenshots"],
                         [{"file": f"{folder.resolve()}/shots/two.jpg", "caption": "Tom sees an error"}])
        self.assertEqual([b["id"] for b in items["UX-001"]["evidence"]["bugs"]], ["BUG-001", "BUG-002"])

    def test_a_missing_run_gives_a_note_and_rows_without_a_run_have_no_evidence(self):
        self.backlog("functional-issues-backlog.md", SIX,
                     "| FN-001 | High | a | f (bug-hunt:gone#BUG-001) | x | Open |",
                     "| FN-002 | High | a | f | x | Open |")
        items = {i["id"]: i for i in run("queue", str(self.ws))["queue"]}
        self.assertIn("not found", items["FN-001"]["evidence"]["missing"])
        self.assertNotIn("evidence", items["FN-002"])

    def test_environment_rows_are_listed_for_a_person_not_queued(self):
        self.backlog("environment-issues-backlog.md", NINE, "| ENV-001 | High | a | none | f | x | Open | c | s |")
        out = run("queue", str(self.ws))
        self.assertEqual(out["queue"], [])
        self.assertEqual([i["id"] for i in out["for_a_person"]], ["ENV-001"])

    def test_route_hints(self):
        self.backlog("tooling-issues-backlog.md", NINE,
                     "| TL-001 | High | Seed data | api | No seed module makes a cancelled audit. | x | Open | c | s |",
                     "| TL-002 | High | Feature map | workspace | The entry is stale. | x | Open | c | s |",
                     "| TL-003 | High | agent-dev | agent-dev | No project file. | x | Open | c | s |",
                     "| TL-004 | High | Run skill | workspace | The skill names a port that is gone. | x | Open | c | s |")
        self.backlog("functional-issues-backlog.md", NINE, "| FN-001 | High | a | api | f | x | Open | c | s |")
        self.register({"id": "T1", "severity": "high", "status": "open"})
        routes = {i["id"]: i["route"] for i in run("queue", str(self.ws))["queue"]}
        self.assertEqual(routes, {"TL-001": "maintain-cli-tools", "TL-002": "feature-map",
                                  "TL-003": "agent-dev", "TL-004": "maintain-verification-skill-advanced",
                                  "FN-001": "product-fix", "T1": "trap-hunt"})

    def test_claim_marks_a_trap_planned_and_release_puts_it_back(self):
        self.register({"id": "T1", "severity": "high", "status": "open"}, {"id": "T2", "severity": "low", "status": "open"})
        run("claim", str(self.ws), "T1")
        self.assertEqual(self.ids(), ["T2"])
        run("claim", str(self.ws), "T1", "--release")
        self.assertEqual(self.ids(), ["T1", "T2"])

    def test_claim_changes_only_the_status_text_of_that_trap(self):
        text = ('{"traps": [\n  {"id": "T1", "status": "open", "severity": "high"},\n'
                '  {"id": "T2",   "status": "open",\n   "severity": "low"}\n]}')
        path = self.ws / "docs" / "traps" / "register.json"
        path.write_text(text)
        run("claim", str(self.ws), "T2")
        self.assertEqual(path.read_text(), text.replace('"T2",   "status": "open"', '"T2",   "status": "planned"'))

    def test_claim_refuses_a_trap_that_is_not_open(self):
        self.register({"id": "T1", "severity": "high", "status": "planned"})
        r = subprocess.run([sys.executable, str(SCRIPT), "claim", str(self.ws), "T1"], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("not open", r.stderr)


if __name__ == "__main__":
    unittest.main()

"""Tests for test_audit.py. Run: python3 -m unittest discover -s <skill>/scripts -p 'test_*.py'"""
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_audit as ta  # noqa: E402

FIXTURES = {
    "web/src/__tests__/price.test.ts": """
        import { price } from '../price'
        describe('price', () => {
          it('adds VAT', () => { expect(price(100)).toBe(120) })
          it.each([[1, 1.2]])('scales %s', (a, b) => { expect(price(a)).toBe(b) })
          test.skip('later', () => {})
          it('is defined', () => { expect(price).toBeDefined() })
          it('uses now', () => { expect(new Date().getFullYear()).toBe(2026) })
        })
    """,
    "web/src/__tests__/helpers.js": "export const x = 1\n",
    "web/e2e/login.spec.ts": "test('logs in', async () => { expect(1).toBe(1) })\n",
    "api/Api.Tests/InvoiceTests.cs": """
        public class InvoiceTests {
            [Fact]
            public void Totals_add_up() { Assert.Equal(3, 1 + 2); }

            [Theory]
            [InlineData(1)]
            [InlineData(2)]
            public void Positive(int n) { Assert.True(n > 0); }

            [TestCase(1)]
            [TestCase(2)]
            public void NUnitCases(int n) { Assert.NotNull(n); }

            [Fact(Skip = "flaky")]
            public void Later() { Thread.Sleep(100); Assert.Equal(DateTime.Now.Year, 2026); }
        }
    """,
    "api/Api/Invoice.cs": "public class Invoice { public int Total => 3; }\n",
    "py/tests/test_calc.py": """
        def test_add():
            assert add(1, 2) == 3

        async def test_async():
            assert await thing()
    """,
    "app/test/cart_test.dart": """
        void main() {
          test('empty cart', () { expect(Cart().total, 0); });
          testWidgets('shows total', (t) async { expect(find.text('0'), findsOneWidget); });
          blocTest<CartCubit, int>('adds', build: () => CartCubit());
        }
    """,
    "go/calc_test.go": """
        func TestAdd(t *testing.T) {
            t.Run("small", func(t *testing.T) {})
            t.Run("large", func(t *testing.T) {})
        }
    """,
}


def make_project(root: Path):
    for rel, body in FIXTURES.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(textwrap.dedent(body).lstrip())
    (root / "web" / "package.json").write_text(json.dumps({"devDependencies": {"jest": "29"}}))


class CountTests(unittest.TestCase):
    def test_counts_each_language_as_definitions(self):
        cases = {
            "js": (FIXTURES["web/src/__tests__/price.test.ts"], 5),
            "csharp": (FIXTURES["api/Api.Tests/InvoiceTests.cs"], 4),
            "python": (FIXTURES["py/tests/test_calc.py"], 2),
            "dart": (FIXTURES["app/test/cart_test.dart"], 3),
            "go": (FIXTURES["go/calc_test.go"], 3),
        }
        for lang, (src, expected) in cases.items():
            with self.subTest(lang=lang):
                self.assertEqual(ta.count_tests(lang, textwrap.dedent(src))[0], expected)

    def test_csharp_titles_are_method_names(self):
        _, titles = ta.count_tests("csharp", textwrap.dedent(FIXTURES["api/Api.Tests/InvoiceTests.cs"]))
        self.assertEqual(titles, ["Totals_add_up", "Positive", "NUnitCases", "Later"])

    def test_production_csharp_is_not_a_test_file(self):
        self.assertIsNone(ta.lang_of("Api/Invoice.cs", FIXTURES["api/Api/Invoice.cs"]))


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "proj"
        self.out = Path(self.tmp.name) / "out"
        make_project(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cmd(self, *args):
        return subprocess.run([sys.executable, str(HERE / "test_audit.py"), *args, "--root", str(self.root), "--out", str(self.out)],
                              capture_output=True, text=True, check=True).stdout

    def test_inventory_separates_unit_from_e2e_and_skips_helpers(self):
        self.run_cmd("inventory")
        inv = json.loads((self.out / "inventory.json").read_text())
        files = {f["file"] for r in inv["repos"] for f in r["files"]}
        self.assertIn("web/src/__tests__/price.test.ts", files)
        self.assertNotIn("web/src/__tests__/helpers.js", files)
        self.assertNotIn("web/e2e/login.spec.ts", files)
        self.assertEqual(inv["repos"][0]["integration_files"], 1)
        self.assertEqual(inv["repos"][0]["unit_tests"], 5 + 4 + 2 + 3 + 3)

    def test_scan_flags_skip_clock_sleep_and_loose_assertions(self):
        self.run_cmd("inventory")
        self.run_cmd("scan")
        import csv
        rows = {r["file"]: r for r in csv.DictReader(open(self.out / "signals.tsv"), delimiter="\t")}
        cs = rows["api/Api.Tests/InvoiceTests.cs"]
        self.assertEqual((cs["skipped"], cs["real_sleep"], cs["real_clock"]), ("1", "1", "1"))
        js = rows["web/src/__tests__/price.test.ts"]
        self.assertEqual((js["skipped"], js["loose_assert"], js["real_clock"]), ("1", "1", "1"))

    def test_slices_write_a_brief_with_no_unfilled_placeholders(self):
        self.run_cmd("inventory")
        self.run_cmd("scan")
        self.run_cmd("slices")
        briefs = list((self.out / "briefs").glob("*.md"))
        self.assertTrue(briefs)
        import re
        for b in briefs:
            self.assertEqual(re.findall(r"\{[A-Z_]+\}", b.read_text()), [], b.name)

    def test_compare_separates_flipped_always_failing_and_failing_todo(self):
        runs = self.out / "runs"
        runs.mkdir(parents=True)
        def junit(flip_status):
            return (f"<testsuites><testsuite>"
                    f"<testcase classname='a' name='stable'/>"
                    f"<testcase classname='a' name='broken'><failure/></testcase>"
                    f"<testcase classname='a' name='todo'><skipped message='TODO'/><failure/></testcase>"
                    f"<testcase classname='a' name='flaky'>{'<failure/>' if flip_status else ''}</testcase>"
                    f"</testsuite></testsuites>")
        (runs / "api-1.xml").write_text(junit(False))
        (runs / "api-2.xml").write_text(junit(True))
        trx = ("<TestRun xmlns='http://microsoft.com/schemas/VisualStudio/TeamTest/2010'><Results>"
               "<UnitTestResult testName='T1' outcome='Passed'/><UnitTestResult testName='T2' outcome='{o}'/>"
               "</Results></TestRun>")
        (runs / "dotnet-1.trx").write_text(trx.format(o="Passed"))
        (runs / "dotnet-2.trx").write_text(trx.format(o="Failed"))
        self.run_cmd("compare")
        s = json.loads((self.out / "runs.json").read_text())
        self.assertEqual(s["api"]["always_fail"], ["a::broken"])
        self.assertEqual(s["api"]["failing_todo"], ["a::todo"])
        self.assertEqual([k for k, _ in s["api"]["flipped"]], ["a::flaky"])
        self.assertEqual([k for k, _ in s["dotnet"]["flipped"]], ["T2"])

    def test_compare_lists_inventoried_files_that_no_run_executed(self):
        # A test file the runner's include pattern misses never runs, yet looks like a test.
        self.run_cmd("inventory")
        runs = self.out / "runs"
        runs.mkdir(parents=True, exist_ok=True)
        ran = str(self.root / "web/src/__tests__/price.test.ts")
        body = {"testResults": [{"name": ran, "assertionResults": [{"fullName": "price adds VAT", "status": "passed"}]}]}
        for i in (1, 2):
            (runs / f"proj-{i}.json").write_text(json.dumps(body))
        (self.root / "web/src/__tests__/never.test.ts").write_text("it('x', () => { expect(1).toBe(1) })\n")
        self.run_cmd("inventory")
        self.run_cmd("compare")
        s = json.loads((self.out / "runs.json").read_text())
        self.assertEqual(s["proj"]["never_ran"], ["web/src/__tests__/never.test.ts"])

    def test_scan_flags_tests_skipped_only_in_some_environments(self):
        (self.root / "web/src/__tests__/ci.test.ts").write_text(
            "it.runIf(!process.env.CI)('local only', () => { expect(1).toBe(1) })\n")
        self.run_cmd("inventory")
        self.run_cmd("scan")
        import csv
        rows = {r["file"]: r for r in csv.DictReader(open(self.out / "signals.tsv"), delimiter="\t")}
        self.assertEqual(rows["web/src/__tests__/ci.test.ts"]["conditional_skip"], "1")


    def test_scan_scores_property_leads_but_not_ui_or_existing_property_files(self):
        (self.root / "web/src/__tests__/discount.test.ts").write_text(
            "it.each([[100, 90], [0, 0]])('applies 10%% to %s', (a, b) => { expect(discount(a)).toBe(b) })\n"
            "for (const [input, want] of cases) { it('case', () => { expect(f(input)).toBe(want) }) }\n")
        (self.root / "web/src/__tests__/Card.test.tsx").write_text(
            "it.each([['a'], ['b']])('shows %s', (x) => { render(<Card name={x} />); expect(screen.getByText(x)).toBeTruthy() })\n")
        (self.root / "web/src/__tests__/prop.test.ts").write_text(
            "import fc from 'fast-check'\n"
            "it.each([[1]])('x', () => { fc.assert(fc.property(fc.integer(), (n) => discount(n) <= n)) })\n")
        (self.root / "web/src/__tests__/wiring.test.ts").write_text(
            "it.each([[1], [2]])('saves %s', (x) => { save(x); expect(repo.save).toHaveBeenCalledWith(x) })\n"
            "for (const [input] of cases) { it('calls', () => { run(input); expect(svc.call).toHaveBeenCalled();"
            " expect(log.write).toHaveBeenCalled(); expect(svc.call.mock.calls).toEqual([]) }) }\n")
        self.run_cmd("inventory")
        out = self.run_cmd("scan")
        import csv
        rows = {r["file"]: r for r in csv.DictReader(open(self.out / "signals.tsv"), delimiter="\t")}
        logic, ui, prop = (rows[f"web/src/__tests__/{n}"] for n in ("discount.test.ts", "Card.test.tsx", "prop.test.ts"))
        wiring = rows["web/src/__tests__/wiring.test.ts"]
        self.assertGreater(int(wiring["mock_interaction"]), 0)
        self.assertLess(int(wiring["pbt_lead"]), int(logic["pbt_lead"]))
        self.assertEqual(logic["example_table"], "2")
        self.assertGreater(int(logic["pbt_lead"]), 0)
        self.assertEqual((ui["ui"], ui["pbt_lead"]), ("1", "0"))
        self.assertEqual((prop["property_test"] != "0", prop["pbt_lead"]), (True, "0"))
        self.assertIn("discount.test.ts", out.split("Strongest property-test leads")[1])
        self.assertIn("Files that already use a property-test library: 1", out)

    def test_slices_brief_lists_property_leads(self):
        (self.root / "web/src/__tests__/discount.test.ts").write_text(
            "it.each([[100, 90]])('applies %s', (a, b) => { expect(discount(a)).toBe(b) })\n")
        self.run_cmd("inventory")
        self.run_cmd("scan")
        self.run_cmd("slices")
        brief = next((self.out / "briefs").glob("*.md")).read_text()
        self.assertIn("web/src/__tests__/discount.test.ts (lead", brief.split("property-test leads")[-1])
        self.assertIn("pbt_replace\tpbt_props", brief)

    def test_aggregate_reports_property_candidates_and_flags_bad_counts(self):
        rev = self.out / "reviews"
        rev.mkdir(parents=True)
        header = ("file\ttests\tgood\tweak\timpl_pinned\tunnecessary\tduplicate\tflaky_risk\tskipped\t"
                  "pbt_replace\tpbt_props\taction\tread\tnote\n")
        (rev / "api.tsv").write_text(header
                                     + "discount.test.js\t20\t18\t2\t0\t0\t0\t0\t0\t14\t2\tFIX\tfull\tPBT invariant: price within 0..full\n"
                                     + "rank.test.js\t5\t5\t0\t0\t0\t0\t0\t0\t9\t1\tKEEP\tfull\ttoo many\n"
                                     + "dates.test.js\t6\t6\t0\t0\t0\t0\t0\t0\t3\t0\tKEEP\tfull\tno property\n")
        out = self.run_cmd("aggregate")
        self.assertIn("| api | 3 | 26 | 3 | -23 |", out)
        self.assertIn("| 14 | 2 | api | `discount.test.js` | PBT invariant: price within 0..full |", out)
        self.assertIn("pbt_replace 9 > tests 5", out)
        self.assertIn("pbt_replace 3 with no property proposed", out)

    def test_aggregate_totals_and_flags_rows_that_do_not_add_up(self):
        rev = self.out / "reviews"
        rev.mkdir(parents=True)
        header = "file\ttests\tgood\tweak\timpl_pinned\tunnecessary\tduplicate\tflaky_risk\tskipped\taction\tread\tnote\n"
        (rev / "web.tsv").write_text(header + "a.test.ts\t4\t2\t1\t0\t1\t0\t0\t0\tFIX\tfull\tloose\n"
                                     + "b.test.ts\t3\t1\t0\t0\t0\t0\t0\t0\tKEEP\tscan\tbad sum\n")
        out = self.run_cmd("aggregate")
        self.assertIn("| web | 2 | 7 | 3 | 1 | 0 | 1 | 0 | 0 |", out)
        self.assertIn("categories sum 1 != tests 3", out)
        self.assertIn("3 tests (43%) were judged from titles and signals only", out)


class GitAwareDiscovery(unittest.TestCase):
    """Worktrees and git-ignored copies inside a repo must not be counted again."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "mono"
        self.out = Path(self.tmp.name) / "out"
        files = {
            "pnpm-workspace.yaml": "packages:\n  - apps/*\n  - 'packages/*'\n",
            "package.json": json.dumps({"name": "mono", "scripts": {"test:scripts": "node --test scripts/*.test.mjs"}}),
            "apps/api/package.json": json.dumps({"name": "@m/api", "scripts": {"test": "vitest run"}, "devDependencies": {"vitest": "4"}}),
            "apps/api/src/a.spec.ts": "it('a', () => { expect(1).toBe(1) })\n",
            "packages/shared/package.json": json.dumps({"name": "@m/shared", "devDependencies": {"vitest": "4"}}),
            "packages/shared/src/b.test.ts": "it('b', () => { expect(1).toBe(1) })\nit('c', () => { expect(1).toBe(1) })\n",
            "scripts/x.test.mjs": "test('x', () => { assert.equal(1, 1) })\n",
            ".gitignore": ".claude/\nignored/\n",
            ".claude/worktrees/w1/apps/api/src/a.spec.ts": "it('a', () => { expect(1).toBe(1) })\n",
            "ignored/old.test.ts": "it('old', () => { expect(1).toBe(1) })\n",
            "node_modules/pkg/Thing.csproj": "<Project/>\n",
        }
        for rel, body in files.items():
            p = self.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(body)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)

    def tearDown(self):
        self.tmp.cleanup()

    def test_one_row_per_workspace_and_ignored_copies_skipped(self):
        subprocess.run([sys.executable, str(HERE / "test_audit.py"), "inventory", "--root", str(self.root), "--out", str(self.out)],
                       capture_output=True, text=True, check=True)
        inv = json.loads((self.out / "inventory.json").read_text())
        got = {r["repo"]: (r["unit_files"], r["unit_tests"], r["stack"]) for r in inv["repos"] if r["unit_files"]}
        self.assertEqual(got, {
            "apps/api": (1, 1, ["vitest"]),
            "packages/shared": (1, 2, ["vitest"]),
            ".": (1, 1, ["node:test"]),
        })


if __name__ == "__main__":
    unittest.main()

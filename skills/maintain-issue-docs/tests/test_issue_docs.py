"""Tests for scripts/issue_docs.py. Run from the skill folder: python3 -m unittest discover -s tests"""
import io
import os
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import issue_docs as idoc  # noqa: E402

HEAD = '| ID | Sev | Area | Repo | Finding | Fix wanted | Status | Checked | Source |\n|---|---|---|---|---|---|---|---|---|\n'
FM = '---\nstatus: open\nupdated: 2026-12-10\nevidence: "x"\n---\n# Functional issues backlog\n\n'


def row(rid, status='Open', sev='High', finding='Wrong total'):
    return f'| {rid} | {sev} | Bookings | backend | {finding} | Fix it | {status} | dev `abc` | session |\n'


def git(cwd, *args):
    subprocess.run(['git', '-C', str(cwd), *args], check=True, capture_output=True, text=True)


class Folder:
    def __init__(self, rows, readme_lists=True):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.path = self.root / 'docs' / 'issues-info-docs'
        self.path.mkdir(parents=True)
        git(self.root, 'init', '-q', '-b', 'main')
        git(self.root, 'config', 'user.email', 't@example.com')
        git(self.root, 'config', 'user.name', 't')
        listed = 'functional-issues-backlog.md' if readme_lists else ''
        (self.path / 'README.md').write_text(f'---\nupdated: 2026-12-01\nswept: 2026-12-01\n---\n{listed}\n')
        self.write(rows)
        self.commit()

    def write(self, rows):
        (self.path / 'functional-issues-backlog.md').write_text(FM + HEAD + ''.join(rows))

    def commit(self):
        git(self.root, 'add', '-A')
        git(self.root, 'commit', '-qm', 'x')

    def lint(self):
        return [p['problem'] for p in idoc.lint(str(self.path))]

    def close(self):
        self._tmp.cleanup()


class LintTests(unittest.TestCase):
    def tearDown(self):
        self.f.close()

    def test_clean_backlog_passes(self):
        self.f = Folder([row('FN-001'), row('FN-002', 'Blocked (client)')])
        self.assertEqual(self.f.lint(), [])

    def test_done_row_is_refused(self):
        self.f = Folder([row('FN-001', 'Fixed in PR 12')])
        self.assertTrue(any('delete the row' in p for p in self.f.lint()))

    def test_unknown_status_and_severity(self):
        self.f = Folder([row('FN-001', 'Maybe', 'Urgent')])
        problems = ' '.join(self.f.lint())
        self.assertIn('status', problems)
        self.assertIn('severity', problems)

    def test_tmp_path_is_refused_but_archive_is_fine(self):
        self.f = Folder([row('FN-001', finding='see tmp/keep/bug-hunt/x/bugs.json'),
                         row('FN-002', finding='see archive/2026-12-01-hunt/report.md')])
        problems = self.f.lint()
        self.assertEqual(len(problems), 1)
        self.assertIn('FN-001', problems[0])

    def test_wrong_prefix_duplicate_and_unescaped_pipe(self):
        self.f = Folder([row('FN-001'), row('UX-002'), row('FN-001', finding='a | b')])
        problems = ' '.join(self.f.lint())
        self.assertIn('UX-002 filed in a FN- backlog', problems)
        self.assertIn('FN-001 also at', problems)
        self.assertIn('cells', problems)

    def test_escaped_pipe_is_one_cell(self):
        self.f = Folder([row('FN-001', finding='a \\| b')])
        self.assertEqual(self.f.lint(), [])

    def test_backlog_missing_from_readme(self):
        self.f = Folder([row('FN-001')], readme_lists=False)
        self.assertTrue(any('README' in p for p in self.f.lint()))

    def test_reused_id_is_refused(self):
        self.f = Folder([row('FN-001'), row('FN-002')])
        self.f.write([row('FN-001')])
        self.f.commit()
        self.f.write([row('FN-001'), row('FN-002', finding='a different issue')])
        self.assertTrue(any('FN-002 was used before' in p for p in self.f.lint()))

    def test_skipped_number_is_flagged(self):
        self.f = Folder([row('FN-001')])
        self.f.write([row('FN-001'), row('FN-005')])
        self.assertTrue(any('skips numbers' in p for p in self.f.lint()))


class NextIdTests(unittest.TestCase):
    def test_counts_deleted_rows(self):
        f = Folder([row('FN-001'), row('FN-002'), row('FN-003')])
        try:
            f.write([row('FN-001')])
            f.commit()
            self.assertEqual(idoc.next_id(str(f.path), 'FN'), 'FN-004')
            self.assertEqual(idoc.next_id(str(f.path), 'UX'), 'UX-001')
        finally:
            f.close()


class StatsTests(unittest.TestCase):
    def test_counts(self):
        f = Folder([row('FN-001'), row('FN-002', 'Parked', 'Low')])
        try:
            st = idoc.stats(str(f.path))
            self.assertEqual(st['total'], 2)
            x = st['files']['functional-issues-backlog.md']
            self.assertEqual(x['severity'], {'High': 1, 'Low': 1})
            self.assertEqual(x['status'], {'Open': 1, 'Parked': 1})
        finally:
            f.close()


class ScanTests(unittest.TestCase):
    def test_finds_sources_since_last_sweep(self):
        f = Folder([row('FN-001')])
        try:
            r = f.root
            hunt = r / 'tmp' / 'keep' / 'bug-hunt' / 'dec' / 'bugs.json'
            hunt.parent.mkdir(parents=True)
            hunt.write_text('{"bugs": [{"id": 1}, {"id": 2}]}')
            review = r / 'tmp' / 'tasks' / 'x' / 'review-123.md'
            review.parent.mkdir(parents=True)
            review.write_text('A bug: the total is wrong.\nAll good here.\n')
            old = r / 'tmp' / 'tasks' / 'y' / 'notes.md'
            old.parent.mkdir(parents=True)
            old.write_text('broken thing\n')
            past = time.mktime((2026, 11, 1, 0, 0, 0, 0, 0, -1))
            os.utime(old, (past, past))
            (f.path / 'security-review.md').write_text('finding\n')
            plan = r / 'docs' / 'implementation-plans' / 'p.md'
            plan.parent.mkdir(parents=True)
            plan.write_text('## Open questions\n')
            since = idoc.last_sweep(str(f.path))
            found = {x['path']: x for x in idoc.scan(str(r), since)}
            self.assertEqual(found['tmp/keep/bug-hunt/dec/bugs.json']['issue_lines'], 2)
            self.assertEqual(found['tmp/tasks/x/review-123.md']['kind'], 'task report')
            self.assertEqual(found['tmp/tasks/x/review-123.md']['issue_lines'], 1)
            self.assertNotIn('tmp/tasks/y/notes.md', found)
            self.assertEqual(found['docs/issues-info-docs/security-review.md']['kind'],
                             'loose report in issues folder')
            self.assertIn('docs/implementation-plans/p.md', found)
            self.assertNotIn('docs/issues-info-docs/functional-issues-backlog.md', found)
        finally:
            f.close()


class InitTests(unittest.TestCase):
    def test_writes_folder_that_lints_clean_then_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            folder = os.path.join(d, 'issues')
            with redirect_stdout(io.StringIO()):
                idoc.main(['init', folder, '--project', 'Demo', '--types', 'FN,UX'])
            self.assertTrue(os.path.isdir(os.path.join(folder, 'archive')))
            names = sorted(os.listdir(folder))
            self.assertEqual(names, ['README.md', 'archive', 'functional-issues-backlog.md',
                                     'ux-issues-backlog.md'])
            self.assertEqual(idoc.lint(folder), [])
            with self.assertRaises(SystemExit):
                idoc.init(folder, 'Demo', ['FN'])


if __name__ == '__main__':
    unittest.main()

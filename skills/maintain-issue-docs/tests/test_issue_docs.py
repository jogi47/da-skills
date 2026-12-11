"""Tests for scripts/issue_docs.py. Run from the skill folder: python3 -m unittest discover -s tests"""
import io
import json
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


class BugHuntRunTests(unittest.TestCase):
    def run_folder(self, root, topic, ids, days_old=0):
        run = root / 'tmp' / 'keep' / 'bug-hunt' / topic
        run.mkdir(parents=True)
        bugs = run / 'bugs.json'
        bugs.write_text(json.dumps({'bugs': [{'id': i} for i in ids]}))
        if days_old:
            past = time.time() - days_old * 86400
            os.utime(bugs, (past, past))
        return run

    def test_a_run_not_yet_taken_in_is_listed_whatever_its_date(self):
        f = Folder([row('FN-001')])
        try:
            old = self.run_folder(f.root, 'old', ['bug-001'], days_old=400)
            since = idoc.last_sweep(str(f.path))
            found = {x['path'] for x in idoc.scan(str(f.root), since)}
            self.assertIn('tmp/keep/bug-hunt/old/bugs.json', found)
            idoc.mark_run(str(old), {'bug-001': 'FN-001'})
            found = {x['path'] for x in idoc.scan(str(f.root), None)}
            self.assertNotIn('tmp/keep/bug-hunt/old/bugs.json', found)
        finally:
            f.close()

    def test_mark_run_records_each_bug_and_refuses_a_partial_list(self):
        f = Folder([row('FN-001')])
        try:
            run = self.run_folder(f.root, 'dec', ['bug-001', 'bug-002'])
            with self.assertRaisesRegex(SystemExit, 'bug-002'):
                idoc.mark_run(str(run), {'bug-001': 'FN-001'})
            self.assertFalse((run / 'swept.json').exists())
            idoc.mark_run(str(run), {'bug-001': 'FN-001', 'bug-002': 'not reproduced on dev'})
            data = json.loads((run / 'swept.json').read_text())
            self.assertEqual(data['bugs'], {'bug-001': 'FN-001', 'bug-002': 'not reproduced on dev'})
            self.assertRegex(data['date'], r'^\d{4}-\d{2}-\d{2}$')
        finally:
            f.close()

    def test_mark_run_refuses_an_id_the_run_does_not_have(self):
        f = Folder([row('FN-001')])
        try:
            run = self.run_folder(f.root, 'dec', ['bug-001'])
            with self.assertRaisesRegex(SystemExit, 'bug-009'):
                idoc.mark_run(str(run), {'bug-001': 'FN-001', 'bug-009': 'FN-002'})
        finally:
            f.close()

    def test_mark_run_from_the_command_line(self):
        f = Folder([row('FN-001')])
        try:
            run = self.run_folder(f.root, 'dec', ['bug-001', 'bug-002'])
            with redirect_stdout(io.StringIO()):
                code = idoc.main(['mark-run', str(run), 'bug-001=FN-001', 'bug-002=duplicate of FN-001'])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads((run / 'swept.json').read_text())['bugs']['bug-002'],
                             'duplicate of FN-001')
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
                idoc.init(folder, {'title': 'Demo'}, ['FN'])


PROFILE = '''# Demo profile

```init
title: Demo
surfaces: the web app, the API and the emails
explainers: `docs/readme-docs/`
plans: `docs/implementation-plans/`
decisions: `docs/requirements/decisions.md`
types: FN, UX, SEC
```
'''


class InitProfileTests(unittest.TestCase):
    def test_profile_fills_the_readme_and_marks_it_never_swept(self):
        with tempfile.TemporaryDirectory() as d:
            prof = os.path.join(d, 'demo.md')
            Path(prof).write_text(PROFILE)
            folder = os.path.join(d, 'issues')
            with redirect_stdout(io.StringIO()):
                idoc.main(['init', folder, '--profile', prof])
            readme = Path(folder, 'README.md').read_text()
            self.assertIn('# Demo known issues', readme)
            self.assertIn('the web app, the API and the emails', readme)
            self.assertIn('`docs/requirements/decisions.md`', readme)
            self.assertIn('swept: never', readme)
            self.assertNotIn('silent', readme + Path(folder, 'ux-issues-backlog.md').read_text())
            self.assertEqual(sorted(n for n in os.listdir(folder) if n.endswith('-backlog.md')),
                             ['functional-issues-backlog.md', 'security-issues-backlog.md', 'ux-issues-backlog.md'])
            self.assertIsNone(idoc.last_sweep(folder))

    def test_named_profile_resolves_to_the_skill_profiles(self):
        self.assertTrue(idoc.profile_path('clubmatch').endswith('references/projects/clubmatch.md'))
        self.assertEqual(idoc.read_profile(idoc.profile_path('clubmatch'))['title'], 'Clubmatch')


class NumberTests(unittest.TestCase):
    def test_sorts_by_severity_numbers_and_appends(self):
        f = Folder([row('FN-001'), row('FN-002')])
        try:
            f.write([row('FN-001')])
            f.commit()
            stage = f.root / 'stage.md'
            stage.write_text(row('?', sev='Low', finding='low one') + row('?', sev='High', finding='high one')
                             + 'not a row\n')
            out = idoc.number(str(f.path), str(stage), 'FN')
            self.assertEqual([r.split('|')[1].strip() for r in out], ['FN-003', 'FN-004'])
            self.assertIn('high one', out[0])
            idoc.number(str(f.path), str(stage), 'FN', append=True)
            text = (f.path / 'functional-issues-backlog.md').read_text()
            self.assertIn('| FN-004 | Low |', text)
            self.assertIn(f'updated: {idoc.dt.date.today().isoformat()}', text)
            self.assertEqual(f.lint(), [])
        finally:
            f.close()


class ArchiveTests(unittest.TestCase):
    def test_moves_reports_and_lists_links_to_them(self):
        f = Folder([row('FN-001')])
        try:
            (f.path / 'old-review.md').write_text('report\n')
            (f.root / 'docs' / 'guide.md').write_text('see issues-info-docs/old-review.md\n')
            f.commit()
            res = idoc.archive(str(f.path), [str(f.path / 'old-review.md')])
            self.assertTrue((f.path / 'archive' / 'old-review.md').exists())
            self.assertFalse((f.path / 'old-review.md').exists())
            self.assertEqual(res['links'], ['docs/guide.md:1'])
        finally:
            f.close()


class ScanNoiseTests(unittest.TestCase):
    def test_skips_drafts_and_groups(self):
        f = Folder([row('FN-001')])
        try:
            t = f.root / 'tmp' / 'tasks' / 'a'
            t.mkdir(parents=True)
            for n in ('pr-body.md', 'ticket-comment.txt', 'CHILD_PROMPT.md', 'whatif-1.txt', 'brief.md'):
                (t / n).write_text('bug wrong broken\n')
            (t / 'review.md').write_text('bug\n')
            found = idoc.scan(str(f.root))
            self.assertEqual([x['path'] for x in found], ['tmp/tasks/a/review.md'])
            self.assertEqual(idoc.group(found), {'tmp/tasks/a': 1})
        finally:
            f.close()


class LintPrivacyTests(unittest.TestCase):
    def test_flags_emails_phones_and_tokens(self):
        f = Folder([row('FN-001', finding='sent to jo.bloggs@gmail.com'),
                    row('FN-002', finding='called 07700 900123'),
                    row('FN-003', finding='key sk_live_abc123def456'),
                    row('FN-004', finding='uses noreply@example.com and port 3000')])
        try:
            problems = ' '.join(f.lint())
            for rid in ('FN-001', 'FN-002', 'FN-003'):
                self.assertIn(f'{rid} may hold', problems)
            self.assertNotIn('FN-004', problems)
        finally:
            f.close()


def dated_commit(cwd, when, message='x'):
    env = {**os.environ, 'GIT_AUTHOR_DATE': when, 'GIT_COMMITTER_DATE': when}
    subprocess.run(['git', '-C', str(cwd), 'add', '-A'], check=True, capture_output=True)
    subprocess.run(['git', '-C', str(cwd), 'commit', '-qm', message], check=True, capture_output=True, env=env)


class StaleTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.folder = self.root / 'docs' / 'issues-info-docs'
        self.folder.mkdir(parents=True)
        git(self.root, 'init', '-q', '-b', 'main')
        git(self.root, 'config', 'user.email', 't@example.com')
        git(self.root, 'config', 'user.name', 't')
        src = self.root / 'src'
        src.mkdir()
        for name in ('Page.tsx', 'Kept.tsx', 'Old.tsx'):
            (src / name).write_text('one\n')
        (self.folder / 'README.md').write_text('---\nswept: 2026-12-01\n---\nfunctional-issues-backlog.md\n')
        (self.folder / 'functional-issues-backlog.md').write_text(FM + HEAD + ''.join([
            row('FN-001', finding='Counts disagree (`src/Page.tsx:12`)'),
            row('FN-002', finding='Button stays (`Kept.tsx`)'),
            row('FN-003', finding='Old form (`src/Old.tsx`)'),
            row('FN-004', finding='No file named here'),
        ]))
        dated_commit(self.root, '2026-12-02T10:00:00')
        (src / 'Page.tsx').write_text('two\n')
        (src / 'Old.tsx').unlink()
        dated_commit(self.root, '2026-12-05T10:00:00', 'feat: one page layout')

    def tearDown(self):
        self._tmp.cleanup()

    def test_lists_rows_whose_cited_files_changed_or_went_since_the_row(self):
        out = {r['id']: r for r in idoc.stale(str(self.folder), 'main')}
        self.assertEqual(out['FN-001']['verdict'], 'recheck')
        self.assertIn('feat: one page layout', json.dumps(out['FN-001']['paths']))
        self.assertEqual(out['FN-002']['verdict'], 'unchanged')
        self.assertEqual(out['FN-002']['paths'][0]['path'], 'src/Kept.tsx')
        self.assertEqual(out['FN-003']['verdict'], 'recheck')
        self.assertEqual(out['FN-003']['paths'][0]['state'], 'gone')
        self.assertEqual(out['FN-004']['verdict'], 'no paths')

    def test_a_row_edited_after_the_change_is_not_listed(self):
        text = (self.folder / 'functional-issues-backlog.md').read_text()
        (self.folder / 'functional-issues-backlog.md').write_text(
            text.replace('Counts disagree', 'Counts still disagree'))
        dated_commit(self.root, '2026-12-06T10:00:00')
        out = {r['id']: r for r in idoc.stale(str(self.folder), 'main')}
        self.assertEqual(out['FN-001']['verdict'], 'unchanged')


if __name__ == '__main__':
    unittest.main()

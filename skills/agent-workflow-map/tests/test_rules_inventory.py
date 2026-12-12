"""rules_inventory.py on throwaway projects: what it finds, what it flags, and how a re-run sees changes.

Each test builds a project and a fake home folder in a temporary directory and runs the script as a person would,
with HOME pointed at the fake home so the real ~/.claude never leaks in.
Run: python3 -m unittest discover -s tests (from the skill folder).
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'rules_inventory.py'
PAGE = ('<!DOCTYPE html><html><body><h2 id="rules">Rules</h2>'
        '<script type="application/json" id="agent-workflow-sources">{"sections": {"rules": ["CLAUDE.md", "*/CLAUDE.local.md"]}}'
        '</script></body></html>')


class Project:
    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.home, self.root = base / 'home', base / 'proj'
        (self.home / '.claude').mkdir(parents=True)
        self.root.mkdir()

    def write(self, rel, text, base=None):
        path = (base or self.root) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
        return path

    def repo(self, name):
        (self.root / name / '.git').mkdir(parents=True)
        return self.root / name

    def run(self, *args):
        env = dict(os.environ, HOME=str(self.home))
        out = subprocess.run([sys.executable, '-I', str(SCRIPT), *args], capture_output=True, text=True, env=env, check=False)
        return json.loads(out.stdout), out.returncode

    def discover(self):
        return self.run('discover', str(self.root))[0]

    def close(self):
        self.tmp.cleanup()


class DiscoverTests(unittest.TestCase):
    def setUp(self):
        self.p = Project()
        self.addCleanup(self.p.close)

    def test_finds_root_nested_repo_and_global_rule_files(self):
        self.p.write('CLAUDE.md', '# Rules\n')
        self.p.write('CLAUDE.local.md', 'repo rules\n', base=self.p.repo('api'))
        self.p.write('.claude/CLAUDE.md', 'global\n', base=self.p.home)
        files = self.p.discover()['files']
        self.assertIn('CLAUDE.md', files)
        self.assertIn('api/CLAUDE.local.md', files)
        self.assertIn('~/.claude/CLAUDE.md', files)

    def test_finds_path_scoped_rule_files_in_claude_rules(self):
        self.p.write('.claude/rules/api.md', '---\npaths: ["api/**"]\n---\napi rules\n')
        self.p.write('.claude/rules/web/forms.md', 'form rules\n')
        files = self.p.discover()['files']
        self.assertIn('.claude/rules/api.md', files)
        self.assertIn('.claude/rules/web/forms.md', files)

    def test_credential_files_are_listed_by_name_and_never_hashed(self):
        self.p.write('.mcp.json', '{"secret": "value"}')
        out = self.p.discover()
        self.assertEqual(out['files']['.mcp.json'], 'name-only')
        self.assertNotIn('value', json.dumps(out))

    def test_flags_a_branch_prefix_the_permissions_rely_on_but_no_rule_names(self):
        self.p.write('CLAUDE.md', 'Name the branch by its topic.\n')
        self.p.write('.claude/settings.json', json.dumps({'permissions': {'allow': ['Bash(git switch --no-track -c agent/*)']}}))
        kinds = [f for f in self.p.discover()['alignment'] if f['kind'] == 'branch-prefix']
        self.assertEqual(len(kinds), 1)
        self.assertIn('agent/', kinds[0]['detail'])

    def test_no_branch_prefix_finding_once_a_rule_names_the_prefix(self):
        self.p.write('CLAUDE.md', 'Name the branch `agent/<topic>`.\n')
        self.p.write('.claude/settings.json', json.dumps({'permissions': {'allow': ['Bash(git switch --no-track -c agent/*)']}}))
        self.assertEqual([f for f in self.p.discover()['alignment'] if f['kind'] == 'branch-prefix'], [])

    def test_flags_a_hook_whose_script_is_gone(self):
        self.p.write('.claude/settings.json', json.dumps({'hooks': {'PreToolUse': [
            {'matcher': 'Bash', 'hooks': [{'type': 'command', 'command': 'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/gone.py"'}]}]}}))
        kinds = [f['kind'] for f in self.p.discover()['alignment']]
        self.assertIn('missing-hook', kinds)

    def test_an_allowed_push_is_flagged_until_ask_entries_cover_shared_branches(self):
        self.p.write('CLAUDE.md', 'Ask every time before a git push to a shared branch.\n')
        allow = {'allow': ['Bash(git push *)']}
        self.p.write('.claude/settings.json', json.dumps({'permissions': allow}))
        self.assertIn('allowed-but-ask', [f['kind'] for f in self.p.discover()['alignment']])
        self.p.write('.claude/settings.json', json.dumps({'permissions': dict(allow, ask=['Bash(git *push* dev)'])}))
        self.assertNotIn('allowed-but-ask', [f['kind'] for f in self.p.discover()['alignment']])

    def test_flags_a_path_no_folder_has_and_not_one_that_exists(self):
        self.p.write('src/real.py', '')
        self.p.write('CLAUDE.md', 'See `src/real.py` and `src/missing.py`.\n')
        details = [f['detail'] for f in self.p.discover()['alignment'] if f['kind'] == 'missing-path']
        self.assertEqual(len(details), 1)
        self.assertIn('src/missing.py', details[0])


class CheckAndStampTests(unittest.TestCase):
    def setUp(self):
        self.p = Project()
        self.addCleanup(self.p.close)
        self.p.write('CLAUDE.md', 'rules v1\n')
        self.page = self.p.write('docs/manuals/x-agent-workflow.html', PAGE)
        out, code = self.p.run('stamp', str(self.page), '--root', str(self.p.root))
        self.assertEqual(code, 0, out)

    def check(self):
        return self.p.run('check', str(self.page))[0]

    def test_a_freshly_stamped_page_is_up_to_date(self):
        self.assertTrue(self.check()['up_to_date'])

    def test_a_changed_rule_file_marks_its_section_stale(self):
        self.p.write('CLAUDE.md', 'rules v2\n')
        out = self.check()
        self.assertEqual(out['changed'], ['CLAUDE.md'])
        self.assertEqual(out['stale_sections'], {'rules': ['CLAUDE.md']})

    def test_a_new_rule_file_no_section_reads_is_unmapped(self):
        self.p.write('.claude/settings.json', '{}')
        out = self.check()
        self.assertEqual(out['added'], ['.claude/settings.json'])
        self.assertEqual(out['unmapped'], ['.claude/settings.json'])

    def test_a_removed_rule_file_is_reported(self):
        (self.p.root / 'CLAUDE.md').unlink()
        self.assertEqual(self.check()['removed'], ['CLAUDE.md'])

    def test_stamp_keeps_the_section_map(self):
        html = self.page.read_text(encoding='utf-8')
        self.assertIn('"rules"', html)
        self.assertIn('"generated"', html)

    def test_stamp_refuses_a_page_without_a_sources_block(self):
        bare = self.p.write('bare.html', '<html></html>')
        out, code = self.p.run('stamp', str(bare))
        self.assertEqual(code, 1)
        self.assertIn('error', out)


if __name__ == '__main__':
    unittest.main()

#!/usr/bin/env python3
"""Tests for parity.py's rule mapping and generator, and for the hook bridge (needs node)."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import parity

BRIDGE = parity.BRIDGE_ASSET


class ConvertPermission(unittest.TestCase):
    def rule(self, entry, effect='deny'):
        return parity.convert_permission(effect, entry, Path('/project'))

    def test_bash_prefix_syntax_becomes_a_glob(self):
        self.assertEqual(self.rule('Bash(git push:*)'), {'action': 'shell', 'resource': 'git push*', 'effect': 'deny'})

    def test_bash_glob_is_kept(self):
        self.assertEqual(self.rule('Bash(rm -rf ~/*)')['resource'], 'rm -rf ~/*')

    def test_read_paths(self):
        self.assertEqual(self.rule('Read(**/.env)')['resource'], '*.env')
        self.assertEqual(self.rule('Read(//etc/hosts)')['resource'], '/etc/hosts')
        self.assertEqual(self.rule('Read(/secrets/x)')['resource'], '/project/secrets/x')
        self.assertEqual(self.rule('Read(~/x)')['resource'], str(Path.home() / 'x'))

    def test_write_and_edit_are_both_edit(self):
        self.assertEqual(self.rule('Write(**/a)')['action'], 'edit')
        self.assertEqual(self.rule('Edit(**/a)')['action'], 'edit')

    def test_mcp_server_names_are_folded(self):
        self.assertEqual(self.rule('mcp__postgres-dev-write', 'ask')['action'], 'postgres_dev_write_*')
        self.assertEqual(self.rule('mcp__db-x__*', 'ask')['action'], 'db_x_*')
        self.assertEqual(self.rule('mcp__db-x__find')['action'], 'db_x_find')
        self.assertEqual(self.rule('mcp__db-x__drop*')['action'], 'db_x_drop*')

    def test_entries_without_an_equivalent_are_skipped(self):
        self.assertIsNone(self.rule('WebFetch(domain:example.com)'))


class RelativeEntry(unittest.TestCase):
    def test_entries(self):
        self.assertEqual(parity.relative_entry(Path('CLAUDE.local.md')), 'CLAUDE.local.md')
        self.assertEqual(parity.relative_entry(Path('api/CLAUDE.local.md')), '*/CLAUDE.local.md')
        self.assertEqual(parity.relative_entry(Path('.claude/rules/a/b.md')), '.claude/rules/**/*.md')
        self.assertEqual(parity.relative_entry(Path('api/.claude/CLAUDE.md')), '*/.claude/CLAUDE.md')


class Generator(unittest.TestCase):
    def test_project_files_become_one_config(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / '.claude/rules').mkdir(parents=True)
            (root / 'CLAUDE.md').write_text('# root\n')
            (root / '.claude/rules/a.md').write_text('# rule\n')
            (root / 'repo/sub').mkdir(parents=True)
            (root / 'repo/.git').mkdir()
            (root / 'repo/CLAUDE.local.md').write_text('# repo\n')
            (root / 'repo/sub/CLAUDE.local.md').write_text('# sub\n')
            (root / '.mcp.json').write_text(json.dumps({'mcpServers': {
                'db-x': {'command': 'run-db', 'args': ['--ro'], 'env': {'TOKEN': 'secret-value'}},
                'web': {'type': 'http', 'url': 'https://example.com/mcp'}}}))
            (root / '.claude/settings.json').write_text(json.dumps({
                'permissions': {'deny': ['Bash(rm -rf /)'], 'ask': ['mcp__db-x__*']},
                'hooks': {'PreToolUse': [{'matcher': 'Bash', 'hooks': [{'type': 'command', 'command': 'true'}]}]}}))
            config = parity.expected(root)['config']
            self.assertEqual(config['plugins'], ['./.opencode/claude-hooks-bridge'])
            self.assertIn({'action': 'shell', 'resource': 'rm -rf /', 'effect': 'deny'}, config['permissions'])
            self.assertIn({'action': 'db_x_*', 'resource': '*', 'effect': 'ask'}, config['permissions'])
            self.assertIn(str(root / '.claude/rules/a.md'), config['instructions'])
            self.assertIn('CLAUDE.local.md', config['instructions'])
            self.assertIn('*/CLAUDE.local.md', config['instructions'])
            servers = config['mcp']['servers']
            self.assertEqual(servers['db-x']['command'], ['run-db', '--ro'])
            self.assertEqual(servers['web'], {'type': 'remote', 'url': 'https://example.com/mcp'})
            self.assertNotIn('secret-value', json.dumps(parity.masked(config)))


class Bridge(unittest.TestCase):
    def decide(self, root, tool, data):
        result = subprocess.run(['node', str(BRIDGE), str(root), tool, json.dumps(data)],
                                capture_output=True, text=True, check=True)
        return result.stdout.strip()

    def test_hooks_block_deny_and_ask_and_let_the_rest_through(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / '.claude').mkdir()
            hook = root / 'hook.py'
            hook.write_text(
                'import json, sys\n'
                'e = json.load(sys.stdin)\n'
                'c = e["tool_input"].get("command") or e["tool_input"].get("file_path") or ""\n'
                'if "exit2" in c: print("stopped", file=sys.stderr); sys.exit(2)\n'
                'if "deny" in c or "ask" in c:\n'
                '    d = "deny" if "deny" in c else "ask"\n'
                '    print(json.dumps({"hookSpecificOutput": {"permissionDecision": d, "permissionDecisionReason": "why."}}))\n')
            (root / '.claude/settings.json').write_text(json.dumps({'hooks': {'PreToolUse': [
                {'matcher': 'Bash|Read', 'hooks': [{'type': 'command', 'command': f'python3 "{hook}"'}]}]}}))
            (root / '.claude/settings.local.json').write_text(json.dumps({'hooks': {'PreToolUse': [
                {'matcher': 'mcp__db-x__.*', 'hooks': [{'type': 'command', 'command': 'exit 2'}]}]}}))
            (root / '.mcp.json').write_text(json.dumps({'mcpServers': {'db-x': {'command': 'x'}}}))
            self.assertEqual(self.decide(root, 'bash', {'command': 'echo exit2'}), 'BLOCK stopped')
            self.assertEqual(self.decide(root, 'bash', {'command': 'echo deny'}), 'BLOCK why.')
            self.assertTrue(self.decide(root, 'bash', {'command': 'echo ask'}).startswith('BLOCK In Claude this needs'))
            self.assertEqual(self.decide(root, 'read', {'filePath': 'deny.txt'}), 'BLOCK why.')
            self.assertEqual(self.decide(root, 'bash', {'command': 'echo fine'}), 'ALLOW')
            self.assertEqual(self.decide(root, 'edit', {'filePath': 'deny.txt'}), 'ALLOW')
            self.assertTrue(self.decide(root, 'db_x_find', {}).startswith('BLOCK'))


if __name__ == '__main__':
    unittest.main()

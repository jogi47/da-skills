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


class PathScopedRules(unittest.TestCase):
    def project(self, folder):
        root = Path(folder)
        (root / '.claude/rules').mkdir(parents=True)
        (root / 'CLAUDE.md').write_text('# root\n')
        for repo in ('be', 'fe', 'legacy'):
            (root / repo / '.git').mkdir(parents=True)
        (root / 'be/src.cs').write_text('')
        (root / 'fe/app.ts').write_text('')
        (root / '.claude/rules/be.md').write_text('---\npaths:\n  - "be/**"\n  - "tmp/worktrees/*/be/**"\n---\n# be\n')
        (root / '.claude/rules/docs.md').write_text('---\npaths: "docs/**"\n---\n# docs\n')
        (root / '.claude/rules/all.md').write_text('# always\n')
        (root / '.claude/rules/any-ts.md').write_text('---\npaths: ["**/*.ts"]\n---\n# ts\n')
        return root

    def test_front_matter(self):
        with tempfile.TemporaryDirectory() as folder:
            root = self.project(folder)
            self.assertEqual(parity.rule_paths(root / '.claude/rules/be.md'), ['be/**', 'tmp/worktrees/*/be/**'])
            self.assertEqual(parity.rule_paths(root / '.claude/rules/docs.md'), ['docs/**'])
            self.assertEqual(parity.rule_paths(root / '.claude/rules/any-ts.md'), ['**/*.ts'])
            self.assertIsNone(parity.rule_paths(root / '.claude/rules/all.md'))

    def test_empty_repository_is_not_a_session(self):
        with tempfile.TemporaryDirectory() as folder:
            root = self.project(folder)
            sessions = parity.session_folders(root, parity.nested_folders(root))
            self.assertEqual(sessions, [root, root / 'be', root / 'fe'])

    def test_rules_go_where_their_paths_reach(self):
        with tempfile.TemporaryDirectory() as folder:
            root = self.project(folder)
            plan = parity.expected(root)
            instructions = plan['config']['instructions']
            self.assertIn(str(root / '.claude/rules/all.md'), instructions)
            self.assertIn(str(root / '.claude/rules/any-ts.md'), instructions)
            self.assertIn('.claude/rules/be.md', instructions)
            self.assertIn('.claude/rules/docs.md', instructions)
            self.assertNotIn(str(root / '.claude/rules/be.md'), instructions)
            self.assertEqual(plan['nested_configs'][root / 'be']['instructions'], [str(root / '.claude/rules/be.md')])
            self.assertNotIn(root / 'fe', plan['nested_configs'])

    def test_claude_view_marks_scoped_rules_as_read_time(self):
        with tempfile.TemporaryDirectory() as folder:
            root = self.project(folder)
            fe = {p.name: when for _, p, when in parity.claude_files_for(root / 'fe', root)}
            be = {p.name: when for _, p, when in parity.claude_files_for(root / 'be', root)}
            self.assertEqual(be['be.md'], 'read')
            self.assertNotIn('be.md', fe)
            self.assertNotIn('docs.md', fe)
            self.assertEqual(fe['all.md'], 'start')


class SkillRulesAndMasking(unittest.TestCase):
    def test_a_switched_off_skill_gets_only_a_deny(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            skill = root / '.claude/skills/tool-x'
            skill.mkdir(parents=True)
            (skill / 'SKILL.md').write_text('---\nname: tool-x\ndisable-model-invocation: true\n---\n')
            (root / '.claude/settings.json').write_text(json.dumps({'skillOverrides': {'tool-x': 'off'}}))
            rules = [r for r in parity.expected(root)['config']['permissions'] if r['resource'] == 'tool-x']
            self.assertEqual(rules, [{'action': 'skill', 'resource': 'tool-x', 'effect': 'deny'}])

    def test_plan_masks_command_arguments_and_url_queries(self):
        config = {'mcp': {'servers': {
            'a': {'type': 'local', 'command': ['sh', '-c', 'TOKEN=secret-value run']},
            'b': {'type': 'remote', 'url': 'https://x.test/mcp?key=secret-value'}}}}
        shown = json.dumps(parity.masked(config))
        self.assertNotIn('secret-value', shown)
        self.assertIn('"sh"', shown)


def finding(area, status, item):
    return {'area': area, 'status': status, 'item': item, 'where': '.', 'fix': 'x'}


class Profiles(unittest.TestCase):
    def apply(self, findings, profile, generators=(), root=Path('/p')):
        return parity.apply_profile(findings, profile, [Path(g) for g in generators], root)

    def statuses(self, findings):
        return [(f['area'], f['status'], f['item']) for f in findings]

    def test_a_profile_is_found_by_its_root(self):
        with tempfile.TemporaryDirectory() as folder:
            profiles, root = Path(folder) / 'profiles', Path(folder) / 'project'
            profiles.mkdir()
            root.mkdir()
            (profiles / 'p.json').write_text(json.dumps({'name': 'P', 'root': str(root), 'route': 'write'}))
            self.assertEqual(parity.load_profile(root, profiles)['name'], 'P')
            self.assertIsNone(parity.load_profile(Path(folder), profiles))

    def test_an_accepted_check_is_shown_with_its_reason(self):
        profile = {'route': 'write', 'accepted': [
            {'area': 'wording', 'match': 'names `Skill tool`', 'reason': 'kept on purpose', 'decided': '2026-12-12'}]}
        [result] = self.apply([finding('wording', 'CHECK', 'CLAUDE.md:138 names `Skill tool`')], profile)
        self.assertEqual(result['status'], 'ACCEPTED')
        self.assertIn('kept on purpose', result['fix'])

    def test_a_gap_is_never_accepted(self):
        profile = {'route': 'write', 'accepted': [
            {'area': 'hooks', 'match': 'sleep-guard', 'reason': 'r', 'decided': '2026-12-12'}]}
        result = self.apply([finding('hooks', 'GAP', 'PreToolUse [Bash] sleep-guard.py')], profile)
        self.assertEqual([f['status'] for f in result], ['GAP', 'CHECK'])
        self.assertIn('sleep-guard', result[1]['item'])

    def test_an_accepted_entry_that_matches_nothing_is_reported(self):
        profile = {'route': 'write', 'accepted': [
            {'area': 'wording', 'match': 'gone', 'reason': 'r', 'decided': '2026-12-12'}]}
        [result] = self.apply([], profile)
        self.assertEqual((result['area'], result['status']), ('profile', 'CHECK'))
        self.assertIn('gone', result['item'])

    def test_the_route_is_compared_with_the_project(self):
        [result] = self.apply([], {'route': 'write'}, generators=['/p/scripts/gen.py'])
        self.assertEqual((result['area'], result['status']), ('profile', 'CHECK'))
        [result] = self.apply([], {'route': 'generator', 'generator': ['scripts/gen.py']})
        self.assertEqual((result['area'], result['status']), ('profile', 'CHECK'))
        self.assertEqual(self.apply([], {'route': 'generator', 'generator': ['scripts/gen.py']},
                                    generators=['/p/scripts/gen.py']), [])

    def test_an_opencode_upgrade_asks_for_a_recheck(self):
        result = parity.version_finding('opencode v2.6.0', {'checked_version': '2.5.1', 'checked_on': '2026-12-12'})
        self.assertEqual(result['status'], 'CHECK')
        self.assertIn('2.6.0', result['item'])
        self.assertIsNone(parity.version_finding('opencode v2.5.1', {'checked_version': '2.5.1'}))
        self.assertIsNone(parity.version_finding(None, {'checked_version': '2.5.1'}))

    def test_probe_lines_a_profile_accepts_are_marked(self):
        profile = {'probe_accepted': [{'match': 'web/AGENTS.md', 'reason': 'written by next dev'}]}
        self.assertEqual(parity.probe_note('/w/web/AGENTS.md', profile), 'written by next dev')
        self.assertIsNone(parity.probe_note('/w/api/AGENTS.md', profile))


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

    def test_a_tool_is_matched_to_the_longest_server_name(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / '.claude').mkdir()
            (root / '.mcp.json').write_text(json.dumps({'mcpServers': {'db': {}, 'db-write': {}}}))
            (root / '.claude/settings.json').write_text(json.dumps({'hooks': {'PreToolUse': [
                {'matcher': 'mcp__db-write__.*', 'hooks': [{'type': 'command', 'command': 'exit 2'}]}]}}))
            self.assertTrue(self.decide(root, 'db_write_find', {}).startswith('BLOCK'))
            self.assertEqual(self.decide(root, 'db_find', {}), 'ALLOW')


if __name__ == '__main__':
    unittest.main()

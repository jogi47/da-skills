#!/usr/bin/env python3
"""Check and close the gap between what Claude Code obeys in a project and what OpenCode obeys.

Claude's own files are the source; OpenCode's are made from them.

  parity.py audit [DIR] [--json]      read-only report; exit 1 when a fixable gap is open
  parity.py plan  [DIR]               what `write` would produce, credentials masked
  parity.py write [DIR] [--replace]   write the machine-local OpenCode files at the project root
  parity.py probe [DIR ...]           live: one small OpenCode run per folder lists the instruction
                                      files it loaded, compared with what Claude loads there

Python 3.11+, standard library only. Never prints MCP environment values.
"""
import argparse
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

HOME = Path.home()
SKILL = Path(__file__).resolve().parents[1]
BRIDGE_ASSET = SKILL / 'assets' / 'claude-hooks-bridge' / 'index.js'
BRIDGE_DIR = '.opencode/claude-hooks-bridge'
# Hash of the opencode.json this script last wrote, so a rerun knows the file is its own to replace.
RECORD = '.opencode/opencode-parity.json'
BRIDGE_ID = 'claude-hooks-bridge'
SCHEMA = 'https://opencode.ai/config.json'
SKIP_DIRS = {'node_modules', 'tmp', 'build', 'dist', 'vendor', 'Pods', '.git'}
CLAUDE_TOOL_TO_OPENCODE = {'Bash': 'shell', 'Read': 'read', 'Edit': 'edit', 'Write': 'edit', 'MultiEdit': 'edit'}
PROBE_PROMPT = ("Do not use any tools. List every file path that appears after the words 'Instructions from:' "
                "in your context, one per line, nothing else. If none, say NONE.")
CLAUDE_ONLY_WORDING = re.compile(
    r'\b(Skill tool|Agent tool|ToolSearch|TaskCreate|TaskUpdate|AskUserQuestion|EnterPlanMode|ExitPlanMode|'
    r'subagent_type|mcp__[a-z0-9_]+|preview_start|SendMessage)\b')


def read_json(path):
    try:
        return json.loads(path.read_text()) if path.exists() else {}
    except json.JSONDecodeError as error:
        raise SystemExit(f'{path}: invalid JSON ({error.msg} at line {error.lineno})')


def fold(name):
    """OpenCode turns characters outside [A-Za-z0-9_] into '_' in MCP server and tool names."""
    return re.sub(r'[^A-Za-z0-9_]', '_', name)


def real(path):
    try:
        return Path(path).resolve()
    except OSError:
        return Path(path)



def find_root(start):
    """The outermost folder below HOME, from start upwards, that carries Claude project files."""
    current, best = start.resolve(), None
    while current != HOME and current != current.parent:
        if any((current / name).exists() for name in ('CLAUDE.md', '.claude/settings.json', '.mcp.json')):
            best = current
        current = current.parent
    return best or start.resolve()


def nested_folders(root, depth=2):
    """Folders below the root, two levels deep at most, that a session can start in with rules of their own."""
    found = []

    def walk(folder, level):
        if level > depth:
            return
        try:
            children = sorted(p for p in folder.iterdir() if p.is_dir() and not p.is_symlink())
        except OSError:
            return
        for child in children:
            if child.name.startswith('.') or child.name in SKIP_DIRS:
                continue
            if any((child / name).exists() or (child / name).is_symlink()
                   for name in ('.git', 'CLAUDE.md', 'CLAUDE.local.md', '.claude', '.mcp.json')):
                found.append(child)
            walk(child, level + 1)

    walk(root, 1)
    return found


def session_folders(root, nested):
    """Where a session can start: the root and every nested Git repository."""
    return [root, *[f for f in nested if (f / '.git').exists()]]


def deeper_files(session, sessions, nested):
    """Instruction files below a session folder (not in another session's folder) other than CLAUDE.md,
    which OpenCode finds on its own when it reads a file there."""
    found = []
    for folder in nested:
        if folder in sessions or not folder.is_relative_to(session):
            continue
        owner = max((s for s in sessions if folder.is_relative_to(s)), key=lambda s: len(s.parts))
        if owner == session:
            found += [p for k, p in instruction_files(folder) if k != 'CLAUDE.md']
    return found


def relative_entry(relative):
    """A path below a session folder as an instructions entry that fits any folder at the same depth."""
    parts = relative.parts
    if '.claude' in parts:
        index = parts.index('.claude')
        lead, tail = parts[:index], parts[index:]
        if len(tail) > 2 and tail[1] == 'rules':
            tail = ('.claude', 'rules', '**', '*.md')
    else:
        lead, tail = parts[:-1], parts[-1:]
    return '/'.join(['*'] * len(lead) + list(tail))


def git(root, *args):
    result = subprocess.run(['git', '-C', str(root), *args], capture_output=True, text=True)
    return result.returncode, result.stdout.strip()


def generator_scripts(root):
    """Project scripts that already write opencode.json (Clubmatch's sync.py, for one)."""
    hits = []
    for folder in ('scripts', 'tools', 'bin'):
        base = root / folder
        if not base.is_dir():
            continue
        for path in base.rglob('*'):
            if path.suffix in {'.py', '.js', '.mjs', '.ts', '.sh'} and 'node_modules' not in path.parts \
                    and 'tests' not in path.parts and path.is_file():
                try:
                    text = path.read_text(errors='ignore')
                except OSError:
                    continue
                if 'opencode.json' in text and re.search(r'write|dump|open\(', text):
                    hits.append(path)
    return hits



def settings_files(folder):
    return [p for p in (folder / '.claude/settings.json', folder / '.claude/settings.local.json') if p.exists()]


def global_settings():
    return [p for p in (HOME / '.claude/settings.json', HOME / '.claude/settings.local.json') if p.exists()]


def import_targets(path):
    """Files a Claude instruction file pulls in with @path (outside code fences)."""
    targets, fenced = [], False
    try:
        lines = path.read_text(errors='ignore').splitlines()
    except OSError:
        return targets
    for line in lines:
        if line.lstrip().startswith('```'):
            fenced = not fenced
            continue
        if fenced:
            continue
        line = re.sub(r'`[^`]*`', '', line)
        for match in re.finditer(r'(?<![\w@])@((?:~/|\.{1,2}/|/)?[\w.\-/]+\.\w+)', line):
            raw = match.group(1)
            target = Path(os.path.expanduser(raw)) if raw.startswith('~') else (path.parent / raw)
            if target.is_file():
                targets.append(target)
    return targets


def instruction_files(folder):
    """What Claude loads from one folder: CLAUDE.md, CLAUDE.local.md, .claude/CLAUDE.md and .claude/rules."""
    files = [(kind, folder / name) for kind, name in
             (('CLAUDE.md', 'CLAUDE.md'), ('CLAUDE.local.md', 'CLAUDE.local.md'), ('.claude/CLAUDE.md', '.claude/CLAUDE.md'))
             if (folder / name).exists()]
    rules = folder / '.claude/rules'
    if rules.is_dir():
        files += [('.claude/rules', p) for p in sorted(rules.rglob('*.md'))]
    return files


def claude_files_for(session_dir, root):
    """Every instruction file Claude loads for a session started in session_dir."""
    chain = []
    folder = session_dir.resolve()
    while True:
        chain.append(folder)
        if folder == HOME or folder == folder.parent:
            break
        folder = folder.parent
    files = [('global', HOME / '.claude/CLAUDE.md')] if (HOME / '.claude/CLAUDE.md').exists() else []
    if (HOME / '.claude/rules').is_dir():
        files += [('global rules', p) for p in sorted((HOME / '.claude/rules').rglob('*.md'))]
    for folder in reversed(chain[:-1] if chain[-1] == HOME else chain):
        files += instruction_files(folder)
    for _, path in list(files):
        files += [('@import', target) for target in import_targets(path)]
    return files


def permission_entries(paths):
    entries = []
    for path in paths:
        permissions = read_json(path).get('permissions') or {}
        for effect in ('ask', 'deny'):
            entries += [(effect, entry, path) for entry in permissions.get(effect) or []]
    return entries


def convert_permission(effect, entry, root):
    """One Claude ask/deny entry -> the OpenCode rule that does the same job, or None."""
    match = re.fullmatch(r'mcp__([A-Za-z0-9_-]+?)(?:__(.+))?', entry)
    if match:
        server, tool = match.groups()
        if tool in (None, '*'):
            action = f'{fold(server)}_*'
        elif tool.endswith('*'):
            action = f'{fold(server)}_{fold(tool[:-1])}*'
        else:
            action = f'{fold(server)}_{fold(tool)}'
        return {'action': action, 'resource': '*', 'effect': effect}
    match = re.fullmatch(r'(Bash|Read|Edit|Write|MultiEdit)\((.+)\)', entry, re.S)
    if not match:
        return None
    tool, pattern = match.groups()
    if tool == 'Bash':
        resource = pattern[:-2] + '*' if pattern.endswith(':*') else pattern
    elif pattern.startswith('**/'):
        resource = '*' + pattern[3:]
    elif pattern.startswith('//'):
        resource = pattern[1:]
    elif pattern.startswith('~/'):
        resource = str(HOME / pattern[2:])
    elif pattern.startswith('/'):
        resource = str(root) + pattern
    else:
        resource = '*' + pattern.removeprefix('./')
    return {'action': CLAUDE_TOOL_TO_OPENCODE[tool], 'resource': resource, 'effect': effect}


def skill_dirs(root, nested):
    dirs = [HOME / '.claude/skills', HOME / '.agents/skills', HOME / '.config/opencode/skills', root / '.claude/skills']
    return dirs + [folder / '.claude/skills' for folder in nested]


def manual_skills(dirs):
    names = set()
    for base in dirs:
        if not base.is_dir():
            continue
        for entry in base.iterdir():
            manifest = entry / 'SKILL.md'
            if not manifest.is_file():
                continue
            text = manifest.read_text(errors='ignore')
            front = text.split('---', 2)[1] if text.startswith('---') else ''
            if re.search(r'^disable-model-invocation:\s*true\s*$', front, re.M):
                named = re.search(r'^name:\s*["\']?([A-Za-z0-9_.:-]+)', front, re.M)
                names.add(named.group(1) if named else entry.name)
    return sorted(names)


def skill_overrides(paths):
    rules = []
    for path in paths:
        for name, value in (read_json(path).get('skillOverrides') or {}).items():
            value = str(value).lower()
            if value in {'off', 'false', 'disabled'}:
                rules.append({'action': 'skill', 'resource': name, 'effect': 'deny'})
            elif 'manual' in value or value == 'ask':
                rules.append({'action': 'skill', 'resource': name, 'effect': 'ask'})
    return rules


def hooks_in(paths):
    """(event, matcher, hook, settings path) for every hook in these settings files."""
    found = []
    for path in paths:
        for event, groups in (read_json(path).get('hooks') or {}).items():
            for group in groups:
                for hook in group.get('hooks') or []:
                    found.append((event, group.get('matcher') or '*', hook, path))
    return found


def script_name(command):
    names = re.findall(r'[\w.\-]+\.(?:py|sh|mjs|js|ts|cjs)\b', command or '')
    return names[-1] if names else (command or '').split()[0] if command else ''


def mcp_definitions(root, nested):
    servers, sources = {}, {}
    for folder in [root, *nested]:
        for name, config in (read_json(folder / '.mcp.json').get('mcpServers') or {}).items():
            if name in servers and servers[name] != config:
                raise SystemExit(f'MCP server {name} differs between {sources[name]} and {folder}/.mcp.json; '
                                 'make them one definition first')
            servers.setdefault(name, config)
            sources.setdefault(name, f'{folder}/.mcp.json')
    disabled = set()
    for path in settings_files(root):
        disabled |= set(read_json(path).get('disabledMcpjsonServers') or [])
    return {name: config for name, config in servers.items() if name not in disabled}, sources


def opencode_server(name, config):
    kind = config.get('type', 'stdio')
    if kind in ('http', 'sse') or 'url' in config:
        server = {'type': 'remote', 'url': config['url']}
        if config.get('headers'):
            server['headers'] = dict(config['headers'])
        return server
    if not config.get('command'):
        raise SystemExit(f'MCP server {name}: no command and no url; not converted')
    server = {'type': 'local', 'command': [config['command'], *config.get('args', [])]}
    if config.get('env'):
        server['environment'] = dict(config['env'])
    return server



def opencode_configs_for(folder):
    """The opencode.json files OpenCode merges for a session in folder: global, then / down to folder."""
    configs = []
    for name in ('opencode.json', 'opencode.jsonc', 'config.json'):
        path = HOME / '.config/opencode' / name
        if path.exists() and name != 'config.json':
            configs.append(path)
    chain, current = [], folder.resolve()
    while True:
        chain.append(current)
        if current == current.parent:
            break
        current = current.parent
    for current in reversed(chain):
        for name in ('opencode.json', 'opencode.jsonc'):
            if (current / name).exists() and current / name not in configs:
                configs.append(current / name)
    return configs


def load_config(path):
    text = path.read_text()
    if path.suffix == '.jsonc':
        text = re.sub(r'^\s*//.*$', '', text, flags=re.M)
    return json.loads(text)


def opencode_view(folder):
    """Merged view of what OpenCode loads in folder: permissions, instructions, MCP servers, plugins."""
    view = {'permissions': [], 'instructions': [], 'servers': set(), 'plugins': [], 'files': []}
    for path in opencode_configs_for(folder):
        config = load_config(path)
        view['files'].append(path)
        rules = config.get('permissions')
        if isinstance(rules, list):
            view['permissions'] += rules
        legacy = config.get('permission')
        if isinstance(legacy, dict):
            for action, value in legacy.items():
                if isinstance(value, str):
                    view['permissions'].append({'action': action, 'resource': '*', 'effect': value})
                elif isinstance(value, dict):
                    view['permissions'] += [{'action': action, 'resource': r, 'effect': e} for r, e in value.items()]
        for entry in config.get('instructions') or []:
            view['instructions'].append((entry, path.parent))
        mcp = config.get('mcp') or {}
        view['servers'] |= set((mcp.get('servers') or {}) if 'servers' in mcp else mcp)
        for plugin in config.get('plugins') or config.get('plugin') or []:
            plugin = plugin[0] if isinstance(plugin, list) else plugin
            view['plugins'].append(str((path.parent / plugin).resolve()) if str(plugin).startswith('.') else str(plugin))
    return view


def plugin_texts(folder, view):
    """Source text of every plugin OpenCode loads in folder, to see which Claude hook scripts they call."""
    texts = {}
    candidates = [Path(p) for p in view['plugins']]
    for base in (HOME / '.config/opencode/plugins', HOME / '.config/opencode/plugin',
                 folder / '.opencode/plugins', folder / '.opencode/plugin'):
        if base.is_dir():
            candidates += [p for p in base.iterdir() if p.suffix in {'.js', '.mjs', '.ts'}]
    for candidate in candidates:
        target = candidate / 'index.js' if candidate.is_dir() else candidate
        if target.is_file():
            texts[str(candidate)] = target.read_text(errors='ignore')
    return texts


def instruction_covered(path, session_dir, view):
    """A relative instructions entry is looked up from the folder the session starts in, not the config's."""
    absolute = real(path)
    for entry, _ in view['instructions']:
        expanded = os.path.expanduser(entry)
        anchor = Path('/') if os.path.isabs(expanded) else session_dir
        pattern = expanded.lstrip('/') if os.path.isabs(expanded) else expanded
        if not any(c in pattern for c in '*?['):
            if real(anchor / pattern) == absolute:
                return True
            continue
        if fnmatch.fnmatch(str(path), str(anchor / pattern)) or any(real(p) == absolute for p in anchor.glob(pattern)):
            return True
    return False



def expected(root):
    """Everything OpenCode needs at the project root to obey what Claude obeys there."""
    nested = nested_folders(root)
    settings = settings_files(root) + [p for f in nested for p in settings_files(f)]
    rules, skipped = [], []
    for effect, entry, source in permission_entries(settings + global_settings()):
        rule = convert_permission(effect, entry, root)
        if rule is None:
            skipped.append((effect, entry, source))
        elif rule not in rules:
            rules.append(rule)
    skills = [{'action': 'skill', 'resource': n, 'effect': 'ask'} for n in manual_skills(skill_dirs(root, nested))]
    for rule in skill_overrides(settings + global_settings()):
        if rule not in skills:
            skills.append(rule)
    # Files that apply to every session under the root go in by absolute path: global rules, the folders
    # above the root and the root itself. OpenCode finds every CLAUDE.md on its own.
    instructions = []
    if (HOME / '.claude/rules').is_dir():
        instructions += [str(p) for p in sorted((HOME / '.claude/rules').rglob('*.md'))]
    above, folder = [], root.parent
    while folder != HOME and folder != folder.parent:
        above.insert(0, folder)
        folder = folder.parent
    for folder in [*above, root]:
        instructions += [str(p) for k, p in instruction_files(folder) if k != 'CLAUDE.md']
    # Each nested session folder's own files, by an entry relative to the folder OpenCode starts in.
    # Files further down are loaded by Claude on the first read there; OpenCode does that only for
    # CLAUDE.md, so a relative glob loads them when the session starts instead.
    sessions = session_folders(root, nested)
    relative = set()
    for session in sessions[1:]:
        relative |= {relative_entry(p.relative_to(session)) for k, p in instruction_files(session) if k != 'CLAUDE.md'}
    for session in sessions:
        relative |= {relative_entry(p.relative_to(session)) for p in deeper_files(session, sessions, nested)}
    instructions += sorted(relative, key=lambda r: (r.count('/'), r))
    for folder in [root, *nested]:
        for _, path in instruction_files(folder):
            instructions += [str(t) for t in import_targets(path) if str(t) not in instructions]
    servers, _ = mcp_definitions(root, nested)
    hooks = [h for h in hooks_in(settings_files(root)) if h[0] == 'PreToolUse' and h[2].get('type') == 'command']
    config = {'$schema': SCHEMA}
    if hooks:
        config['plugins'] = ['./' + BRIDGE_DIR]
    config['permissions'] = skills + rules
    if instructions:
        config['instructions'] = list(dict.fromkeys(instructions))
    if servers:
        config['mcp'] = {'servers': {name: opencode_server(name, c) for name, c in servers.items()}}
    return {'config': config, 'nested': nested, 'skipped': skipped, 'hooks': bool(hooks)}



def audit(root):
    plan = expected(root)
    nested = plan['nested']
    findings = []

    def add(area, status, item, where='', fix=''):
        findings.append({'area': area, 'status': status, 'item': item, 'where': where, 'fix': fix})

    flags = [k for k in ('OPENCODE_DISABLE_CLAUDE_CODE', 'OPENCODE_DISABLE_CLAUDE_CODE_PROMPT',
                         'OPENCODE_DISABLE_CLAUDE_CODE_SKILLS') if os.environ.get(k, '').lower() in {'1', 'true'}]
    for flag in flags:
        add('global', 'GAP', f'{flag} is set: OpenCode ignores Claude files', 'environment', f'unset {flag}')
    if (HOME / '.config/opencode/AGENTS.md').exists() and (HOME / '.claude/CLAUDE.md').exists():
        add('global', 'GAP', '~/.config/opencode/AGENTS.md hides ~/.claude/CLAUDE.md (OpenCode loads only the first)',
            '~/.config/opencode', 'remove it or make it the same file')

    sessions = session_folders(root, nested)
    for session in sessions:
        view = opencode_view(session)
        label = '.' if session == root else str(session.relative_to(root))
        for path in deeper_files(session, sessions, nested):
            if not instruction_covered(path, session, view):
                add('instructions', 'GAP', f'{path.relative_to(session)} (Claude loads it on first read there)', label,
                    'add a relative glob to opencode.json instructions (write does)')
        for kind, path in claude_files_for(session, root):
            if kind in ('global', 'CLAUDE.md'):
                if kind == 'CLAUDE.md' and (path.parent / 'AGENTS.md').exists():
                    add('instructions', 'CHECK', f'{path} sits beside an AGENTS.md', label,
                        'run `parity.py probe` to see which one OpenCode loads')
                continue
            if instruction_covered(path, session, view):
                continue
            add('instructions', 'GAP', f'{kind}: {path}', label, 'add to opencode.json instructions (write does)')
        if session != root and any(p.name == 'opencode.json' for p in [session / 'opencode.json'] if p.exists()):
            add('config', 'CHECK', f'{session}/opencode.json adds to (and may override) the root one', label, 'fold it into the root file')

    view = opencode_view(root)
    present = view['permissions']
    missing = [r for r in plan['config']['permissions'] if r not in present]
    for rule in missing[:15]:
        add('permissions', 'GAP', f"{rule['effect']} {rule['action']} {rule['resource']}", '.', 'write adds it')
    if len(missing) > 15:
        add('permissions', 'GAP', f'... and {len(missing) - 15} more rules', '.', 'write adds them')
    for effect, entry, source in plan['skipped']:
        if not entry.startswith(('WebFetch', 'WebSearch', 'Skill(', 'Agent', 'Task')):
            add('permissions', 'CLAUDE-ONLY', f'{effect} {entry}', str(source), 'no OpenCode equivalent; say it as a rule if it matters')

    texts = plugin_texts(root, view)
    bridged = any(BRIDGE_ID in t for t in texts.values())
    root_hooks = hooks_in(settings_files(root))
    for event, matcher, hook, source in root_hooks:
        name = script_name(hook.get('command', ''))
        if event == 'PreToolUse' and hook.get('type') == 'command':
            if bridged or any(name and name in t for t in texts.values()):
                continue
            add('hooks', 'GAP', f'PreToolUse [{matcher}] {name}', str(source), 'write adds the hook bridge plugin')
        else:
            add('hooks', 'CLAUDE-ONLY', f'{event} [{matcher}] {name}', str(source),
                'OpenCode runs no Claude hooks of this kind; keep it, or say the rule in an instruction file')
    root_set = {(e, m, json.dumps(h, sort_keys=True)) for e, m, h, _ in root_hooks}
    for folder in nested:
        for event, matcher, hook, source in hooks_in(settings_files(folder)):
            if (event, matcher, json.dumps(hook, sort_keys=True)) not in root_set:
                add('hooks', 'GAP', f'{event} [{matcher}] {script_name(hook.get("command", ""))} only in {folder.name}',
                    str(source), 'the bridge runs the root hooks; move it to the root settings')
    global_texts = plugin_texts(HOME, opencode_view(HOME))
    for event, matcher, hook, source in hooks_in(global_settings()):
        name = script_name(hook.get('command', ''))
        if event == 'PreToolUse' and any(name and name in t for t in global_texts.values()):
            continue
        status = 'PERSONAL' if event == 'PreToolUse' else 'CLAUDE-ONLY'
        add('global hooks', status, f'{event} [{matcher}] {name}', str(source),
            'port it as a plugin in ~/.config/opencode/plugins (personal config: ask first)' if status == 'PERSONAL' else 'Claude only')

    servers, sources = mcp_definitions(root, nested)
    for name in servers:
        if name not in view['servers']:
            add('mcp', 'GAP', f'server {name}', sources[name], 'write adds it')

    if (root / '.git').exists():
        for name in ('opencode.json', '.opencode'):
            if (root / name).exists():
                code, tracked = git(root, 'ls-files', '--', name)
                ignored = git(root, 'check-ignore', '-q', name)[0] == 0
                if tracked:
                    add('safety', 'GAP', f'{name} is tracked by git (it holds MCP credentials)', '.', 'untrack it; ask first')
                elif not ignored:
                    add('safety', 'GAP', f'{name} is not ignored by git', '.', 'write adds it to .git/info/exclude')

    wording = []
    for session in sessions:
        for _, path in instruction_files(session):
            for number, line in enumerate(path.read_text(errors='ignore').splitlines(), 1):
                hit = CLAUDE_ONLY_WORDING.search(line)
                if hit and not re.search(r'\b(in Claude|Claude only|Claude-only|Claude Code)\b', line, re.I):
                    wording.append((path, number, hit.group(0)))
    for path, number, word in wording[:20]:
        add('wording', 'CHECK', f'{path.name}:{number} names `{word}`', str(path.parent),
            'say "in Claude, ..." or give the OpenCode way')
    if len(wording) > 20:
        add('wording', 'CHECK', f'... and {len(wording) - 20} more lines', '', 'fix the first ones and rerun')
    for base in [root, *nested]:
        for kind in ('agents', 'commands'):
            folder = base / '.claude' / kind
            if folder.is_dir() and any(folder.iterdir()):
                add('other', 'CLAUDE-ONLY', f'.claude/{kind}/ ({len(list(folder.iterdir()))} files)', str(base),
                    'Claude only; port by hand to .opencode/' + kind + ' if OpenCode needs them')
    sandbox = any(read_json(p).get('sandbox') for p in settings_files(root))
    if sandbox:
        add('other', 'CLAUDE-ONLY', 'Claude sandbox settings', '.', 'OpenCode has no sandbox setting')
    return {'root': str(root), 'generators': [str(p) for p in generator_scripts(root)],
            'sessions': [str(s) for s in sessions], 'findings': findings}


def print_audit(report):
    findings = report['findings']
    counts = {s: sum(f['status'] == s for f in findings) for s in ('GAP', 'CHECK', 'CLAUDE-ONLY')}
    print(f"# OpenCode parity: {report['root']}\n")
    print(f"Sessions checked: {len(report['sessions'])}. GAP {counts['GAP']}, CHECK {counts['CHECK']}, "
          f"CLAUDE-ONLY {counts['CLAUDE-ONLY']}.")
    if report['generators']:
        print('\nThis project already generates opencode.json: ' + ', '.join(report['generators'])
              + '. Fix gaps in that generator, not with `write`.')
    for area in dict.fromkeys(f['area'] for f in findings):
        print(f'\n## {area}\n\n| Status | Item | Where | Fix |\n|---|---|---|---|')
        for f in (x for x in findings if x['area'] == area):
            print(f"| {f['status']} | {f['item']} | {f['where']} | {f['fix']} |")
    if not findings:
        print('\nNo differences found.')



def masked(config):
    copy = json.loads(json.dumps(config))
    for server in ((copy.get('mcp') or {}).get('servers') or {}).values():
        for key in ('environment', 'headers'):
            if key in server:
                server[key] = {k: '***' for k in server[key]}
    return copy


def outputs(root):
    plan = expected(root)
    files = {root / 'opencode.json': json.dumps(plan['config'], indent=2) + '\n'}
    if plan['hooks']:
        files[root / BRIDGE_DIR / 'index.js'] = BRIDGE_ASSET.read_text()
    return files, plan


def write(root, replace):
    generators = generator_scripts(root)
    if generators:
        raise SystemExit('Refused: this project already generates opencode.json with '
                         + ', '.join(map(str, generators)) + '. Change that generator instead.')
    files, _ = outputs(root)
    target = root / 'opencode.json'
    record = root / RECORD
    ours = record.exists() and target.exists() and \
        hashlib.sha256(target.read_bytes()).hexdigest() == read_json(record).get('opencode.json')
    if target.exists() and target.read_text() != files[target] and not (replace or ours):
        current = load_config(target)
        raise SystemExit(f'{target} exists and differs (keys: {", ".join(current)}). '
                         'Back it up, then rerun with --replace; anything personal belongs in ~/.config/opencode.')
    if (root / '.git').exists():
        for path in files:
            relative = str(path.relative_to(root))
            if git(root, 'ls-files', '--', relative)[1]:
                raise SystemExit(f'Refused: {relative} is tracked by git and would hold credentials.')
    changed = [p for p, text in files.items() if not p.exists() or p.read_text() != text]
    for path in changed:
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, 'w') as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(files[path])
        print(f'WRITE {path}')
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(json.dumps({'opencode.json': hashlib.sha256(files[target].encode()).hexdigest()}) + '\n')
    if (root / '.git').exists():
        exclude = Path(git(root, 'rev-parse', '--path-format=absolute', '--git-path', 'info/exclude')[1])
        text = exclude.read_text() if exclude.exists() else ''
        wanted = [line for line in ('/opencode.json', '/.opencode/') if line not in text.splitlines()]
        if wanted:
            block = '\n# opencode-parity: machine-local, holds MCP credentials\n' + '\n'.join(wanted) + '\n'
            exclude.parent.mkdir(parents=True, exist_ok=True)
            exclude.write_text(text.rstrip('\n') + ('\n' if text else '') + block)
            print(f'EXCLUDE {exclude}: ' + ' '.join(wanted))
    print(f'{len(changed)} file(s) changed. Restart OpenCode sessions (in T3: start a new thread).')
    print(f'Undo: delete {target} and {root / ".opencode"}, and the opencode-parity lines in .git/info/exclude.')



def probe(folders, root):
    if not shutil.which('opencode'):
        raise SystemExit('opencode is not on PATH')
    status = 0
    for folder in folders:
        result = subprocess.run(['opencode', 'run', PROBE_PROMPT], cwd=folder, capture_output=True, text=True, timeout=240)
        loaded = [real(line.strip()) for line in result.stdout.splitlines() if line.strip().startswith(('/', '~'))]
        wanted = [real(p) for _, p in claude_files_for(folder, root)]
        missing = [p for p in dict.fromkeys(wanted) if p not in loaded]
        extra = [p for p in dict.fromkeys(loaded) if p not in wanted]
        twice = sorted({str(p) for p in loaded if loaded.count(p) > 1})
        print(f'## {folder}\nOpenCode loaded {len(set(loaded))} file(s); Claude loads {len(set(wanted))} at start.')
        for path in missing:
            outside = not folder.resolve().is_relative_to(HOME) and not path.is_relative_to(folder.resolve())
            note = ' (outside HOME OpenCode stops at the git root)' if outside else ''
            print(f'MISSING {path}{note}')
        for path in extra:
            early = path.is_relative_to(folder.resolve())
            print(f'EARLY   {path} (Claude loads it on first read there)' if early else f'EXTRA   {path}')
        for path in twice:
            print(f'TWICE   {path}')
        if result.returncode or not loaded:
            print('Probe output:\n' + (result.stdout + result.stderr)[-800:])
        status |= bool(missing or result.returncode)
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=['audit', 'plan', 'write', 'probe'])
    parser.add_argument('dirs', nargs='*', type=Path)
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--replace', action='store_true')
    args = parser.parse_args()
    start = (args.dirs[0] if args.dirs else Path.cwd()).resolve()
    root = find_root(start)
    if args.command == 'audit':
        report = audit(root)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print_audit(report)
        return int(any(f['status'] == 'GAP' for f in report['findings']))
    if args.command == 'plan':
        files, plan = outputs(root)
        print(f'# Root: {root}\n# Would write: ' + ', '.join(str(p) for p in files))
        print(json.dumps(masked(plan['config']), indent=2))
        for effect, entry, source in plan['skipped']:
            print(f'# not converted: {effect} {entry} ({source})', file=sys.stderr)
        return 0
    if args.command == 'write':
        write(root, args.replace)
        return 0
    folders = args.dirs or [root, *[f for f in nested_folders(root) if (f / '.git').exists()]]
    return probe([f.resolve() for f in folders], root)


if __name__ == '__main__':
    sys.exit(main())

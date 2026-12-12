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
PROFILES = SKILL / 'references' / 'profiles'
OPENCODE_RECORD = SKILL / 'references' / 'opencode.json'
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
    """Where a session can start: the root and every nested Git repository that holds more than .git."""
    return [root, *[f for f in nested if (f / '.git').exists() and any(p.name != '.git' for p in f.iterdir())]]


def rule_paths(path):
    """The globs in a rule file's `paths:` front matter, or None when the rule always applies."""
    text = path.read_text(errors='ignore')
    if not text.startswith('---'):
        return None
    front = text.split('---', 2)[1]
    match = re.search(r'^paths:[ \t]*(.*)$', front, re.M)
    if not match:
        return None
    inline = match.group(1).strip()
    if inline:
        items = re.split(r'\s*,\s*', inline.strip('[]'))
    else:
        items = []
        for line in front[match.end():].split('\n')[1:]:
            item = re.match(r'^\s*-\s*(.+)$', line)
            if not item:
                break
            items.append(item.group(1))
    globs = [i.strip().strip('"\'') for i in items if i.strip().strip('"\'')]
    return globs or None


def glob_prefix(glob):
    """The fixed folders at the start of a glob: `a/b/**/*.ts` -> a/b."""
    fixed = []
    for part in Path(glob).parts:
        if any(c in part for c in '*?[{'):
            break
        fixed.append(part)
    return Path(*fixed) if fixed else Path('.')


def rule_sessions(path, owner, sessions):
    """The session folders a path-scoped rule applies to, or None when it applies to every session.

    The owner folder always counts: a session there can read any file the globs name."""
    globs = rule_paths(path)
    if globs is None:
        return None
    prefixes = [owner / glob_prefix(g) for g in globs]
    if any(p == owner for p in prefixes):
        return None
    applies = {owner}
    for session in sessions:
        if any(p.is_relative_to(session) or session.is_relative_to(p) for p in prefixes) and session.is_relative_to(owner):
            applies.add(session)
    return applies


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
    """Every instruction file Claude loads for a session started in session_dir, as (kind, path, when):
    `start` when the session starts, `read` for a path-scoped rule Claude adds on the first matching read."""
    chain = []
    folder = session_dir.resolve()
    while True:
        chain.append(folder)
        if folder == HOME or folder == folder.parent:
            break
        folder = folder.parent
    files = [('global', HOME / '.claude/CLAUDE.md', 'start')] if (HOME / '.claude/CLAUDE.md').exists() else []
    if (HOME / '.claude/rules').is_dir():
        files += [('global rules', p, 'start') for p in sorted((HOME / '.claude/rules').rglob('*.md'))]
    root = root.resolve()
    sessions = session_folders(root, nested_folders(root))
    for folder in reversed(chain[:-1] if chain[-1] == HOME else chain):
        for kind, path in instruction_files(folder):
            scope = rule_sessions(path, folder, sessions) if kind == '.claude/rules' else None
            if scope is None:
                files.append((kind, path, 'start'))
            elif session_dir.resolve() in scope:
                files.append((kind, path, 'read'))
    for _, path, when in list(files):
        files += [('@import', target, when) for target in import_targets(path)]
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
    overrides = skill_overrides(settings + global_settings())
    denied = {r['resource'] for r in overrides if r['effect'] == 'deny'}
    skills = [{'action': 'skill', 'resource': n, 'effect': 'ask'}
              for n in manual_skills(skill_dirs(root, nested)) if n not in denied]
    for rule in overrides:
        if rule not in skills:
            skills.append(rule)
    # Files that apply to every session under the root go in by absolute path: global rules, the folders
    # above the root and the root itself. OpenCode finds every CLAUDE.md on its own.
    sessions = session_folders(root, nested)
    instructions, nested_instructions = [], {}
    if (HOME / '.claude/rules').is_dir():
        instructions += [str(p) for p in sorted((HOME / '.claude/rules').rglob('*.md'))]
    above, folder = [], root.parent
    while folder != HOME and folder != folder.parent:
        above.insert(0, folder)
        folder = folder.parent
    for folder in above:
        instructions += [str(p) for k, p in instruction_files(folder) if k != 'CLAUDE.md']
    # A root rule with `paths:` Claude adds only on a matching read. OpenCode has no such trigger, so the
    # rule goes where its paths can be read: the root session through an entry relative to the folder
    # OpenCode starts in (it resolves nowhere else), each nested repository its paths reach through that
    # repository's own opencode.json, whose instructions OpenCode adds to the root's.
    for kind, path in instruction_files(root):
        if kind == 'CLAUDE.md':
            continue
        scope = rule_sessions(path, root, sessions) if kind == '.claude/rules' else None
        if scope is None:
            instructions.append(str(path))
            continue
        instructions.append(str(path.relative_to(root)))
        for session in scope - {root}:
            nested_instructions.setdefault(session, []).append(str(path))
    # Each nested session folder's own files, by an entry relative to the folder OpenCode starts in.
    # Files further down are loaded by Claude on the first read there; OpenCode does that only for
    # CLAUDE.md, so a relative glob loads them when the session starts instead.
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
    nested_configs = {session: {'$schema': SCHEMA, 'instructions': entries}
                      for session, entries in sorted(nested_instructions.items())}
    return {'config': config, 'nested': nested, 'nested_configs': nested_configs, 'skipped': skipped,
            'hooks': bool(hooks)}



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
    ours = set(read_json(root / RECORD))
    uncovered, beside_agents = {}, set()
    for session in sessions:
        view = opencode_view(session)
        label = '.' if session == root else str(session.relative_to(root))
        for path in deeper_files(session, sessions, nested):
            if not instruction_covered(path, session, view):
                uncovered.setdefault((path, 'on first read'), []).append(label)
        for kind, path, when in claude_files_for(session, root):
            if kind in ('global', 'CLAUDE.md'):
                if kind == 'CLAUDE.md' and (path.parent / 'AGENTS.md').exists():
                    beside_agents.add(path)
                continue
            if not instruction_covered(path, session, view):
                uncovered.setdefault((path, 'at start' if when == 'start' else 'on a matching read'), []).append(label)
        nested_config = session / 'opencode.json'
        if session != root and nested_config.exists() and str(nested_config.relative_to(root)) not in ours:
            add('config', 'CHECK', f'{nested_config} adds to the root one and was not written by this skill', label,
                'fold it into Claude\'s files, or keep it on purpose')
    for path in sorted(beside_agents):
        add('instructions', 'CHECK', f'{path} sits beside an AGENTS.md', '', 'run `parity.py probe` to see which one OpenCode loads')
    for (path, when), labels in uncovered.items():
        shown = str(path.relative_to(root)) if path.is_relative_to(root) else str(path)
        add('instructions', 'GAP', f'{shown} (Claude loads it {when})', ', '.join(labels),
            'write adds it to opencode.json instructions')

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
    upgrade = version_finding(installed_opencode(), read_json(OPENCODE_RECORD))
    if upgrade:
        findings.append(upgrade)
    generators = generator_scripts(root)
    profile = load_profile(root)
    if profile:
        findings = apply_profile(findings, profile, generators, root)
    return {'root': str(root), 'generators': [str(p) for p in generators], 'profile': profile,
            'sessions': [str(s) for s in sessions], 'findings': findings}


def load_profile(root, folder=PROFILES):
    """The profile in references/profiles/ whose root is this project root, or None."""
    for path in sorted(folder.glob('*.json')):
        profile = read_json(path)
        if real(Path(str(profile.get('root', ''))).expanduser()) == real(root):
            return {**profile, 'file': path.name}
    return None


def apply_profile(findings, profile, generators, root):
    """Judge the findings against the project's own decisions. A GAP is never accepted: it stays open
    whatever the profile says, so a profile can quiet a known difference but never hide a missing rule."""
    result = []
    used = set()
    for f in findings:
        entries = [i for i, a in enumerate(profile.get('accepted') or [])
                   if a.get('area') == f['area'] and a.get('match') and a['match'] in f['item']]
        used.update(entries)
        if not entries:
            result.append(f)
        elif f['status'] == 'GAP':
            result.append(f)
            result.append({'area': 'profile', 'status': 'CHECK', 'item': f"profile accepts a GAP: {f['item']}",
                           'where': profile.get('file', ''), 'fix': 'a GAP cannot be accepted; fix it or drop the entry'})
        elif f['status'] in ('CHECK', 'CLAUDE-ONLY'):
            entry = profile['accepted'][entries[0]]
            result.append({**f, 'status': 'ACCEPTED', 'fix': f"{entry.get('reason', '')} ({entry.get('decided', 'no date')})"})
        else:
            result.append(f)
    for i, entry in enumerate(profile.get('accepted') or []):
        if i not in used:
            result.append({'area': 'profile', 'status': 'CHECK', 'item': f"accepted `{entry.get('match')}` is no longer found",
                           'where': profile.get('file', ''), 'fix': 'remove it from the profile'})
    route = profile.get('route')
    if route == 'write' and generators:
        result.append({'area': 'profile', 'status': 'CHECK', 'item': 'profile route is write, but a script writes opencode.json',
                       'where': ', '.join(str(g) for g in generators), 'fix': 'set route to generator, or remove the script'})
    if route == 'generator':
        found = {real(g) for g in generators}
        for script in profile.get('generator') or []:
            if real(root / script) not in found:
                result.append({'area': 'profile', 'status': 'CHECK', 'item': f'profile generator {script} is missing',
                               'where': profile.get('file', ''), 'fix': 'update the profile route'})
    return result


def version_finding(installed, record):
    """A CHECK when the installed OpenCode is not the version references/how-opencode-loads.md was checked on."""
    if not installed:
        return None
    match = re.search(r'\d+\.\d+\.\d+', installed)
    version = match.group(0) if match else installed.strip()
    if version == record.get('checked_version'):
        return None
    return {'area': 'global', 'status': 'CHECK',
            'item': f"OpenCode {version} installed; the loading facts were checked on {record.get('checked_version')}",
            'where': 'references/opencode.json',
            'fix': 'rerun probe and the bridge test, recheck how-opencode-loads.md, then update references/opencode.json'}


def installed_opencode():
    if not shutil.which('opencode'):
        return None
    result = subprocess.run(['opencode', '--version'], capture_output=True, text=True, timeout=30)
    return result.stdout.strip() or None if result.returncode == 0 else None


def probe_note(path, profile):
    """The reason a profile gives for keeping this probe line, or None."""
    for entry in (profile or {}).get('probe_accepted') or []:
        if entry.get('match') and entry['match'] in str(path):
            return entry.get('reason', '')
    return None


def print_audit(report):
    findings = report['findings']
    counts = {s: sum(f['status'] == s for f in findings) for s in ('GAP', 'CHECK', 'CLAUDE-ONLY', 'ACCEPTED')}
    print(f"# OpenCode parity: {report['root']}\n")
    print(f"Sessions checked: {len(report['sessions'])}. GAP {counts['GAP']}, CHECK {counts['CHECK']}, "
          f"CLAUDE-ONLY {counts['CLAUDE-ONLY']}, ACCEPTED {counts['ACCEPTED']}.")
    profile = report.get('profile')
    if not profile:
        print('\nNo profile for this project in references/profiles/: every difference is judged by the generic rules.')
    elif profile.get('route') == 'generator':
        print(f"\nProfile {profile['file']}: route generator. Fix gaps in "
              f"{', '.join(profile.get('generator') or [])}, then run `{profile.get('regenerate', '?')}` "
              f"and `{profile.get('verify', '?')}`; `write` refuses here.")
    else:
        print(f"\nProfile {profile['file']}: route {profile.get('route')}.")
    if report['generators'] and not (profile and profile.get('route') == 'generator'):
        print('\nThis project already generates opencode.json: ' + ', '.join(report['generators'])
              + '. Fix gaps in that generator, not with `write`.')
    for area in dict.fromkeys(f['area'] for f in findings):
        print(f'\n## {area}\n\n| Status | Item | Where | Fix |\n|---|---|---|---|')
        for f in (x for x in findings if x['area'] == area):
            print(f"| {f['status']} | {f['item']} | {f['where']} | {f['fix']} |")
    if not findings:
        print('\nNo differences found.')



def masked(config):
    """The config with every value that could hold a secret replaced: environment, headers, command
    arguments and URL queries."""
    copy = json.loads(json.dumps(config))
    for server in ((copy.get('mcp') or {}).get('servers') or {}).values():
        for key in ('environment', 'headers'):
            if key in server:
                server[key] = {k: '***' for k in server[key]}
        if len(server.get('command') or []) > 1:
            server['command'] = [server['command'][0], f'*** {len(server["command"]) - 1} argument(s)']
        if '?' in server.get('url', ''):
            server['url'] = server['url'].split('?', 1)[0] + '?***'
    return copy


def outputs(root):
    """Every file write produces, keyed by path, and the repository each one belongs to."""
    plan = expected(root)
    files = {root / 'opencode.json': json.dumps(plan['config'], indent=2) + '\n'}
    if plan['hooks']:
        files[root / BRIDGE_DIR / 'index.js'] = BRIDGE_ASSET.read_text()
    for session, config in plan['nested_configs'].items():
        files[session / 'opencode.json'] = json.dumps(config, indent=2) + '\n'
    hashes = {str(p.relative_to(root)): hashlib.sha256(t.encode()).hexdigest()
              for p, t in files.items() if p.name == 'opencode.json'}
    files[root / RECORD] = json.dumps(hashes, indent=2) + '\n'
    return files, plan


def owning_repo(path, root):
    """The Git repository a generated file sits in: the nested repository for a nested opencode.json."""
    return path.parent if path.name == 'opencode.json' and path.parent != root else root


def add_exclude(repo, lines):
    exclude = Path(git(repo, 'rev-parse', '--path-format=absolute', '--git-path', 'info/exclude')[1])
    text = exclude.read_text() if exclude.exists() else ''
    wanted = [line for line in lines if line not in text.splitlines()]
    if wanted:
        block = '\n# opencode-parity: machine-local, may hold MCP credentials\n' + '\n'.join(wanted) + '\n'
        exclude.parent.mkdir(parents=True, exist_ok=True)
        exclude.write_text(text.rstrip('\n') + ('\n' if text else '') + block)
        print(f'EXCLUDE {exclude}: ' + ' '.join(wanted))


def write(root, replace):
    generators = generator_scripts(root)
    if generators:
        raise SystemExit('Refused: this project already generates opencode.json with '
                         + ', '.join(map(str, generators)) + '. Change that generator instead.')
    files, _ = outputs(root)
    recorded = read_json(root / RECORD)

    def ours(path):
        key = str(path.relative_to(root))
        return path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == recorded.get(key)

    for path, text in files.items():
        if path.name == 'opencode.json' and path.exists() and path.read_text() != text and not (replace or ours(path)):
            raise SystemExit(f'{path} exists, differs and was not written by this skill (keys: '
                             f'{", ".join(load_config(path))}). Back it up, then rerun with --replace; anything '
                             'personal belongs in ~/.config/opencode.')
        repo = owning_repo(path, root)
        if (repo / '.git').exists() and git(repo, 'ls-files', '--', str(path.relative_to(repo)))[1]:
            raise SystemExit(f'Refused: {path} is tracked by git; generated files stay machine-local.')
    stale = [root / key for key in recorded
             if key != 'opencode.json' and root / key not in files and ours(root / key)]
    changed = [p for p, text in files.items() if not p.exists() or p.read_text() != text]
    for path in changed:
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, 'w') as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(files[path])
        print(f'WRITE {path}')
    for path in stale:
        path.unlink()
        print(f'REMOVE {path} (no longer needed)')
    if (root / '.git').exists():
        add_exclude(root, ['/opencode.json', '/.opencode/'])
    for path in files:
        repo = owning_repo(path, root)
        if repo != root and (repo / '.git').exists():
            add_exclude(repo, ['/opencode.json'])
    print(f'{len(changed) + len(stale)} file(s) changed. Restart OpenCode sessions (in T3: start a new thread).')
    nested = [str(p) for p in files if p.name == 'opencode.json' and p.parent != root]
    print(f'Undo: delete {root / "opencode.json"} and {root / ".opencode"}'
          + (', ' + ', '.join(nested) if nested else '')
          + ', and the opencode-parity lines in each .git/info/exclude.')



def probe(folders, root):
    if not shutil.which('opencode'):
        raise SystemExit('opencode is not on PATH')
    profile = load_profile(root)
    status = 0
    for folder in folders:
        result = subprocess.run(['opencode', 'run', PROBE_PROMPT], cwd=folder, capture_output=True, text=True, timeout=240)
        loaded = [real(line.strip()) for line in result.stdout.splitlines() if line.strip().startswith(('/', '~'))]
        claude = claude_files_for(folder, root)
        at_start = list(dict.fromkeys(real(p) for _, p, when in claude if when == 'start'))
        on_read = list(dict.fromkeys(real(p) for _, p, when in claude if when == 'read'))
        missing = [p for p in at_start + on_read if p not in loaded]
        extra = [p for p in dict.fromkeys(loaded) if p not in at_start]
        twice = sorted({str(p) for p in loaded if loaded.count(p) > 1})
        print(f'## {folder}\nOpenCode loaded {len(set(loaded))} file(s) at start. Claude loads {len(at_start)} '
              f'at start and {len(on_read)} path-scoped rule(s) on a matching read.')
        for path in missing:
            outside = not folder.resolve().is_relative_to(HOME) and not path.is_relative_to(folder.resolve())
            note = ' (outside HOME OpenCode stops at the git root)' if outside else ''
            print(f'MISSING {path}{note}')
        for path in extra:
            note = probe_note(path, profile)
            if note is not None:
                print(f'ACCEPTED {path} ({note})')
            elif path in on_read:
                print(f'EARLY   {path} (Claude loads it on a matching read)')
            elif path.is_relative_to(folder.resolve()):
                print(f'EARLY   {path} (Claude loads it on first read there)')
            else:
                print(f'EXTRA   {path}')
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

#!/usr/bin/env python3
"""Find every file that tells a coding agent how to behave in a project, fingerprint it, and find mechanical conflicts.

  rules_inventory.py discover ROOT            list the rule sources, a settings summary and the alignment findings
  rules_inventory.py check PAGE [--root ROOT] compare the page's sources block with the files now: changed, added,
                                              removed, and the page sections that read them
  rules_inventory.py stamp PAGE [--root ROOT] rewrite the page's sources block with today's date and current hashes,
                                              keeping its section map

Prints one JSON value. Never prints file contents. Files that hold credentials (.mcp.json, .env*) are listed by
name only: never opened, never hashed.
"""
import argparse
import datetime
import fnmatch
import hashlib
import json
import re
import sys
from pathlib import Path

HOME = Path.home()
BLOCK_ID = 'agent-workflow-sources'
BLOCK_RE = re.compile(r'(<script type="application/json" id="' + BLOCK_ID + r'">)(.*?)(</script>)', re.S)

# Relative to the project root, and to each nested repository (a folder with its own .git) one level down.
PROJECT_PATTERNS = [
    'CLAUDE.md', 'CLAUDE.local.md', 'AGENTS.md', 'AGENTS.local.md', 'GEMINI.md', '.cursorrules',
    '.claude/rules/**/*.md', '.claude/settings.json', '.claude/settings.local.json', '.claude/launch.json',
    '.claude/hooks/*', '.claude/skills/*/SKILL.md', '.claude/agents/*.md', '.claude/commands/*.md',
    '.github/copilot-instructions.md', 'opencode.json', '.mcp.json',
]
# Only in the project root.
ROOT_PATTERNS = ['repo-rules/**/*.md', 'repo-rules/**/*.py', 'repo-rules/**/*.txt', 'repo-rules/**/pre-commit',
                 'repo-rules/**/commit-msg', 'docs/readme-docs/README.md', 'scripts/agent-policy/*.py']
GLOBAL_FILES = ['.claude/CLAUDE.md', '.claude/settings.json', '.claude/hooks/*', '.agents/AGENTS.md']
NAME_ONLY = re.compile(r'(^|/)(\.mcp\.json|\.env[^/]*)$')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def memory_dir(root):
    slug = str(root.resolve()).replace('/', '-')
    return HOME / '.claude' / 'projects' / slug / 'memory'


def nested_repos(root):
    return sorted(p for p in root.iterdir() if p.is_dir() and (p / '.git').exists() and not p.name.startswith('.'))


def discover_files(root):
    """Return {key: Path}. Keys are root-relative, or ~/... for global files."""
    found = {}

    def add(base, pattern, prefix):
        for p in sorted(base.glob(pattern)):
            if p.is_file() and not p.name.startswith('.DS_Store') and '__pycache__' not in p.parts:
                found[prefix + str(p.relative_to(base))] = p

    for pattern in PROJECT_PATTERNS + ROOT_PATTERNS:
        add(root, pattern, '')
    for repo in nested_repos(root):
        for pattern in PROJECT_PATTERNS:
            add(repo, pattern, repo.name + '/')
    for pattern in GLOBAL_FILES:
        add(HOME, pattern, '~/')
    mem = memory_dir(root) / 'MEMORY.md'
    if mem.is_file():
        found['~/' + str(mem.relative_to(HOME))] = mem
    return found


def fingerprint(files):
    out = {}
    for key, path in files.items():
        if NAME_ONLY.search(key):
            out[key] = 'name-only'
            continue
        target = path.resolve()  # a symlinked rule file is fingerprinted by what it points at
        out[key] = sha(target) if target.is_file() else 'missing'
    return out


def load_json(path):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def settings_summary(root):
    summary = {}
    for label, path in (('project', root / '.claude/settings.json'), ('global', HOME / '.claude/settings.json')):
        data = load_json(path)
        if not data:
            continue
        perms = data.get('permissions', {})
        hooks = []
        for event, groups in (data.get('hooks') or {}).items():
            for group in groups:
                for hook in group.get('hooks', []):
                    hooks.append({'event': event, 'matcher': group.get('matcher', ''), 'command': hook.get('command', '')})
        auto = data.get('autoMode') or {}
        summary[label] = {
            'defaultMode': perms.get('defaultMode'),
            'allow': perms.get('allow', []), 'ask': perms.get('ask', []), 'deny': perms.get('deny', []),
            'hooks': hooks,
            'sandbox_enabled': (data.get('sandbox') or {}).get('enabled'),
            'autoMode_soft_deny': [x for x in auto.get('soft_deny', []) if x != '$defaults'],
            'autoMode_hard_deny': [x for x in auto.get('hard_deny', []) if x != '$defaults'],
            'autoMode_allow': [x for x in auto.get('allow', []) if x != '$defaults'],
        }
    mcp = root / '.mcp.json'
    summary['mcp_json_present'] = mcp.exists()
    return summary


def rule_texts(files):
    texts, seen = {}, set()
    for key, path in files.items():
        target = path.resolve()
        if key.endswith('.md') and not NAME_ONLY.search(key) and target.is_file() and target not in seen:
            seen.add(target)  # a rules symlink and its master are read once
            texts[key] = target.read_text(encoding='utf-8', errors='replace')
    return texts


PATH_RE = re.compile(r'`((?:\.{0,2}/)?(?:[\w.-]+/)+[\w.-]+\.(?:md|py|sh|json|js|ts|yml|yaml|txt|html))`')


def alignment(root, files, summary):
    findings = []
    texts = rule_texts(files)
    written = '\n'.join(t for k, t in texts.items() if not k.startswith('~/.claude/projects'))
    bases = [root] + nested_repos(root) + sorted(p for p in (HOME / '.claude/skills').glob('*') if p.is_dir())

    # 1. A branch prefix the permission layer relies on, which the written rules never name.
    for label in ('project', 'global'):
        s = summary.get(label) or {}
        prefixes = set()
        for line in s.get('autoMode_soft_deny', []) + s.get('allow', []):
            for m in re.finditer(r'(?:start(?:s|ing)? with|-c|-b)\s+`?([a-z][\w-]*/)\*?', line):
                prefixes.add(m.group(1))
        for prefix in sorted(prefixes):
            if prefix + '<' not in written and prefix + '*' not in written:
                findings.append({'kind': 'branch-prefix', 'level': 'conflict', 'where': f'{label} settings',
                                 'detail': f'permissions free git writes only on `{prefix}` branches, but no rule file '
                                           f'tells agents to name branches `{prefix}<topic>`'})

    # 2. Paths named in rule files that do not exist.
    for key, text in texts.items():
        if key.startswith('~/'):
            continue
        here = [files[key].resolve().parent, files[key].resolve().parent.parent]
        for path in sorted(set(PATH_RE.findall(text))):
            if any(c in path for c in '<>*{}$'):
                continue
            if not any((b / path).exists() for b in here + bases):
                findings.append({'kind': 'missing-path', 'level': 'check', 'where': key,
                                 'detail': f'names `{path}`, found in no repository, global skill or the file\'s own folder'})

    # 3. Hooks whose script is gone.
    for label in ('project', 'global'):
        for hook in (summary.get(label) or {}).get('hooks', []):
            cmd = hook['command'].replace('$CLAUDE_PROJECT_DIR', str(root)).replace('~', str(HOME))
            for token in re.findall(r'[\w./-]+\.(?:py|sh|js)', cmd):
                if token.startswith('/') and not Path(token).exists():
                    findings.append({'kind': 'missing-hook', 'level': 'conflict', 'where': f'{label} settings',
                                     'detail': f'hook on {hook["matcher"] or hook["event"]} runs `{token}`, which does not exist'})

    # 4. A local settings file next to a shared one: its entries apply on this machine only.
    for key in files:
        if key.endswith('.claude/settings.local.json'):
            findings.append({'kind': 'local-settings', 'level': 'check', 'where': key,
                             'detail': 'machine-local permissions; anything in it is invisible to other machines and to the page'})

    # 5. Machine-local guards: hooks outside the project protect only this machine.
    for hook in (summary.get('global') or {}).get('hooks', []):
        findings.append({'kind': 'machine-local-guard', 'level': 'note', 'where': '~/.claude/settings.json',
                         'detail': f'global hook on {hook["matcher"] or hook["event"]}: `{hook["command"]}` protects this machine only'})

    # 6. Allow entries for actions the written rules say to ask about every time.
    project = summary.get('project') or {}
    for word, pattern in (('git push', r'Bash\(git (?:-C \* )?push'), ('gh pr create', r'Bash\(gh pr create')):
        allowed = [a for a in project.get('allow', []) if re.match(pattern, a)]
        narrowed = [a for a in project.get('ask', []) + project.get('deny', [])
                    if word.split()[-1] in a and re.search(r'\b(dev|main|master|stag|production)\b', a)]
        if allowed and not narrowed and re.search(r'(?i)ask every time[\s\S]{0,400}' + re.escape(word.split()[0]), written):
            findings.append({'kind': 'allowed-but-ask', 'level': 'check', 'where': '.claude/settings.json',
                             'detail': f'`{word}` runs without a prompt ({", ".join(allowed)}); rules that say to ask before '
                                       'some of these rely on judgment alone'})
    return findings


def read_block(page):
    html = page.read_text(encoding='utf-8')
    m = BLOCK_RE.search(html)
    if not m:
        return html, None
    return html, json.loads(m.group(2))


def tracked_files(root, block):
    """The discovered rule files plus the block's `extra` list: root-relative docs the page also read."""
    files = discover_files(root)
    for rel in block.get('extra', []):
        files[rel] = root / rel
    return files


def section_hits(sections, keys):
    hits = {}
    for name, globs in (sections or {}).items():
        matched = sorted(k for k in keys for g in globs if fnmatch.fnmatch(k, g))
        if matched:
            hits[name] = sorted(set(matched))
    return hits


def cmd_discover(root):
    files = discover_files(root)
    summary = settings_summary(root)
    out = {'root': str(root), 'repos': [r.name for r in nested_repos(root)],
           'memory': str(memory_dir(root)), 'files': fingerprint(files),
           'settings': summary, 'alignment': alignment(root, files, summary)}
    print(json.dumps(out, indent=1))


def cmd_check(page, root):
    _, block = read_block(page)
    if block is None:
        print(json.dumps({'error': f'no <script id="{BLOCK_ID}"> block in {page}: run stamp after writing the page'}))
        return 1
    root = root or Path(block['root'])
    now = fingerprint(tracked_files(root, block))
    old = block.get('files', {})
    changed = sorted(k for k in now if k in old and now[k] != old[k])
    added = sorted(k for k in now if k not in old)
    removed = sorted(k for k in old if k not in now)
    touched = changed + added + removed
    out = {'generated': block.get('generated'), 'changed': changed, 'added': added, 'removed': removed,
           'stale_sections': section_hits(block.get('sections'), touched),
           'unmapped': sorted(k for k in touched if not section_hits(block.get('sections'), [k])),
           'up_to_date': not touched}
    print(json.dumps(out, indent=1))
    return 0


def cmd_stamp(page, root):
    html, block = read_block(page)
    if block is None:
        print(json.dumps({'error': f'add an empty <script type="application/json" id="{BLOCK_ID}">{{}}</script> to the page first'}))
        return 1
    root = (root or Path(block.get('root', '.'))).resolve()
    block.update({'generated': datetime.date.today().isoformat(), 'root': str(root),
                  'files': fingerprint(tracked_files(root, block))})
    block.setdefault('sections', {})
    body = json.dumps(block, indent=1).replace('</', '<\\/')
    html = BLOCK_RE.sub(lambda m: m.group(1) + body + m.group(3), html, count=1)
    page.write_text(html, encoding='utf-8')
    print(json.dumps({'stamped': str(page), 'files': len(block['files']), 'sections': len(block['sections'])}))
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    d = sub.add_parser('discover'); d.add_argument('root', type=Path)
    for name in ('check', 'stamp'):
        p = sub.add_parser(name); p.add_argument('page', type=Path); p.add_argument('--root', type=Path)
    a = ap.parse_args()
    if a.cmd == 'discover':
        return cmd_discover(a.root.resolve())
    return {'check': cmd_check, 'stamp': cmd_stamp}[a.cmd](a.page, a.root.resolve() if a.root else None)


if __name__ == '__main__':
    sys.exit(main() or 0)

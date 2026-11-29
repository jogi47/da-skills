#!/usr/bin/env python3
"""Find where agents stop for permission in one project, from its Claude Code transcripts.

Every tool result in a Claude Code transcript (~/.claude/projects/<sanitised-cwd>/*.jsonl) carries a
`permissionDecision` record saying who let the call run or stopped it: a settings rule, the permission
mode, the auto-mode classifier, a hook, a safety check, or the user at a prompt. This script reads those
records for one project (the folder itself, folders inside it and its worktrees) and prints:

- PROMPTED: calls the user had to answer at a prompt, with how often they said yes and no;
- BLOCKED: calls the auto-mode classifier, a safety check, a hook or a rule refused, which usually ended
  in the agent asking the user in chat instead.

Rows are grouped by a signature (a Bash command's first words, or the tool name) and annotated with the
settings rule that caused the stop, when one matches. Standard library only; read-only.

Usage:
  python3 scan_prompts.py [--project DIR] [--since YYYY-MM-DD] [--limit N] [--ledger FILE]
                          [--json OUT] [--examples N] [--min N]

--ledger points at the JSON file this skill keeps between runs; rows already decided there are marked
so they are not proposed again without new evidence.
"""
import argparse
import collections
import datetime as dt
import glob
import json
import os
import re
import sys
from pathlib import Path

HOME = Path.home()
PROJECTS = HOME / '.claude' / 'projects'
TRIVIAL = {'cd', 'echo', 'printf', 'true', 'false', 'sleep', 'set', 'export', 'local', 'return', 'exit',
           'cat', 'head', 'tail', 'wc', 'sort', 'uniq', 'grep', 'rg', 'sed', 'awk', 'tr', 'cut', 'jq',
           'ls', 'test', '[', 'then', 'fi', 'do', 'done', 'else', 'for', 'while', 'if', '{', '}', '(', ')'}
SECRETISH = re.compile(r'(?i)(password|passwd|secret|token|apikey|api_key|authorization|bearer)([=: ]+)\S+')
LONGTOKEN = re.compile(r'\b[A-Za-z0-9_\-]{32,}\b')


def sanitise(path):
    return re.sub(r'[^A-Za-z0-9]', '-', str(path))


def transcript_dirs(project):
    key = sanitise(project.resolve())
    return sorted(d for d in PROJECTS.glob('*') if d.is_dir() and (d.name == key or d.name.startswith(key + '-')))


def redact(text):
    text = SECRETISH.sub(lambda m: m.group(1) + m.group(2) + '<redacted>', text)
    return LONGTOKEN.sub('<id>', text)


def flatten(command):
    """Drop heredoc bodies and quoted text so code passed to an interpreter is not split as shell."""
    command = re.sub(r"<<-?\s*['\"]?(\w+)['\"]?.*?\n.*?\n\1\b", '<<HEREDOC', command, flags=re.S)
    command = re.sub(r'"(?:\\.|[^"\\])*"', '"…"', command, flags=re.S)
    return re.sub(r"'[^']*'", "'…'", command, flags=re.S)


def parts_of(command):
    return [p.strip() for p in re.split(r'\|\||&&|;|\||\n', flatten(command)) if p.strip()]


READ_ONLY_GIT = {'status', 'log', 'diff', 'show', 'branch', 'rev-parse', 'ls-files', 'blame', 'remote',
                 'merge-base', 'describe', 'cat-file', 'for-each-ref', 'reflog', 'shortlog', 'config'}


def lead(part):
    """A simple command's leading words, or None for shell plumbing and plain read-only tools."""
    words = part.strip().split()
    while words and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*=\S*', words[0]):
        words = words[1:]  # VAR=value prefixes
    while words and words[0] in ('sudo', 'time', 'nohup', 'command', 'exec'):
        words = words[1:]
    if words and words[0] == 'timeout' and len(words) > 2:
        words = words[2:]
    if not words or words[0] in TRIVIAL or words[0].startswith('#'):
        return None
    if words[0] == 'git' and len(words) > 3 and words[1] == '-C':
        return 'git -C * ' + words[3]
    if words[0] == 'git' and len(words) > 1:
        return 'git ' + words[1]
    return ' '.join([w for w in words[:3] if not w.startswith('-')][:2] or words[:1])


def is_read_only(sig):
    words = sig.split()
    return len(words) > 1 and words[0] == 'git' and words[-1] in READ_ONLY_GIT


def attribute(rules, command):
    """The signatures a Bash stop belongs to: parts an ask or deny rule hits first, then parts that no
    allow rule covers and that are not plainly read-only, then the first real part."""
    parts = [(p, lead(p)) for p in parts_of(command)]
    parts = [(p, s) for p, s in parts if s]
    if not parts:
        return ['(shell builtins only)']
    effects = [(current(rules, 'Bash', p)[0], s) for p, s in parts]
    for wanted in (('deny', 'ask'), ('none',)):
        hit = [s for e, s in effects if e in wanted and not (e == 'none' and is_read_only(s))]
        if hit:
            return list(dict.fromkeys(hit))
    return [parts[0][1]]


def glob_rule(pattern):
    return re.compile('^' + '.*'.join(re.escape(p) for p in pattern.split('*')) + '$', re.S)


def load_rules(project):
    files = [HOME / '.claude' / 'settings.json', project / '.claude' / 'settings.json',
             project / '.claude' / 'settings.local.json']
    rules = []
    for f in files:
        try:
            perms = json.loads(f.read_text()).get('permissions') or {}
        except (OSError, ValueError):
            continue
        for effect in ('deny', 'ask', 'allow'):
            for entry in perms.get(effect) or []:
                m = re.fullmatch(r'Bash\((.*)\)', entry, re.S)
                if m:
                    rules.append((effect, entry, glob_rule(m.group(1).replace(':*', ' *')), f))
                else:
                    rules.append((effect, entry, None, f))
    return rules


def tool_matches(entry, name):
    # `mcp__server` (no tool part) covers every tool of that server, as `mcp__server__*` does.
    return (entry == name or (entry.endswith('*') and name.startswith(entry[:-1]))
            or (entry.startswith('mcp__') and entry.count('__') == 1 and name.startswith(entry + '__')))


def current(rules, name, command):
    """What today's settings say about this call: (effect, rule). effect is deny, ask, allow or none.

    deny beats ask beats allow; a compound command is allowed only when every part is."""
    if name != 'Bash':
        for effect in ('deny', 'ask', 'allow'):
            for eff, entry, rx, _ in rules:
                if eff == effect and rx is None and tool_matches(entry, name):
                    return effect, entry
        return 'none', ''
    parts = parts_of(command) or [command.strip()]
    for effect in ('deny', 'ask'):
        for eff, entry, rx, _ in rules:
            if eff == effect and rx is not None and any(rx.match(p) for p in parts):
                return effect, entry
    allows = [(entry, rx) for eff, entry, rx, _ in rules if eff == 'allow' and rx is not None]
    hits = [next((e for e, rx in allows if rx.match(p)), None) or
            ('(read-only)' if p.split()[0] in TRIVIAL else None) for p in parts]
    if all(hits):
        return 'allow', hits[0]
    return 'none', ''


def classify(pd):
    source, reason, decision = pd.get('source') or '', pd.get('reasonType'), pd.get('decision')
    if source.startswith('user') and not (source == 'user_permanent' and reason == 'rule'):
        return 'PROMPTED', decision
    if decision == 'reject':
        return 'BLOCKED', reason or source or 'unknown'
    if decision == 'accept' and reason == 'classifier':
        return 'AUTO_OK', 'classifier'  # allowed, but only after an auto-mode classifier call (latency)
    return None, None


def signature(rules, name, inp):
    if name == 'Bash':
        return attribute(rules, inp.get('command', '')), bool(inp.get('dangerouslyDisableSandbox'))
    if name in ('Edit', 'Write', 'MultiEdit', 'NotebookEdit', 'Read'):
        path = inp.get('file_path') or inp.get('notebook_path') or ''
        return [f'{name} {re.sub(str(HOME), "~", path)}'], False
    if name == 'Artifact':
        return [f'Artifact {inp.get("action") or "publish"}'], False
    return [name], False


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--project', default=os.getcwd())
    ap.add_argument('--since', help='only sessions modified on or after this date (YYYY-MM-DD)')
    ap.add_argument('--limit', type=int, default=600, help='most recent transcripts to read (default 600)')
    ap.add_argument('--ledger', help='JSON ledger of earlier decisions, keyed by signature')
    ap.add_argument('--json', help='also write the rows as JSON here')
    ap.add_argument('--examples', type=int, default=2)
    ap.add_argument('--min', type=int, default=1, help='hide rows seen fewer times than this')
    ap.add_argument('--top', type=int, default=40, help='rows to show in the AUTO_OK table (default 40)')
    args = ap.parse_args()

    project = Path(args.project).expanduser().resolve()
    dirs = transcript_dirs(project)
    if not dirs:
        sys.exit(f'No transcripts under {PROJECTS} for {project} (looked for {sanitise(project)}*).')
    files = [Path(f) for d in dirs for f in glob.glob(str(d / '*.jsonl'))]
    if args.since:
        cutoff = dt.datetime.fromisoformat(args.since).timestamp()
        files = [f for f in files if f.stat().st_mtime >= cutoff]
    files = sorted(files, key=lambda f: f.stat().st_mtime, reverse=True)[:args.limit]

    rules = load_rules(project)
    ledger = {}
    if args.ledger and Path(args.ledger).exists():
        ledger = json.loads(Path(args.ledger).read_text()).get('decisions', {})

    rows = {}
    totals = collections.Counter()
    for f in files:
        uses = {}
        for line in f.open(errors='ignore'):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            msg = d.get('message')
            content = msg.get('content') if isinstance(msg, dict) else None
            if not isinstance(content, list):
                continue
            for b in content:
                if not isinstance(b, dict):
                    continue
                if b.get('type') == 'tool_use':
                    uses[b.get('id')] = (b.get('name'), b.get('input') or {})
                elif b.get('type') == 'tool_result' and 'permissionDecision' in d:
                    totals['calls'] += 1
                    use = uses.get(b.get('tool_use_id'))
                    if not use:
                        continue
                    pd = d['permissionDecision']
                    kind, detail = classify(pd)
                    if not kind:
                        continue
                    name, inp = use
                    if name == 'AskUserQuestion':
                        continue  # a question the agent chose to ask, not a permission stop
                    totals[kind] += 1
                    sigs, unsandboxed = signature(rules, name, inp)
                    command = inp.get('command', '') if name == 'Bash' else json.dumps(inp)[:300]
                    for sig in dict.fromkeys(sigs):
                        key = (kind, name if name != 'Bash' else 'Bash', sig)
                        row = rows.setdefault(key, {'kind': kind, 'tool': name, 'signature': sig, 'count': 0,
                                                    'yes': 0, 'no': 0, 'blocked_by': collections.Counter(),
                                                    'sessions': set(), 'last': '', 'unsandboxed': 0,
                                                    'why': collections.Counter(), 'now': collections.Counter(),
                                                    'examples': []})
                        row['count'] += 1
                        if kind == 'PROMPTED':
                            row['yes' if detail == 'accept' else 'no'] += 1
                        else:
                            row['blocked_by'][detail] += 1
                        row['sessions'].add(f.stem[:8])
                        row['last'] = max(row['last'], (d.get('timestamp') or '')[:10])
                        row['unsandboxed'] += unsandboxed
                        row['why'][pd.get('reasonCode') or pd.get('reasonType') or pd.get('source') or '?'] += 1
                        effect, rule = current(rules, name, inp.get('command', '') if name == 'Bash' else '')
                        row['now'][f'{effect} {rule}'.strip()] += 1
                        if len(row['examples']) < args.examples:
                            row['examples'].append(redact(command.strip())[:200].replace('\n', ' ⏎ '))

    def settled(r):  # every call in the row is already allowed by today's settings
        return all(k.startswith('allow') for k in r['now'])

    out = sorted((r for r in rows.values() if r['count'] >= args.min and not (r['kind'] == 'AUTO_OK' and settled(r))),
                 key=lambda r: (r['kind'], -r['count']))
    print(f'Project: {project}')
    print(f'Transcripts: {len(files)} from {len(dirs)} folder(s); tool calls with a decision: {totals["calls"]}; '
          f'prompted: {totals["PROMPTED"]}; blocked: {totals["BLOCKED"]}; '
          f'approved by the auto-mode classifier: {totals["AUTO_OK"]}')
    for kind in ('PROMPTED', 'BLOCKED', 'AUTO_OK'):
        part = [r for r in out if r['kind'] == kind]
        if kind == 'AUTO_OK':
            part = part[:args.top]
            print(f'\n## AUTO_OK: approved by the classifier, not yet covered by a rule (top {len(part)})\n')
            print('Each of these cost a classifier call before it ran. Only calls today\'s settings would still '
                  'send to the classifier are listed.\n')
            print('| n | sessions | last | signature | settings now | ledger |')
            print('|---|---|---|---|---|---|')
            for r in part:
                led = ledger.get(r['signature'], {})
                mark = f"{led.get('decision', '')} {led.get('date', '')}".strip()
                sig = r['signature'] + (' [unsandboxed]' if r['unsandboxed'] else '')
                now = ', '.join(f'{k} {v}' for k, v in r['now'].most_common(2))
                print(f"| {r['count']} | {len(r['sessions'])} | {r['last']} | `{sig}` | {now} | {mark or '-'} |")
            print()
            for r in part[:25]:
                for ex in r['examples'][:1]:
                    print(f"- `{r['signature']}`: {ex}")
            continue
        print(f'\n## {kind} ({len(part)} signatures)\n')
        result = 'yes | no' if kind == 'PROMPTED' else 'blocked by'
        print(f'| n | {result} | sessions | last | signature | why it stopped | settings now | ledger |')
        print('|' + '---|' * (9 if kind == 'PROMPTED' else 8))
        for r in part:
            led = ledger.get(r['signature'], {})
            mark = f"{led.get('decision', '')} {led.get('date', '')}".strip()
            sig = r['signature'] + (' [unsandboxed]' if r['unsandboxed'] else '')
            why = ', '.join(f'{k} {v}' for k, v in r['why'].most_common(2))
            now = ', '.join(f'{k} {v}' for k, v in r['now'].most_common(2))
            res = (f"{r['yes']} | {r['no']}" if kind == 'PROMPTED'
                   else ', '.join(f'{k} {v}' for k, v in r['blocked_by'].most_common()))
            print(f"| {r['count']} | {res} | {len(r['sessions'])} | {r['last']} | `{sig}` | {why} | {now} "
                  f"| {mark or '-'} |")
        print()
        for r in part[:25]:
            for ex in r['examples']:
                print(f"- `{r['signature']}`: {ex}")
    if args.json:
        for r in out:
            r['sessions'] = sorted(r['sessions'])
            for k in ('blocked_by', 'why', 'now'):
                r[k] = dict(r[k])
        Path(args.json).write_text(json.dumps({'project': str(project), 'files': len(files), 'totals': totals,
                                               'rows': out}, indent=1))


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Find where agents stop for permission, or wait on the auto-mode classifier, in one project.

Every tool result in a Claude Code transcript (~/.claude/projects/<sanitised-cwd>/*.jsonl) carries a
`permissionDecision` record saying who let the call run or stopped it: a settings rule, the permission
mode, the auto-mode classifier, a hook, a safety check, or the user at a prompt. This script reads those
records for calls made inside one project folder and prints three tables:

- PROMPTED: calls the user answered at a prompt, with yes and no counts;
- BLOCKED: calls refused without a prompt (classifier with its category, safety check, hook, rule),
  with the leading-`cd` gap counted apart because it is not a judgment on the action;
- AUTO_OK: calls the classifier let through that today's settings would still send to it. Each one
  cost a classifier round trip; these are the latency candidates.

Rows are grouped by a signature (a Bash command's first words, or the tool name). `sole` counts calls
where that signature was the only part not covered by a rule: what one new rule on it would free.
Then it lists the inline interpreter code agents repeat most, as candidates for script files.

Usage:
  python3 scan_prompts.py [--project DIR] [--since YYYY-MM-DD] [--limit N] [--ledger FILE]
                          [--min N] [--top N] [--examples N] [--json OUT]
                          [--sig SIGNATURE] [--dump FILE | --load FILE] [--any-cwd]

--sig prints every distinct form of one signature with its count and today's verdict, to choose a rule.
--dump saves the parsed calls; --load reuses them, so a second look does not re-read every transcript.
--ledger may name a file that does not exist yet. Standard library only; read-only.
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
# Plain reads: Claude Code treats these as read-only in other modes, but auto mode still classifies them.
READS = {'cat', 'head', 'tail', 'wc', 'sort', 'uniq', 'grep', 'egrep', 'rg', 'sed', 'awk', 'tr', 'cut',
         'jq', 'ls', 'find', 'stat', 'file', 'diff', 'basename', 'dirname', 'realpath', 'readlink', 'tee',
         'column', 'xargs', 'nl', 'du', 'df', 'which', 'date', 'pwd'}
PLUMBING = {'cd', 'echo', 'printf', 'true', 'false', 'sleep', 'set', 'export', 'local', 'return', 'exit',
            'test', '[', '[[', 'then', 'fi', 'do', 'done', 'else', 'elif', 'for', 'while', 'until', 'if',
            'case', 'esac', 'in', '{', '}', '(', ')', 'break', 'continue', 'wait', 'trap', 'shift', 'unset',
            'read', 'mkdir', 'touch', 'source', '.'}
READ_ONLY_GIT = {'status', 'log', 'diff', 'show', 'branch', 'rev-parse', 'ls-files', 'blame', 'remote',
                 'merge-base', 'describe', 'cat-file', 'for-each-ref', 'reflog', 'shortlog', 'grep'}
WRAPPERS = ('sudo', 'time', 'nohup', 'command', 'exec', 'env')
SECRET = re.compile(r'(?i)(passw\w*|secret\w*|token\w*|api_?key\w*|authorization|bearer|cookie)'
                    r'([\'"\]\s:=]{1,6})([^\s\'",}\]]+)')
LONGTOKEN = re.compile(r'\b[A-Za-z0-9_\-]{32,}\b')
CDGAP = 'without its leading cd'


def sanitise(path):
    return re.sub(r'[^A-Za-z0-9]', '-', str(path))


def transcript_dirs(project):
    key = sanitise(project)
    return sorted(d for d in PROJECTS.glob('*') if d.is_dir() and (d.name == key or d.name.startswith(key + '-')))


def redact(text):
    text = SECRET.sub(lambda m: m.group(1) + m.group(2) + '<redacted>', text)
    return LONGTOKEN.sub('<id>', text)


def flatten(command):
    """Drop heredoc bodies and quoted text so code passed to an interpreter is not split as shell."""
    command = re.sub(r"<<-?\s*['\"]?(\w+)['\"]?.*?\n.*?\n\1\b", '<<HEREDOC', command, flags=re.S)
    command = re.sub(r'"(?:\\.|[^"\\])*"', '"…"', command, flags=re.S)
    return re.sub(r"'[^']*'", "'…'", command, flags=re.S)


def parts_of(command):
    command = re.sub(r'\\\n', ' ', command)  # backslash line continuations belong to one command
    return [p.strip() for p in re.split(r'\|\||&&|;|\||\n', flatten(command)) if p.strip()]


def words_of(part):
    words = part.split()
    while words and (re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*=\S*', words[0]) or words[0] in WRAPPERS):
        words = words[1:]
    if words and words[0] == 'timeout' and len(words) > 2:
        words = words[2:]
    return words


def lead(part):
    """A simple command's signature, '(plain read)' for read-only tools, or None for shell plumbing."""
    words = words_of(part)
    if not words:
        return None
    head = words[0]
    if head in PLUMBING or head.startswith(('#', '$', '"', "'", '`', '(', '>', '<', '-', '2>', '&')) \
            or head.endswith(('()', '{')):
        return None
    if not re.fullmatch(r'[\w./~+@:-]+', head):
        return None
    base = head.rsplit('/', 1)[-1]
    if base in READS:
        return '(plain read)'
    rest = words[1:]
    if base == 'git':
        if len(rest) > 2 and rest[0] == '-C':
            return 'git -C * ' + rest[2]
        return 'git ' + rest[0] if rest else 'git'
    if base.startswith('python') or base == 'node':
        flag = next((w for w in rest if w in ('-c', '-e', '-m', '-')), None)
        if flag == '-m' and rest.index('-m') + 1 < len(rest):
            return f'{head} -m {rest[rest.index("-m") + 1]}'
        if flag:
            return f'{head} {flag}'
        if rest and rest[0] == '<<HEREDOC':
            return f'{head} <<HEREDOC'
        script = next((w for w in rest if not w.startswith('-')), '')
        return f'{head} {script}'.strip()
    if base in ('npm', 'pnpm', 'yarn') and rest[:1] == ['run']:
        script = next((w for w in rest[1:] if not w.startswith('-')), '')
        return f'{head} run {script}'.strip()
    if base in ('npx', 'bunx', 'uvx'):
        tool = next((w for w in rest if not w.startswith('-')), '')
        sub = rest[rest.index(tool) + 1] if tool and rest.index(tool) + 1 < len(rest) else ''
        return f'{head} {tool} {sub if sub and not sub.startswith("-") and "/" not in sub else ""}'.strip()
    if base == 'docker' and rest[:1] == ['exec']:
        args = [w for w in rest[1:] if not w.startswith('-')]
        return 'docker exec ' + ' '.join(args[:2])
    return ' '.join([head] + [w for w in rest[:2] if not w.startswith('-')][:1])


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
                rules.append((effect, entry, glob_rule(m.group(1).replace(':*', ' *')) if m else None))
    return rules


def tool_matches(entry, name):
    # `mcp__server` (no tool part) covers every tool of that server, as `mcp__server__*` does.
    return (entry == name or (entry.endswith('*') and name.startswith(entry[:-1]))
            or (entry.startswith('mcp__') and entry.count('__') == 1 and name.startswith(entry + '__')))


def part_effect(rules, part):
    for effect in ('deny', 'ask', 'allow'):
        for eff, entry, rx in rules:
            if eff == effect and rx is not None and rx.match(part):
                return effect, entry
    sig = lead(part)
    if sig is None or sig == '(plain read)':
        return 'builtin', ''
    return 'none', ''


def current(rules, name, command):
    """What today's settings say about a call: (effect, rule).

    deny beats ask beats allow. `allow` only when every part matches an allow rule; `builtin` when the
    rest is plain reads or shell plumbing, which auto mode still sends to the classifier; else `none`.
    Rules are matched against the raw part, as Claude Code does: a `VAR=x` prefix defeats a rule."""
    if name != 'Bash':
        for effect in ('deny', 'ask', 'allow'):
            for eff, entry, rx in rules:
                if eff == effect and rx is None and tool_matches(entry, name):
                    return effect, entry
        return 'none', ''
    effects = [part_effect(rules, p) for p in parts_of(command)] or [('builtin', '')]
    for effect in ('deny', 'ask', 'none', 'builtin'):
        hit = [r for e, r in effects if e == effect]
        if hit:
            return effect, hit[0]
    return 'allow', effects[0][1]


def attribute(rules, command):
    """The signatures a Bash call belongs to: parts an ask or deny rule hits first, then parts no allow
    rule covers (plain reads last), then the first real part."""
    parts = [(p, lead(p)) for p in parts_of(command)]
    parts = [(p, s) for p, s in parts if s]
    if not parts:
        return ['(plumbing only)']
    effects = [(part_effect(rules, p)[0], s) for p, s in parts]
    for wanted in (('deny', 'ask'), ('none',), ('builtin',)):
        hit = [s for e, s in effects if e in wanted and not (e == 'none' and is_read_only(s))]
        if hit:
            return list(dict.fromkeys(hit))
    hit = [s for e, s in effects if e == 'none']
    return list(dict.fromkeys(hit)) or [parts[0][1]]


def is_read_only(sig):
    words = sig.split()
    return len(words) > 1 and words[0] == 'git' and words[-1] in READ_ONLY_GIT


def classify(pd):
    source, reason, decision = pd.get('source') or '', pd.get('reasonType'), pd.get('decision')
    if source.startswith('user') and not (source == 'user_permanent' and reason == 'rule'):
        return 'PROMPTED'
    if decision == 'reject':
        return 'BLOCKED'
    if decision == 'accept' and reason == 'classifier':
        return 'AUTO_OK'
    return None


def result_text(block):
    c = block.get('content')
    if isinstance(c, list):
        c = ' '.join(x.get('text', '') for x in c if isinstance(x, dict))
    return c if isinstance(c, str) else ''


def inline_code(command):
    """The first meaningful line of code a call passes to an interpreter, for the repeated-code list."""
    m = re.search(r"(python3?|node)\s+(?:-I\s+)?-?\s*<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n(.*?)\n\2\b", command, re.S)
    body = m.group(3) if m else None
    if body is None:
        m = re.search(r"(python3?|node)\s+(?:-I\s+)?-[ce]\s+(['\"])(.*?)\2", command, re.S)
        body = m.group(3) if m else None
    if not body:
        return None
    lines = [l.strip() for l in body.splitlines() if l.strip() and not l.strip().startswith(('import ', 'from ', '#'))]
    return re.sub(r'\s+', ' ', ' '.join(lines[:2]))[:90] if lines else None


def read_calls(project, files, any_cwd):
    prefix = str(project) + os.sep
    for f in files:
        uses = {}
        for line in f.open(errors='ignore'):
            if '"tool_use"' not in line and '"permissionDecision"' not in line:
                continue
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
                    use = uses.get(b.get('tool_use_id'))
                    if not use:
                        continue
                    cwd = d.get('cwd') or ''
                    if not any_cwd and cwd and cwd != str(project) and not cwd.startswith(prefix):
                        continue
                    pd = d['permissionDecision']
                    kind = classify(pd)
                    name, inp = use
                    if not kind or name == 'AskUserQuestion':
                        yield {'kind': None}
                        continue
                    text = result_text(b) if kind == 'BLOCKED' else ''
                    yield {'kind': kind, 'name': name, 'session': f.stem[:8], 'ts': (d.get('timestamp') or '')[:10],
                           'decision': pd.get('decision'), 'reason': pd.get('reasonType') or pd.get('source'),
                           'code': pd.get('reasonCode') or '', 'category': pd.get('classifierCategory') or '',
                           'cdgap': CDGAP in text, 'unsandboxed': bool(inp.get('dangerouslyDisableSandbox')),
                           'command': inp.get('command', '') if name == 'Bash' else '',
                           'action': inp.get('action', '') if name == 'Artifact' else '',
                           'path': inp.get('file_path') or inp.get('notebook_path') or '',
                           'summary': json.dumps(inp)[:300] if name != 'Bash' else ''}


def signatures(rules, call):
    name = call['name']
    if name == 'Bash':
        return attribute(rules, call['command'])
    if name in ('Edit', 'Write', 'MultiEdit', 'NotebookEdit', 'Read'):
        return [f'{name} {call["path"].replace(str(HOME), "~")}']
    if name == 'Artifact':
        return [f'Artifact {call["action"] or "publish"}']
    return [name]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--project', default=os.getcwd())
    ap.add_argument('--since', help='only sessions modified on or after this date (YYYY-MM-DD)')
    ap.add_argument('--limit', type=int, default=600, help='most recent transcripts to read (default 600)')
    ap.add_argument('--ledger', help='JSON ledger of earlier decisions (may not exist yet)')
    ap.add_argument('--json', help='also write the rows as JSON here')
    ap.add_argument('--examples', type=int, default=1, help='examples per row (redacted; never paste them)')
    ap.add_argument('--min', type=int, default=2, help='hide PROMPTED and BLOCKED rows seen fewer times')
    ap.add_argument('--top', type=int, default=40, help='AUTO_OK rows to show, by sole (default 40)')
    ap.add_argument('--sig', help='drill down: every distinct form of this signature, with counts and verdict')
    ap.add_argument('--dump', help='save the parsed calls here (JSON lines) for --load')
    ap.add_argument('--load', help='read calls saved by --dump instead of the transcripts')
    ap.add_argument('--any-cwd', action='store_true', help='keep calls made outside the project folder too')
    args = ap.parse_args()

    project = Path(args.project).expanduser().resolve()
    rules = load_rules(project)
    ledger = {}
    if args.ledger and Path(args.ledger).exists():
        ledger = json.loads(Path(args.ledger).read_text()).get('decisions', {})

    totals = collections.Counter()
    if args.load:
        calls = [json.loads(l) for l in Path(args.load).read_text().splitlines() if l.strip()]
        source = f'{len(calls)} calls loaded from {args.load}'
    else:
        dirs = transcript_dirs(project)
        if not dirs:
            sys.exit(f'No transcripts under {PROJECTS} for {project} (looked for {sanitise(project)}*).')
        files = [Path(f) for d in dirs for f in glob.glob(str(d / '*.jsonl'))]
        if args.since:
            cutoff = dt.datetime.fromisoformat(args.since).timestamp()
            files = [f for f in files if f.stat().st_mtime >= cutoff]
        files = sorted(files, key=lambda f: f.stat().st_mtime, reverse=True)[:args.limit]
        calls = []
        for c in read_calls(project, files, args.any_cwd):
            totals['decided'] += 1
            if c['kind']:
                calls.append(c)
        source = f'{len(files)} transcripts from {len(dirs)} folder(s); calls with a decision: {totals["decided"]}'
        if args.dump:
            Path(args.dump).write_text(''.join(json.dumps(c) + '\n' for c in calls))
    if args.since:
        calls = [c for c in calls if c['ts'] >= args.since]

    if args.sig:
        drill(rules, calls, args.sig)
        return

    rows, repeats = {}, collections.Counter()
    for c in calls:
        totals[c['kind']] += 1
        sigs = signatures(rules, c)
        effect, rule = current(rules, c['name'], c['command'])
        if c['kind'] == 'AUTO_OK' and c['name'] == 'Bash':
            code = inline_code(c['command'])
            if code:
                repeats[redact(code)] += 1
        for sig in sigs:
            key = (c['kind'], sig)
            r = rows.setdefault(key, {'kind': c['kind'], 'signature': sig, 'count': 0, 'sole': 0, 'yes': 0, 'no': 0,
                                      'by': collections.Counter(), 'cdgap': 0, 'unsandboxed': 0,
                                      'rule_gone': 0, 'sessions': set(), 'last': '',
                                      'now': collections.Counter(), 'examples': []})
            r['count'] += 1
            r['sole'] += len(sigs) == 1
            if c['kind'] == 'PROMPTED':
                r['yes' if c['decision'] == 'accept' else 'no'] += 1
            elif c['kind'] == 'BLOCKED':
                r['by'][c['category'] or c['code'] or c['reason'] or '?'] += 1
                r['cdgap'] += c['cdgap']
            if c['kind'] != 'AUTO_OK' and 'rule:' in c['code'] and effect not in ('ask', 'deny'):
                r['rule_gone'] += 1  # stopped by a rule that no longer applies: today's attribution is a guess
            r['unsandboxed'] += c['unsandboxed']
            r['sessions'].add(c['session'])
            r['last'] = max(r['last'], c['ts'])
            r['now'][f'{effect} {rule}'.strip()] += 1
            if len(r['examples']) < args.examples:
                r['examples'].append(redact((c['command'] or c['summary']).strip())[:180].replace('\n', ' ⏎ '))

    print(f'Project: {project}\n{source}')
    print(f'prompted: {totals["PROMPTED"]}; blocked: {totals["BLOCKED"]}; '
          f'approved by the auto-mode classifier: {totals["AUTO_OK"]}')
    print('Examples are redacted but may still hold private data: summarise them, never paste them.')
    for kind in ('PROMPTED', 'BLOCKED', 'AUTO_OK'):
        show(kind, rows, ledger, args)
    if repeats:
        print('\n## Inline code repeated most (candidates for a script file allowed by exact path)\n')
        print('| n | first line |\n|---|---|')
        for code, n in repeats.most_common(15):
            if n >= 3:
                print(f'| {n} | `{code.replace("|", "/")}` |')
    if args.json:
        out = [dict(r, sessions=sorted(r['sessions']), by=dict(r['by']), now=dict(r['now'])) for r in rows.values()]
        Path(args.json).write_text(json.dumps({'project': str(project), 'totals': totals, 'rows': out}, indent=1))


def fixed(r):
    return all(k.startswith('allow') for k in r['now'])


def show(kind, rows, ledger, args):
    part = [r for r in rows.values() if r['kind'] == kind]
    if kind == 'AUTO_OK':
        part = sorted((r for r in part if not fixed(r)), key=lambda r: (-r['sole'], -r['count']))[:args.top]
        print(f'\n## AUTO_OK: passed the classifier, still not covered by a rule (top {len(part)} by sole)\n')
    else:
        part = sorted((r for r in part if r['count'] >= args.min), key=lambda r: -r['count'])
        print(f'\n## {kind} ({len(part)} signatures, seen {args.min}+ times)\n')
    head = {'PROMPTED': 'yes | no', 'BLOCKED': 'blocked by | cd gap', 'AUTO_OK': ''}[kind]
    cols = f'| n | sole | {head + " | " if head else ""}sessions | last | signature | settings now | status |'
    print(cols)
    print('|' + '---|' * cols.count('|') if False else '|' + '---|' * (cols.count('|') - 1))
    for r in part:
        led = ledger.get(r['signature'], {})
        status = [f"{led.get('decision')} {led.get('date', '')}".strip()] if led else []
        if fixed(r):
            status.append('fixed')
        if r['rule_gone']:
            status.append(f"stop rule gone {r['rule_gone']}")
        sig = r['signature'] + (f" [unsandboxed {r['unsandboxed']}/{r['count']}]" if r['unsandboxed'] else '')
        now = ', '.join(f'{k} {v}' for k, v in r['now'].most_common(2))
        extra = {'PROMPTED': f"{r['yes']} | {r['no']} | ",
                 'BLOCKED': f"{', '.join(f'{k} {v}' for k, v in r['by'].most_common(3))} | {r['cdgap']} | ",
                 'AUTO_OK': ''}[kind]
        print(f"| {r['count']} | {r['sole']} | {extra}{len(r['sessions'])} | {r['last']} | `{sig}` | {now} "
              f"| {', '.join(status) or '-'} |")
    if args.examples:
        print()
        for r in part[:20]:
            for ex in r['examples']:
                print(f"- `{r['signature']}`: {ex}")


def drill(rules, calls, sig):
    """Every distinct form of one signature: the part's first words, how often, and today's verdict."""
    forms = collections.Counter()
    for c in calls:
        if sig not in signatures(rules, c):
            continue
        if c['name'] == 'Bash':
            for p in parts_of(c['command']):
                if lead(p) == sig:
                    effect, rule = part_effect(rules, p)
                    shape = ' '.join(words_of(p)[:4]) if words_of(p) == p.split() else p.split()[0] + ' … ' + ' '.join(words_of(p)[:3])
                    forms[(c['kind'], redact(shape)[:110], f'{effect} {rule}'.strip(), len(signatures(rules, c)) == 1)] += 1
        else:
            forms[(c['kind'], sig, ' '.join(current(rules, c['name'], '')).strip(), True)] += 1
    print(f'Forms of `{sig}` (kind | n | form | today | sole):\n')
    for (kind, form, verdict, sole), n in forms.most_common(60):
        print(f'{kind:8} | {n:6} | {form} | {verdict} | {"sole" if sole else "with others"}')


if __name__ == '__main__':
    main()

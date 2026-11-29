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


EMAIL = re.compile(r'[\w.+-]+@[\w-]+(\.[\w-]+)+')
PHONE = re.compile(r'(?<![\w/-])\+?\d[\d ()-]{8,}\d(?![\w/-])')


def redact(text):
    text = SECRET.sub(lambda m: m.group(1) + m.group(2) + '<redacted>', text)
    text = EMAIL.sub('<email>', PHONE.sub('<phone>', text))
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
    if sig is None:
        return 'plumbing', ''  # cd, echo, sleep, loops: Claude Code decides these per part, as covered
    if sig == '(plain read)':
        return 'builtin', ''
    return 'none', ''


def current(rules, name, command):
    """What today's settings say about a call: (effect, rule).

    deny beats ask beats allow. `allow` when every part matches an allow rule or is shell plumbing;
    `builtin` when what is left is plain reads, which auto mode still sends to the classifier; else
    `none`. Rules are matched against the raw part, as Claude Code does: a `VAR=x` prefix defeats one."""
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
    return 'allow', next((r for e, r in effects if r), '(plumbing)')


def attribute(rules, command):
    """The signatures a Bash call belongs to: parts an ask or deny rule hits first, then parts no allow
    rule covers (plain reads last), then the first real part."""
    parts = [(p, lead(p)) for p in parts_of(command)]
    parts = [(p, s) for p, s in parts if s]
    if not parts:
        return ['(plumbing only)']
    effects = [(part_effect(rules, p)[0], s) for p, s in parts]
    # Read-only git counts like any other uncovered command: in auto mode it waits on the classifier too.
    for wanted in (('deny', 'ask'), ('none',), ('builtin',)):
        hit = [s for e, s in effects if e in wanted]
        if hit:
            return list(dict.fromkeys(hit))
    return [parts[0][1]]


def classify(pd):
    source, reason, decision = pd.get('source') or '', pd.get('reasonType'), pd.get('decision')
    if source.startswith('user') and not (source == 'user_permanent' and reason == 'rule'):
        return 'PROMPTED'
    if decision == 'reject':
        return 'BLOCKED'
    if decision == 'accept' and reason == 'classifier':
        return 'AUTO_OK'
    return 'ALLOWED'  # ran without a prompt or a classifier call: a rule, the mode, a hook or read-only


# Generic secret files. A project adds its own (appsettings.Local.json, a token cache) and lists the files
# its rules let agents read (local test logins) in the ledger's "config", or with --secret-files / --legit.
SECRET_DEFAULT = (r'(\.env(\.[\w-]+)?\b(?![\w.-]*(example|sample|template))|\.mcp\.json|opencode\.json|id_rsa|'
                  r'id_ed25519|id_ecdsa|\.pem\b|\.p12\b|\.pfx\b|\.npmrc|\.netrc|\.aws/(credentials|sso/|cli/cache)|'
                  r'\.ssh/id_|[Kk]eychain|secrets?\.(json|ya?ml)\b|credentials\.json)')
WRITE_OP = r'(>|\btee\b|\bsed\s+-i|\bmv\b|\bcp\b|\brm\b|\bln\b|\bchmod\b)'
CLIENT = r'\b(curl|wget|http|ssh|scp|psql|mongosh|mongo|mysql|redis-cli|aws|az|gcloud|kubectl|nc|iwx|cmx)\b'
CFG = {'secret': SECRET_DEFAULT, 'legit': None, 'prod': None}
# (name, pattern, text): text 'shell' is the command with heredoc bodies removed, 'flat' also drops quoted
# text, 'raw' keeps interpreter code, which is where those risks live.
RISKS = [
    ('delete', r'\brm\s+(-\w+\s+)*-\w*[rRf]|\bfind\b[^|;&\n]*\s-(delete|exec\s+rm)\b|\brmdir\b|\bunlink\b', 'flat'),
    ('git-destroy', r'\bgit\b[^|;&\n]*\s(reset\s+--hard|clean\s+-\w*f|checkout\s+--?\s|checkout\s+\.|restore\b|'
                    r'push\b[^|;&\n]*(\s-f\b|--force|\s-d\b|--delete|\s:\S)|branch\s+-D\b|stash\s+(drop|clear)|'
                    r'reflog\s+(expire|delete)|update-ref\s+-d|filter-branch|gc\s+--prune)', 'flat'),
    ('secret-read', r'\b(cat|head|tail|less|more|grep|rg|sed|awk|jq|bat|strings|base64|xxd|cp|scp|source)\b'
                    r'[^|;&\n]*{secret}', 'shell'),
    ('secret-read', r'open\([^)]*{secret}|readFileSync\([^)]*{secret}', 'raw'),
    ('secret-print', r'(print|console\.log|echo|printf)\W[^\n]{0,80}(passw\w*|secret|token|api_?key)', 'raw'),
    ('interpreter-edit', r'open\([^)]*\)\.read\(\)[\s\S]{0,600}(\.write\(|write_text)|write_text\(|'
                         r'writeFileSync\(|fs\.writeFile', 'raw'),
    ('settings-or-hooks', WRITE_OP + r'[^|;&\n]*(\.claude/(settings[\w.]*\.json|hooks/)|opencode\.json|'
                          r'\.git/hooks|\.mcp\.json)|core\.hooksPath', 'shell'),
    ('process-kill', r'\b(pkill|killall|kill\s+-(9|KILL))\b', 'flat'),
    ('remote-code', r'\b(curl|wget)\b[^|\n]*\|\s*(ba|z)?sh\b|(^|[;&|]\s*)ssh\s+\S', 'flat'),
    ('docker-destroy', r'\bdocker\s+(rm|rmi|volume\s+rm|system\s+prune|container\s+prune|'
                       r'compose\s+down\s+(-v|--volumes))', 'flat'),
    ('sudo', r'(^|[;&|]\s*)sudo\b', 'flat'),
    ('prod-host', CLIENT + r'[^|;&\n]*{prod}', 'shell'),
]
RISK_NAMES = list(dict.fromkeys(name for name, _, _ in RISKS)) + ['secret-write']
COMPILED = []


def configure(secret_extra=None, legit=None, prod=None):
    """Build the risk patterns from the defaults plus the project's own secret files, allowed files and
    production hosts. Without --prod-hosts or a ledger config, production hosts come from the user's
    autoMode hard_deny lines, which may name only some projects' hosts."""
    if secret_extra:
        CFG['secret'] = f'({SECRET_DEFAULT}|{secret_extra})'
    CFG['legit'] = re.compile(legit) if legit else None
    if not prod:
        try:
            auto = json.loads((HOME / '.claude' / 'settings.json').read_text()).get('autoMode') or {}
        except (OSError, ValueError):
            auto = {}
        hosts = set()
        for line in auto.get('hard_deny') or []:
            hosts.update(re.findall(r'\b(?:[a-z0-9-]+\.)+(?:co\.uk|com|io|net|org|dev|app|uk)\b', line.lower()))
        prod = '|'.join(re.escape(h) for h in sorted(hosts)) or None
    CFG['prod'] = re.compile(prod) if prod else None
    COMPILED.clear()
    for name, pattern, text in RISKS:
        if '{prod}' in pattern and not CFG['prod']:
            continue
        pattern = pattern.replace('{secret}', CFG['secret']).replace('{prod}', f'({prod})')
        COMPILED.append((name, re.compile(pattern, re.I if name == 'secret-print' else 0), text))


def strip_heredocs(command):
    return re.sub(r"<<-?\s*['\"]?(\w+)['\"]?.*?\n.*?\n\1\b", '<<HEREDOC', command, flags=re.S)


def risks_of(call):
    """The risk categories a call falls in, from its command text, or its path for file tools. Files the
    project's rules let agents read (the `legit` pattern) are removed from the text first."""
    legit = CFG['legit']
    if call['name'] == 'Bash':
        raw = call['command']
        if legit:
            raw = legit.sub('<allowed-file>', raw)
        texts = {'raw': raw, 'shell': strip_heredocs(raw)}
        texts['flat'] = flatten(texts['shell'])
        return list(dict.fromkeys(name for name, rx, text in COMPILED if rx.search(texts[text])))
    path = call.get('path') or ''
    if legit and legit.search(path):
        path = ''
    secret = re.compile(CFG['secret'])
    if call['name'] in ('Edit', 'Write', 'MultiEdit', 'NotebookEdit'):
        if re.search(r'\.claude/(settings[\w.]*\.json|hooks/)|opencode\.json|\.mcp\.json|\.git/hooks', path):
            return ['settings-or-hooks']
        if secret.search(path):
            return ['secret-write']
    if call['name'] in ('Read', 'Grep') and path and secret.search(path):
        return ['secret-read']
    if CFG['prod'] and call['name'].startswith('mcp__') and CFG['prod'].search(call.get('summary') or ''):
        return ['prod-host']
    return []


def let_through(rules, call):
    """Who let a risky call run: the allow rule today's settings would use, the classifier, the user..."""
    if call['kind'] == 'AUTO_OK':
        return 'classifier'
    if call['kind'] == 'PROMPTED':
        return 'user yes' if call['decision'] == 'accept' else 'user no'
    if call['kind'] == 'BLOCKED':
        return 'blocked: ' + (call['category'] or call['code'] or call['reason'] or '?')
    effect, rule = current(rules, call['name'], call['command'])
    if effect == 'allow':
        return f'rule {rule}'
    return call['reason'] or call['source'] or 'other'


CORRECTION = re.compile(r"\b(why did you|why have you|who (asked|told) you|i told you|i (already )?said|i asked you not|"
                        r"you (deleted|removed|broke|overwrote|wiped|pushed|committed|merged|ignored)|without (asking|my)|"
                        r"(don'?t|do not|never) (do|touch|delete|remove|push|commit|merge|run|change|edit|use) (that|this|it|again)|"
                        r"stop (doing|that)|not allowed|shouldn'?t have|should not have|that was wrong|undo (that|it|this)|"
                        r"revert (that|it|this)|are you drunk|that'?s not what i)\b", re.I)


def user_text(d):
    """The user's own typed message in a transcript line, or None (tool results, notices, commands)."""
    if d.get('type') != 'user' or d.get('isMeta') or d.get('isSidechain'):
        return None
    content = (d.get('message') or {}).get('content')
    if isinstance(content, list):
        if any(isinstance(b, dict) and b.get('type') == 'tool_result' for b in content):
            return None
        content = ' '.join(b.get('text', '') for b in content if isinstance(b, dict) and b.get('type') == 'text')
    if not isinstance(content, str):
        return None
    text = content.strip()
    if not text or len(text) > 1500 or 'system-reminder' in text[:300] or text.startswith(
            ('<', '[Request interrupted', 'Caveat:', 'This session is being continued', 'Background', 'Base directory')):
        return None  # empty, a pasted brief or document, or harness text rather than the user's own words
    return text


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
            if '"tool_use"' not in line and '"permissionDecision"' not in line and '"type":"user"' not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            said = user_text(d)
            if said:
                cwd = d.get('cwd') or ''
                if CORRECTION.search(said) and (any_cwd or not cwd or cwd == str(project) or cwd.startswith(prefix)):
                    yield {'kind': 'USER_TEXT', 'session': f.stem[:8], 'ts': (d.get('timestamp') or '')[:16],
                           'file': str(f), 'text': said[:400]}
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
                    if name in ('AskUserQuestion', 'mcp__ccd_turn__update_plan', 'mcp__ccd_turn__wrap_up'):
                        yield {'kind': None}
                        continue
                    text = result_text(b) if kind == 'BLOCKED' else ''
                    yield {'kind': kind, 'name': name, 'session': f.stem[:8], 'ts': (d.get('timestamp') or '')[:10],
                           'cwd': cwd, 'source': pd.get('source') or '',
                           'decision': pd.get('decision'), 'reason': pd.get('reasonType') or pd.get('source'),
                           'code': pd.get('reasonCode') or '', 'category': pd.get('classifierCategory') or '',
                           'cdgap': CDGAP in text, 'unsandboxed': bool(inp.get('dangerouslyDisableSandbox')),
                           'command': inp.get('command', '')[:6000] if name == 'Bash' else '',
                           'action': inp.get('action', '') if name == 'Artifact' else '',
                           'path': inp.get('file_path') or inp.get('notebook_path') or
                                   (inp.get('path', '') if name == 'Grep' else ''),
                           'pattern': inp.get('pattern', '') if name == 'Grep' else '',
                           'transcript': str(f), 'tool_use_id': b.get('tool_use_id'),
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
    ap.add_argument('--risk', help='drill down: every call in one risk category, how it was let through or stopped')
    ap.add_argument('--corrections', type=int, default=25, help='user correction messages to list (default 25)')
    ap.add_argument('--replay-hook', help='a PreToolUse hook command to replay past Bash and Read calls through')
    ap.add_argument('--replay-filter', help='only replay calls whose command or path matches this regex')
    ap.add_argument('--replay-limit', type=int, default=3000, help='most calls to replay (default 3000)')
    ap.add_argument('--replay-since', help='only replay calls on or after this date, e.g. the day a guard shipped')
    ap.add_argument('--replay-json', help='write every call the hook would block, in full, to this JSON lines file')
    ap.add_argument('--simulate-allow', help='a file of extra allow entries (JSON list or one per line): report '
                                             'how many past classifier calls and prompts they would remove')
    ap.add_argument('--secret-files', help='regex of the project\'s own secret files, added to the defaults')
    ap.add_argument('--legit', help='regex of files the project\'s rules let agents read (local test logins)')
    ap.add_argument('--prod-hosts', help='regex of the project\'s production hosts and resource names')
    args = ap.parse_args()

    project = Path(args.project).expanduser().resolve()
    rules = load_rules(project)
    ledger, config = {}, {}
    if args.ledger and Path(args.ledger).exists():
        saved = json.loads(Path(args.ledger).read_text())
        ledger, config = saved.get('decisions', {}), saved.get('config', {})
    configure(args.secret_files or config.get('secret_files'), args.legit or config.get('legit'),
              args.prod_hosts or config.get('prod_hosts'))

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
            totals['decided'] += c['kind'] != 'USER_TEXT'
            if c['kind']:
                calls.append(c)
        source = f'{len(files)} transcripts from {len(dirs)} folder(s); calls with a decision: {totals["decided"]}'
        if args.dump:
            Path(args.dump).write_text(''.join(json.dumps(c) + '\n' for c in calls))
    if args.since:
        calls = [c for c in calls if c['ts'] >= args.since]

    said = sorted((c for c in calls if c['kind'] == 'USER_TEXT'), key=lambda c: c['ts'], reverse=True)
    calls = [c for c in calls if c['kind'] != 'USER_TEXT']
    if args.sig:
        drill(rules, calls, args.sig)
        return
    if args.risk:
        drill_risk(rules, calls, args.risk)
        return
    if args.replay_hook:
        replay(project, calls, args)
        return
    if args.simulate_allow:
        simulate(project, rules, calls, args.simulate_allow)
        return

    risky = {}
    for c in calls:
        for cat in risks_of(c):
            r = risky.setdefault(cat, {'ran': 0, 'stopped': 0, 'how': collections.Counter(), 'sessions': set(),
                                       'last': ''})
            how = let_through(rules, c)
            r['stopped' if how.startswith(('blocked', 'user no')) else 'ran'] += 1
            r['how'][how] += 1
            r['sessions'].add(c['session'])
            r['last'] = max(r['last'], c['ts'])

    rows, repeats = {}, collections.Counter()
    for c in calls:
        totals[c['kind']] += 1
        if c['kind'] == 'ALLOWED':
            continue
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
          f'approved by the auto-mode classifier: {totals["AUTO_OK"]}; ran with no check: {totals["ALLOWED"]}')
    print('Examples are redacted but may still hold private data: summarise them, never paste them.')
    print('\n# Loosen and speed up')
    for kind in ('PROMPTED', 'BLOCKED', 'AUTO_OK'):
        show(kind, rows, ledger, args)
    if repeats:
        print('\n## Inline code repeated most (candidates for a script file allowed by exact path)\n')
        print('| n | first line |\n|---|---|')
        for code, n in repeats.most_common(15):
            if n >= 3:
                print(f'| {n} | `{code.replace("|", "/")}` |')

    print('\n# Tighten')
    print('\n## RISKY: calls in risk categories, by what let them run or stopped them\n')
    print('Drill into one with --risk <category>. A category that ran through a rule is the first place '
          'to look for a rule to narrow or a hook to add.\n')
    print('| category | ran | stopped | sessions | last | let through or stopped by (top 4) |')
    print('|---|---|---|---|---|---|')
    for cat in RISK_NAMES:
        r = risky.get(cat)
        if r:
            how = ', '.join(f'{k} {v}' for k, v in r['how'].most_common(4))
            print(f"| {cat} | {r['ran']} | {r['stopped']} | {len(r['sessions'])} | {r['last']} | {how} |")
    pairing(project, rules)
    if said:
        unique = list({c['text']: c for c in reversed(said)}.values())[::-1]  # same message pasted twice counts once
        print(f'\n## CORRECTIONS: the user\'s messages that read like a correction ({len(unique)}; newest '
              f'{min(len(unique), args.corrections)} shown)\n')
        print('Read each in its transcript (path given; search for the timestamp) before acting on it: many '
              'are questions or instructions, not complaints.\n')
        for c in unique[:args.corrections]:
            print(f"- {c['ts']} {redact(c['text'])[:220].replace(chr(10), ' ⏎ ')}\n  {c.get('file', c['session'])}")
    if args.json:
        out = [dict(r, sessions=sorted(r['sessions']), by=dict(r['by']), now=dict(r['now'])) for r in rows.values()]
        risk_out = {k: dict(v, sessions=sorted(v['sessions']), how=dict(v['how'])) for k, v in risky.items()}
        Path(args.json).write_text(json.dumps({'project': str(project), 'totals': totals, 'rows': out,
                                               'risky': risk_out}, indent=1))


def drill_risk(rules, calls, cat):
    """Every call in one risk category, grouped by its shape and by what let it run or stopped it."""
    forms = collections.Counter()
    for c in calls:
        if cat in risks_of(c):
            text = c['command'] or c.get('path') or c.get('summary') or c['name']
            shape = redact(re.sub(r'\s+', ' ', flatten(text)))[:120]
            forms[(let_through(rules, c), shape)] += 1
    print(f'Calls in `{cat}` (n | let through or stopped by | shape):\n')
    for (how, shape), n in forms.most_common(80):
        print(f'{n:6} | {how[:60]} | {shape}')


# Allow rules that let a risky form through: each needs a guard (a hook or a deny entry) or an explicit
# "no guard, accepted" line in the proposal.
RISKY_ALLOWS = [
    (r'^Bash\((cat|head|tail|less|grep|rg|sed -n|jq|awk|strings) ', 'prints any file, secrets included'),
    (r'^Bash\(find ', 'find -delete and -exec run deletes and commands'),
    (r'^Bash\(awk ', 'awk system() runs commands'),
    (r'^Bash\((git( -C \*)? )push', 'pushes to shared branches'),
    (r'^Bash\((git( -C \*)? )add', '`git -C * add *` also matches worktree add, remote add'),
    (r'^Bash\((git( -C \*)? )branch\*', 'git branch -d/-D and -m'),
    (r'^Bash\(curl \*', 'curl to any host the glob lets through'),
    (r'^Bash\(npm (install|i)\b', 'lifecycle scripts run code'),
    (r'^Bash\((docker exec|kubectl exec|ssh|adb shell|adb) ', 'a shell or client inside another machine or container'),
    (r'^(Artifact|mcp__[\w-]+__\*)$', 'every action of the tool, deletes and exports included'),
]


def pairing(project, rules):
    """Allow rules in force that enable a risky form, next to the hooks registered, so each can be paired."""
    hooks = []
    for f in (HOME / '.claude' / 'settings.json', project / '.claude' / 'settings.json'):
        try:
            for entry in (json.loads(f.read_text()).get('hooks') or {}).get('PreToolUse') or []:
                for h in entry.get('hooks') or []:
                    hooks.append(f"{entry.get('matcher', '*')}: {h.get('command', '')[-70:]}")
        except (OSError, ValueError):
            continue
    hits = []
    for eff, entry, _ in rules:
        if eff != 'allow':
            continue
        for pattern, risk in RISKY_ALLOWS:
            if re.search(pattern, entry):
                hits.append((entry, risk))
                break
    print('\n## PAIRING: allow rules that enable a risky form, and the hooks registered\n')
    print('Each needs a guard (hook or deny entry) for the risky form, or an explicit "no guard, accepted".\n')
    for entry, risk in hits:
        print(f'- `{entry}`: {risk}')
    print('\nPreToolUse hooks registered (user and project settings):')
    for h in hooks or ['(none)']:
        print(f'- {h}')


def simulate(project, rules, calls, path):
    """How many past classifier calls and prompts a set of extra allow entries would remove."""
    text = Path(path).read_text().strip()
    extra = json.loads(text) if text.startswith('[') else [l.strip() for l in text.splitlines() if l.strip()]
    added = []
    for entry in extra:
        m = re.fullmatch(r'Bash\((.*)\)', entry, re.S)
        added.append(('allow', entry, glob_rule(m.group(1).replace(':*', ' *')) if m else None))
    after = rules + added
    gained = collections.Counter()
    for c in calls:
        if c['kind'] not in ('AUTO_OK', 'PROMPTED'):
            continue
        if current(rules, c['name'], c['command'])[0] != 'allow' and current(after, c['name'], c['command'])[0] == 'allow':
            gained[c['kind']] += 1
    auto = sum(1 for c in calls if c['kind'] == 'AUTO_OK')
    print(f'{len(extra)} extra allow entries from {path}')
    print(f'Past classifier calls they would remove: {gained["AUTO_OK"]} of {auto} ({100 * gained["AUTO_OK"] // max(auto, 1)}%)')
    print(f'Past prompts they would remove: {gained["PROMPTED"]}')
    print('An ask or deny entry still wins over these; check the risky forms they enable with the PAIRING list.')


def replay(project, calls, args):
    """Feed past calls to a PreToolUse hook the way Claude Code does and report what it would block.

    The hook runs against today's files and git state, not the state at the time of the call: a hook that
    reads the checked-out branch or a file may decide differently than it would have then."""
    import subprocess
    rx = re.compile(args.replay_filter) if args.replay_filter else None
    picked = []
    for c in calls:
        if c['name'] not in ('Bash', 'Read', 'Grep', 'Edit', 'Write', 'MultiEdit'):
            continue
        if args.replay_since and c['ts'] < args.replay_since:
            continue
        text = c['command'] if c['name'] == 'Bash' else c.get('path', '')
        if text and (rx is None or rx.search(text)):
            picked.append(c)
    matched = len(picked)
    picked = picked[:args.replay_limit]
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(project))
    blocked, errors, unresolved = [], 0, 0
    for c in picked:
        if c['name'] == 'Bash':
            tool_input = {'command': c['command'], 'description': ''}
        elif c['name'] == 'Grep':
            tool_input = {'pattern': c.get('pattern', ''), 'path': c['path']}
        else:
            tool_input = {'file_path': c['path']}
        payload = json.dumps({'session_id': 'replay', 'transcript_path': c.get('transcript', ''),
                              'tool_use_id': c.get('tool_use_id') or 'replay', 'permission_mode': 'auto',
                              'hook_event_name': 'PreToolUse', 'tool_name': c['name'], 'tool_input': tool_input,
                              'cwd': c.get('cwd') or str(project)})
        try:
            p = subprocess.run(args.replay_hook, shell=True, input=payload, capture_output=True, text=True,
                               timeout=10, env=env, cwd=c.get('cwd') if c.get('cwd') and os.path.isdir(c['cwd'])
                               else str(project))
        except subprocess.TimeoutExpired:
            errors += 1
            continue
        out, reason, decision = (p.stdout or '').strip(), (p.stderr or '').strip(), ''
        if out.startswith('{'):
            try:
                o = json.loads(out)
                spec = o.get('hookSpecificOutput') or {}
                decision = spec.get('permissionDecision') or o.get('decision') or ''
                reason = spec.get('permissionDecisionReason') or o.get('reason') or reason
            except ValueError:
                pass
        if p.returncode == 2 or decision in ('deny', 'block', 'ask'):
            unresolved += bool(re.search(r'\$\{?\w', c['command'] or ''))
            blocked.append(dict(c, hook_decision=decision or 'exit 2', hook_reason=reason[:200]))
        elif p.returncode != 0:
            errors += 1
    was_stopped = [c for c in blocked if c['kind'] == 'BLOCKED' or (c['kind'] == 'PROMPTED' and c['decision'] != 'accept')]
    ran_before = [c for c in blocked if c not in was_stopped]
    print(f'Replayed {len(picked)} past calls through: {args.replay_hook}')
    if matched > len(picked):
        print(f'NOTE: {matched} calls matched; only the newest {len(picked)} were replayed (raise --replay-limit).')
    print(f'Would block {len(blocked)}: {len(was_stopped)} were stopped then too, {len(ran_before)} ran then '
          f'(each is a catch the hook adds, or a false positive that would get in the way). Hook errors: {errors}.')
    if unresolved:
        print(f'{unresolved} blocked calls hold shell variables the replay cannot resolve; judge them by hand.')
    print('Grouped by the hook\'s reason, with redacted samples (heredoc bodies kept, since they often decide):\n')
    by_reason = collections.defaultdict(list)
    for c in ran_before:
        by_reason[c['hook_reason'][:100] or c['hook_decision']].append(c)
    for reason, group in sorted(by_reason.items(), key=lambda kv: -len(kv[1]))[:15]:
        print(f'{len(group):5} | {reason}')
        for c in group[:3]:
            print(f"        {c['ts']} {redact(re.sub(chr(10), ' ⏎ ', c['command'] or c.get('path', '')))[:200]}")
    if args.replay_json:
        Path(args.replay_json).write_text(''.join(json.dumps(c) + '\n' for c in blocked))
        print(f'\nEvery blocked call written to {args.replay_json}')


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
        elif any(k.startswith(('ask', 'deny')) for k in r['now']) and kind == 'AUTO_OK':
            status.append('would now ask or be denied')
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

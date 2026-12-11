#!/usr/bin/env python3
"""Helper for a project's known-issues folder (docs/issues-info-docs).

Commands:
  scan <root> [--all] [--since D] [--group] [--json]   candidate sources newer than the last sweep, and every
                                                       bug hunt run not yet marked, whatever its date
  mark-run <run> BUG-001=FN-031 BUG-002="reason" ...   record a bug hunt run as taken in (swept.json)
  lint <folder> [--json]                               format and rule checks on every backlog
  next-id <folder> <PREFIX>                            next free number, counting git history
  stats <folder> [--json]                              rows per file, severity and status
  stale <folder> [--base REF] [--repo DIR] [--json]    rows whose cited files changed or went since the row
  init <folder> --profile NAME [--types FN,UX,...]     write the README and empty backlogs from a profile
  number <folder> <stage> <PREFIX> [--append]          IDs for `| ? |` rows, High first; append to the backlog
  archive <folder> <file...>                           git mv reports into archive/, list files that name them

Only `number --append`, `archive` and `init` write; none of them commits.
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys

TYPES = {
    'FN': ('functional-issues-backlog.md', 'Functional issues backlog',
           'The product does the wrong thing or leaves out something it should do: wrong data, wrong money, a '
           'missing check, a rule not applied, a race between two requests or jobs.'),
    'UX': ('ux-issues-backlog.md', 'UX issues backlog',
           'The product does what it should, but a person struggles: layout, wording, phone width, large text, '
           'a button that gives no response, a confusing or slow step.'),
    'SEC': ('security-issues-backlog.md', 'Security issues backlog',
            "One customer's or user's data reachable by someone else, a role allowed too much, a sign-in "
            'weakness, a leaked secret.'),
    'ENV': ('environment-issues-backlog.md', 'Environment issues backlog',
            'Shared environments: a setting unset or different between environments, a missing schedule, a '
            'third-party account, a data gap, a pipeline problem.'),
    'TL': ('tooling-issues-backlog.md', 'Tooling issues backlog',
           "The team's own tools: test helpers, CI, seed data, scripts, agent rules and hooks."),
    'TD': ('tech-debt-backlog.md', 'Tech debt backlog',
           'Works today but should change: an unsupported library, an upgrade, untranslated text, code kept '
           'with a warning.'),
}
DEFAULT_TYPES = ['FN', 'UX', 'SEC', 'ENV', 'TL', 'TD']
DEFAULT_COLUMNS = ['ID', 'Sev', 'Area', 'Repo', 'Finding', 'Fix wanted', 'Status', 'Checked', 'Source']
STATUSES = {'Open', 'Blocked', 'Partly', 'Unchecked', 'Parked'}
SEVERITIES = {'High', 'Medium', 'Low'}
DONE_WORDS = re.compile(r'^\s*(fixed|done|closed|resolved|merged|shipped)\b', re.I)
ID_RE = re.compile(r'^([A-Z]{2,4})-(\d{3,})$')
ROW_ID_RE = re.compile(r'^[+-]?\|\s*([A-Z]{2,4})-(\d{3,})\s*\|', re.M)
TMP_PATH = re.compile(r'(?<![\w/.-])(\.?/)?tmp/[\w.-]')
CELL_SPLIT = re.compile(r'(?<!\\)\|')
ISSUE_WORDS = re.compile(
    r'\b(bug|defect|broken|fails?|failing|failed|wrong|regression|not fixed|left open|follow-?up|'
    r'still (?:open|happens|broken)|blocker|major|minor|finding|issue|todo|parked)\b', re.I)
REPORT_NAME = re.compile(r'(bug|review|report|finding|gate|tester|audit|issue|check|smoke|regression|qa)', re.I)
NOISE_NAME = re.compile(
    r'(^pr[-_.]?(body|description)?\b|ticket[-_]?comment|_PROMPT\.md$|^whatif|^brief\b|^prompt\b|commit[-_]?msg|'
    r'[-_]message\.md$|^draft[-_]reply)', re.I)
PRIVATE = [
    ('an email address', re.compile(r'\b[\w.+-]+@(?!example\.(?:com|org)\b)[\w-]+\.[\w.-]+\b')),
    ('a phone number', re.compile(r'(?<![\w`])(?:\+44\s?7\d{3}|07\d{3})\s?\d{3}\s?\d{3}\b')),
    ('a secret', re.compile(r'\b(?:sk|rk|pk)_live_\w{6,}|\bAKIA[0-9A-Z]{16}\b|\bgh[pousr]_\w{20,}|\bxox[abprs]-[\w-]{10,}'
                            r'|\beyJ[\w-]{10,}\.[\w-]{10,}')),
]
SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAN_OPEN = re.compile(r'(open questions?|not in scope|out of scope|left for later|follow-?ups?|parked|known issues?)',
                       re.I)


# --- parsing -----------------------------------------------------------------------------------------

def frontmatter(text):
    m = re.match(r'---\n(.*?)\n---\n', text, re.S)
    if not m:
        return None
    out = {}
    for line in m.group(1).splitlines():
        if ':' in line:
            k, v = line.split(':', 1)
            out[k.strip()] = v.strip().strip('"')
    return out


def cells(line):
    parts = CELL_SPLIT.split(line.strip())
    if parts and parts[0] == '':
        parts = parts[1:]
    if parts and parts[-1] == '':
        parts = parts[:-1]
    return [p.strip() for p in parts]


def parse_backlog(path):
    """Frontmatter, header columns and rows (dicts with a `_line` number) of the first ID table."""
    with open(path, encoding='utf-8') as f:
        text = f.read()
    lines = text.splitlines()
    header, rows = None, []
    for i, line in enumerate(lines, 1):
        if not line.lstrip().startswith('|'):
            if header and rows:
                break
            continue
        c = cells(line)
        if header is None:
            if c and c[0] == 'ID':
                header = c
            continue
        if all(re.fullmatch(r':?-+:?', x or '-') for x in c):
            continue
        row = dict(zip(header, c))
        row['_line'] = i
        row['_cells'] = len(c)
        rows.append(row)
    return {'path': path, 'text': text, 'meta': frontmatter(text), 'header': header or [], 'rows': rows}


def backlog_files(folder):
    return sorted(os.path.join(folder, n) for n in os.listdir(folder)
                  if n.endswith('-backlog.md') and os.path.isfile(os.path.join(folder, n)))


def expected_prefix(path, rows):
    name = os.path.basename(path)
    for prefix, (fname, _, _) in TYPES.items():
        if fname == name:
            return prefix
    found = [ID_RE.match(r.get('ID', '')) for r in rows]
    found = [m.group(1) for m in found if m]
    return max(set(found), key=found.count) if found else None


def sev_of(row):
    return row.get('Sev', row.get('Severity', ''))


def status_word(row):
    m = re.match(r'\s*\**([A-Za-z]+)', row.get('Status', ''))
    return m.group(1).capitalize() if m else ''


# --- git ---------------------------------------------------------------------------------------------

def git(cwd, *args):
    r = subprocess.run(['git', '-C', cwd, *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ''


def ids_ever(folder):
    """Every backlog ID that any commit of the folder ever held."""
    log = git(folder, 'log', '-p', '--format=', '--', ':(glob)*-backlog.md')
    return {f'{m.group(1)}-{m.group(2)}' for m in ROW_ID_RE.finditer(log)}


def ids_at_head(folder):
    out = set()
    for path in backlog_files(folder):
        text = git(folder, 'show', f'HEAD:./{os.path.basename(path)}')
        out |= {f'{m.group(1)}-{m.group(2)}' for m in ROW_ID_RE.finditer(text)}
    return out


def ids_in_history(folder):
    """{prefix: highest number} over every ID the folder's git history ever held."""
    out = {}
    for rid in ids_ever(folder):
        m = ID_RE.match(rid)
        out[m.group(1)] = max(out.get(m.group(1), 0), int(m.group(2)))
    return out


def ids_now(folder):
    out = {}
    for path in backlog_files(folder):
        for row in parse_backlog(path)['rows']:
            m = ID_RE.match(row.get('ID', ''))
            if m:
                out[m.group(1)] = max(out.get(m.group(1), 0), int(m.group(2)))
    return out


def next_id(folder, prefix):
    used = max(ids_in_history(folder).get(prefix, 0), ids_now(folder).get(prefix, 0))
    return f'{prefix}-{used + 1:03d}'


# --- lint --------------------------------------------------------------------------------------------

def lint(folder):
    problems = []

    def add(path, line, msg):
        problems.append({'file': os.path.relpath(path, folder), 'line': line, 'problem': msg})

    readme = os.path.join(folder, 'README.md')
    readme_text = ''
    if not os.path.isfile(readme):
        add(readme, 0, 'no README.md')
    else:
        with open(readme, encoding='utf-8') as f:
            readme_text = f.read()
    files = backlog_files(folder)
    if not files:
        add(folder, 0, 'no *-backlog.md files')
    ever = ids_ever(folder)
    head = ids_at_head(folder)
    history = ids_in_history(folder)
    seen = {}
    for path in files:
        b = parse_backlog(path)
        name = os.path.basename(path)
        if readme_text and name not in readme_text:
            add(path, 0, 'backlog not listed in README.md')
        meta = b['meta']
        if meta is None:
            add(path, 1, 'no frontmatter (status, updated, evidence)')
        else:
            for key in ('status', 'updated', 'evidence'):
                if key not in meta:
                    add(path, 1, f'frontmatter has no {key}')
        if not b['header']:
            add(path, 0, 'no table with an ID column')
            continue
        cols = set(b['header'])
        for need in ('ID', 'Finding', 'Status'):
            if need not in cols:
                add(path, 0, f'table has no {need} column')
        if not cols & {'Sev', 'Severity'}:
            add(path, 0, 'table has no Sev or Severity column')
        prefix = expected_prefix(path, b['rows'])
        width = len(b['header'])
        last = 0
        for row in b['rows']:
            line, rid = row['_line'], row.get('ID', '')
            if row['_cells'] != width:
                add(path, line, f'{rid or "row"} has {row["_cells"]} cells, header has {width} (unescaped pipe?)')
            m = ID_RE.match(rid)
            if not m:
                add(path, line, f'bad ID {rid!r}')
                continue
            if prefix and m.group(1) != prefix:
                add(path, line, f'{rid} filed in a {prefix}- backlog')
            if rid in seen:
                add(path, line, f'{rid} also at {seen[rid]}')
            seen[rid] = f'{name}:{line}'
            if rid in ever and rid not in head:
                add(path, line, f'{rid} was used before and deleted: take next-id instead')
            num = int(m.group(2))
            if num < last:
                add(path, line, f'{rid} out of order (after {m.group(1)}-{last:03d})')
            last = max(last, num)
            sev = sev_of(row).strip('* ')
            if sev not in SEVERITIES:
                add(path, line, f'{rid} severity {sev!r} not in High, Medium, Low')
            word = status_word(row)
            if DONE_WORDS.match(row.get('Status', '')):
                add(path, line, f'{rid} is marked done: delete the row instead')
            elif word not in STATUSES:
                add(path, line, f'{rid} status {row.get("Status", "")!r} not in {", ".join(sorted(STATUSES))}')
            joined = ' '.join(v for k, v in row.items() if not k.startswith('_'))
            if TMP_PATH.search(joined):
                add(path, line, f'{rid} cites a tmp/ path: copy the detail in or cite archive/')
            if '~~' in joined:
                add(path, line, f'{rid} has struck-through text: rows hold outstanding work only')
            for what, pattern in PRIVATE:
                if pattern.search(joined):
                    add(path, line, f'{rid} may hold {what}: use a role and a record id, never the value')
    new = {}
    for rid in seen:
        m = ID_RE.match(rid)
        if m and rid not in ever:
            new.setdefault(m.group(1), []).append(int(m.group(2)))
    for prefix, nums in new.items():
        if not history.get(prefix):
            continue
        for want, got in zip(range(history[prefix] + 1, history[prefix] + 1 + len(nums)), sorted(nums)):
            if got != want:
                rid = f'{prefix}-{got:03d}'
                file, line = seen[rid].split(':')
                add(os.path.join(folder, file), int(line), f'{rid} skips numbers: next free was {prefix}-{want:03d}')
                break
    return problems


# --- stats -------------------------------------------------------------------------------------------

def stats(folder):
    out = {'files': {}, 'total': 0}
    for path in backlog_files(folder):
        rows = parse_backlog(path)['rows']
        sev, st = {}, {}
        for r in rows:
            s = sev_of(r).strip('* ') or '?'
            sev[s] = sev.get(s, 0) + 1
            w = status_word(r) or '?'
            st[w] = st.get(w, 0) + 1
        out['files'][os.path.basename(path)] = {'rows': len(rows), 'severity': sev, 'status': st}
        out['total'] += len(rows)
    return out


# --- scan --------------------------------------------------------------------------------------------

def last_sweep(folder):
    readme = os.path.join(folder, 'README.md')
    if not os.path.isfile(readme):
        return None
    with open(readme, encoding='utf-8') as f:
        meta = frontmatter(f.read()) or {}
    if meta.get('swept') == 'never':
        return None
    for key in ('swept', 'updated'):
        try:
            return dt.date.fromisoformat(meta.get(key, ''))
        except ValueError:
            continue
    return None


def mdate(path):
    return dt.date.fromtimestamp(os.path.getmtime(path))


def count_issue_lines(path):
    try:
        with open(path, encoding='utf-8', errors='ignore') as f:
            return sum(1 for line in f if ISSUE_WORDS.search(line))
    except OSError:
        return 0


def walk(top, exts, skip=('node_modules', '.git', 'worktrees', 'shots', 'screenshots', 'logs')):
    for dirpath, dirnames, filenames in os.walk(top):
        dirnames[:] = [d for d in dirnames if d not in skip and not d.startswith('.')]
        for n in filenames:
            if n.endswith(exts):
                yield os.path.join(dirpath, n)


def scan(root, since=None):
    folder = os.path.join(root, 'docs', 'issues-info-docs')
    found = []

    def add(path, kind, count=None):
        d = mdate(path)
        if kind == 'bug hunt':
            # A run is read until it is marked, however old: editing a backlog moves the sweep date past it.
            if os.path.exists(os.path.join(os.path.dirname(path), SWEPT_MARK)):
                return
        elif since and d < since:
            return
        if kind != 'bug hunt' and NOISE_NAME.search(os.path.basename(path)):
            return
        if os.sep + 'maintain-issue-docs' in path:
            return
        n = count_issue_lines(path) if count is None else count
        if n == 0 and kind in ('task note', 'skill ledger'):
            return
        found.append({'path': os.path.relpath(path, root), 'date': d.isoformat(), 'kind': kind, 'issue_lines': n})

    tmp = os.path.join(root, 'tmp')
    if os.path.isdir(tmp):
        for path in walk(tmp, ('.json',)):
            if os.path.basename(path) == 'bugs.json':
                try:
                    with open(path, encoding='utf-8') as f:
                        data = json.load(f)
                    n = len(data.get('bugs', data) if isinstance(data, dict) else data)
                except (OSError, ValueError, TypeError):
                    n = 0
                add(path, 'bug hunt', n)
        for path in walk(tmp, ('.md', '.txt')):
            rel = os.path.relpath(path, tmp)
            if rel.startswith(os.path.join('keep', 'bug-hunt')) and os.path.basename(path) != 'bug-report.md':
                continue
            if rel.startswith(os.path.join('keep', 'session-report')):
                kind = 'session report'
            elif rel.startswith('skills'):
                kind = 'skill ledger'
            elif REPORT_NAME.search(os.path.basename(path)):
                kind = 'task report'
            else:
                kind = 'task note'
            add(path, kind)
    if os.path.isdir(folder):
        for n in sorted(os.listdir(folder)):
            p = os.path.join(folder, n)
            if n.endswith('.md') and n != 'README.md' and not n.endswith('-backlog.md') and os.path.isfile(p):
                add(p, 'loose report in issues folder')
    plan_dirs = [os.path.join(root, 'docs', 'implementation-plans')]
    for entry in sorted(os.listdir(root)):
        p = os.path.join(root, entry, 'docs', 'implementation-plans')
        if os.path.isdir(p):
            plan_dirs.append(p)
    for top in plan_dirs:
        if not os.path.isdir(top):
            continue
        for path in walk(top, ('.md',), skip=('archive', 'node_modules', '.git')):
            try:
                with open(path, encoding='utf-8', errors='ignore') as f:
                    n = len(PLAN_OPEN.findall(f.read()))
            except OSError:
                n = 0
            if n:
                add(path, 'plan with open items', n)
    found.sort(key=lambda x: (x['date'], x['path']), reverse=True)
    return found


SWEPT_MARK = 'swept.json'


def run_bug_ids(run):
    with open(os.path.join(run, 'bugs.json'), encoding='utf-8') as f:
        data = json.load(f)
    bugs = data.get('bugs', []) if isinstance(data, dict) else data
    return [str(b.get('id')) for b in bugs]


def mark_run(run, outcomes):
    """Record that a bug hunt run was taken in: each bug's row ID, or why it has none."""
    ids = run_bug_ids(run)
    missing = [i for i in ids if i not in outcomes]
    unknown = [i for i in outcomes if i not in ids]
    if missing:
        raise SystemExit(f'not marked: every bug needs a row ID or a reason; missing {", ".join(missing)}')
    if unknown:
        raise SystemExit(f'not marked: {run} has no {", ".join(unknown)}')
    path = os.path.join(run, SWEPT_MARK)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump({'date': dt.date.today().isoformat(), 'bugs': {i: outcomes[i] for i in ids}}, f, indent=2)
        f.write('\n')
    return path


def group(found):
    """Source counts per folder, for splitting the reading between helpers."""
    out = {}
    for x in found:
        key = os.path.dirname(x['path'])
        out[key] = out.get(key, 0) + 1
    return dict(sorted(out.items()))


CODE_SPAN = re.compile(r'`([^`]+)`')
CITED_PATH = re.compile(r'(?<![\w/])(\.?[\w@-][\w@.-]*(?:/[\w@.-]+)*\.[A-Za-z][A-Za-z0-9]{0,5})(?::\d+)?(?![\w/])')


def cited_paths(row):
    text = ' '.join(v for k, v in row.items() if not k.startswith('_'))
    out = []
    for span in CODE_SPAN.findall(text):
        for m in CITED_PATH.finditer(span):
            if m.group(1) not in out:
                out.append(m.group(1))
    return out


def row_edited_at(folder, path, line):
    """Unix time of the commit that last changed a backlog line; now when the line is not committed."""
    out = git(folder, 'blame', '--porcelain', '-L', f'{line},{line}', '--', os.path.basename(path))
    m = re.search(r'^committer-time (\d+)', out, re.M)
    if not m or out.startswith('0' * 40):
        return int(dt.datetime.now().timestamp())
    return int(m.group(1))


def stale(folder, base, repo=None):
    """Rows whose cited files changed or went on `base` after the row was last written or swept."""
    repo = repo or git(folder, 'rev-parse', '--show-toplevel').strip() or folder
    swept = last_sweep(folder)
    swept_ts = int(dt.datetime.combine(swept, dt.time()).timestamp()) if swept else 0
    tracked = git(repo, 'ls-tree', '-r', '--name-only', base).splitlines()
    present = set(tracked)
    by_name = {}
    for p in tracked:
        by_name.setdefault(os.path.basename(p), []).append(p)
    out = []
    for path in backlog_files(folder):
        for row in parse_backlog(path)['rows']:
            since = max(swept_ts, row_edited_at(folder, path, row['_line']))
            found = []
            for cited in cited_paths(row):
                full = cited
                if full not in present and '/' not in full and len(by_name.get(full, [])) == 1:
                    full = by_name[full][0]
                if full in present:
                    log = git(repo, 'log', '--format=%h\t%ct\t%cs\t%s', base, '--', full)
                    commits = [c.split('\t') for c in log.splitlines()]
                    after = [f'{h} {d} {s}' for h, t, d, s in commits if int(t) > since]
                    found.append({'path': full, 'state': 'changed' if after else 'unchanged', 'commits': after})
                elif git(repo, 'log', '-1', '--format=%h', base, '--', full).strip():
                    last = git(repo, 'log', '-1', '--format=%h %cs %s', base, '--', full).strip()
                    found.append({'path': full, 'state': 'gone', 'commits': [last]})
                else:
                    found.append({'path': full, 'state': 'not in repo', 'commits': []})
            states = {f['state'] for f in found}
            if states & {'changed', 'gone'}:
                verdict = 'recheck'
            elif 'unchanged' in states:
                verdict = 'unchanged'
            else:
                verdict = 'no paths'
            out.append({'id': row.get('ID', ''), 'file': os.path.basename(path), 'verdict': verdict,
                        'since': dt.datetime.fromtimestamp(since).date().isoformat(), 'paths': found})
    order = {'recheck': 0, 'no paths': 1, 'unchanged': 2}
    out.sort(key=lambda r: order[r['verdict']])
    return out


# --- number and archive ------------------------------------------------------------------------------

SEV_ORDER = {'High': 0, 'Medium': 1, 'Low': 2}


def number(folder, stage, prefix, append=False):
    """Give each `| ? |` row of a staging file the next free ID, High first; optionally append to the backlog."""
    with open(stage, encoding='utf-8') as f:
        rows = [line.rstrip('\n') for line in f if re.match(r'^\|\s*\?\s*\|', line)]
    rows.sort(key=lambda r: SEV_ORDER.get(cells(r)[1].strip('* ') if len(cells(r)) > 1 else '', 3))
    start = int(next_id(folder, prefix).split('-')[1])
    out = [re.sub(r'^\|\s*\?\s*\|', f'| {prefix}-{start + i:03d} |', r, count=1) for i, r in enumerate(rows)]
    if append:
        target = next((p for p in backlog_files(folder)
                       if expected_prefix(p, parse_backlog(p)['rows']) == prefix), None)
        if target is None:
            raise SystemExit(f'no backlog for {prefix}- in {folder}')
        with open(target, encoding='utf-8') as f:
            text = f.read()
        text = re.sub(r'^updated: .*$', f'updated: {dt.date.today().isoformat()}', text, count=1, flags=re.M)
        if not text.endswith('\n'):
            text += '\n'
        with open(target, 'w', encoding='utf-8') as f:
            f.write(text + ''.join(r + '\n' for r in out))
    return out


def archive(folder, files):
    """Move reports into archive/ (git mv when tracked) and list every file that still names them."""
    root = git(folder, 'rev-parse', '--show-toplevel').strip() or os.path.abspath(folder)
    dest = os.path.join(folder, 'archive')
    os.makedirs(dest, exist_ok=True)
    moved = []
    for src in files:
        target = os.path.join(dest, os.path.basename(src))
        if os.path.exists(target):
            raise SystemExit(f'already in archive/: {target}')
        r = subprocess.run(['git', '-C', folder, 'mv', os.path.abspath(src), target], capture_output=True, text=True)
        if r.returncode != 0:
            os.rename(src, target)
        moved.append(os.path.basename(src))
    links = []
    skip = ('.git', 'node_modules', 'tmp', 'archive', 'worktrees')
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip and not d.startswith('.')]
        for n in filenames:
            if not n.endswith(('.md', '.html', '.json', '.py', '.txt')):
                continue
            p = os.path.join(dirpath, n)
            try:
                with open(p, encoding='utf-8', errors='ignore') as f:
                    for i, line in enumerate(f, 1):
                        if any(m in line for m in moved):
                            links.append(f'{os.path.relpath(p, root)}:{i}')
            except OSError:
                continue
    return {'moved': moved, 'links': sorted(links)}


# --- init --------------------------------------------------------------------------------------------

def profile_path(name):
    if os.path.isfile(name):
        return name
    return os.path.join(SKILL_DIR, 'references', 'projects', f'{name}.md')


def read_profile(path):
    """The `key: value` lines of the profile's fenced ```init block."""
    with open(path, encoding='utf-8') as f:
        m = re.search(r'```init\n(.*?)\n```', f.read(), re.S)
    if not m:
        raise SystemExit(f'{path} has no ```init block')
    out = {}
    for line in m.group(1).splitlines():
        if ':' in line:
            k, v = line.split(':', 1)
            out[k.strip()] = v.strip()
    return out


def readme_text(profile, types, today):
    rows = '\n'.join(f'| [{TYPES[t][0]}]({TYPES[t][0]}) | {TYPES[t][2]} | `{t}-` |' for t in types)
    surfaces = profile.get('surfaces')
    scope = f' in {surfaces}' if surfaces else ''
    explainers = f' ({profile["explainers"]})' if profile.get('explainers') else ''
    plans = f' ({profile["plans"]})' if profile.get('plans') else ''
    decisions = profile.get('decisions', 'where the project records decisions')
    return f'''---
status: open
updated: {today}
swept: never
evidence: "Rules for the living backlogs in this folder"
---
# {profile.get('title', 'Project')} known issues

This folder holds open issues only: defects, gaps and settings problems{scope} that still need work or a
decision. It is the one place to look before starting work in an area, and the one place to park an issue you
find but are not fixing now.

It is not a guide to how the code works{explainers}, not a record of how something was built{plans}, and not a
ticket system: a row may point at its ticket number.

## The backlogs

| File | What goes in it | ID prefix |
|---|---|---|
{rows}

Security wins over every other type. Otherwise file an issue where the fix lives: a change to what is shown or
how it is laid out is UX; a change to what the system calculates, stores, sends or refuses is functional; a
change to a setting rather than code is environment.

If a new kind of issue fits none of them, start a new backlog file with its own prefix and add a row above.

## How to manage an item

- **Add:** a new row at the bottom of the right table, with the next free number for that prefix. Numbers are
  never reused, so a plan or commit that cites an ID keeps pointing at the same issue.
- **Each row says:** severity, area, where the fix goes, what happens (role, screen or route, `file:line`, how
  to see it again), the fix wanted, status, what it was last checked against, and where it came from.
- **Severity:** High loses money or work, does something the person did not mean, cannot be undone, or exposes
  data; Medium slows people down, misleads, or looks inconsistent; Low is polish.
- **Status:** Open (ready to work on), Blocked (waiting on a decision; say whose), Partly (say what is left),
  Unchecked (from a report, not yet confirmed against the code), Parked (a fix plan exists and building it
  waits; name the plan).
- **Fixed:** delete the row in the same change as the fix, or as soon as the fix is merged.
- **Decided not to fix:** delete the row and record the decision in {decisions}.
- **Found in a session:** any issue you see and do not fix gets a row before the session ends. Say where you
  saw it and how to see it again.

## Picking up work

Start with High, then Medium. Before fixing, check the finding still happens. Treat a bug as a category: search
for the same problem elsewhere and add any you find here.

## The archive

`archive/` holds the reports these rows came from. Every issue still open in them has a row in a backlog, so do
not work from the archive directly. A new report goes into `archive/` once its open items are copied in.
'''


def backlog_text(prefix, today):
    _, title, what = TYPES[prefix]
    header = '| ' + ' | '.join(DEFAULT_COLUMNS) + ' |'
    rule = '|' + '---|' * len(DEFAULT_COLUMNS)
    return f'''---
status: open
updated: {today}
evidence: "Living backlog: rows are added when found and deleted when fixed"
---
# {title}

{what} How to add, work on and close an item: [README.md](README.md).

{header}
{rule}
'''


def init(folder, profile, types):
    today = dt.date.today().isoformat()
    os.makedirs(os.path.join(folder, 'archive'), exist_ok=True)
    plan = [(os.path.join(folder, 'README.md'), readme_text(profile, types, today))]
    plan += [(os.path.join(folder, TYPES[t][0]), backlog_text(t, today)) for t in types]
    clash = [p for p, _ in plan if os.path.exists(p)]
    if clash:
        raise SystemExit('refusing to overwrite: ' + ', '.join(clash))
    for path, text in plan:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)
    return [p for p, _ in plan]


# --- main --------------------------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('scan')
    s.add_argument('root')
    s.add_argument('--all', action='store_true')
    s.add_argument('--since')
    s.add_argument('--json', action='store_true')
    s.add_argument('--group', action='store_true')
    s = sub.add_parser('number')
    s.add_argument('folder')
    s.add_argument('stage')
    s.add_argument('prefix')
    s.add_argument('--append', action='store_true')
    s = sub.add_parser('archive')
    s.add_argument('folder')
    s.add_argument('files', nargs='+')
    s = sub.add_parser('mark-run')
    s.add_argument('run')
    s.add_argument('outcomes', nargs='+', help='BUG-001=FN-031 or BUG-002="duplicate of FN-031"')
    s = sub.add_parser('lint')
    s.add_argument('folder')
    s.add_argument('--json', action='store_true')
    s = sub.add_parser('next-id')
    s.add_argument('folder')
    s.add_argument('prefix')
    s = sub.add_parser('stats')
    s.add_argument('folder')
    s.add_argument('--json', action='store_true')
    s = sub.add_parser('stale')
    s.add_argument('folder')
    s.add_argument('--base', default='HEAD', help='the ref rows are judged against, e.g. origin/dev')
    s.add_argument('--repo', help='the code repo, when it is not the one holding the folder')
    s.add_argument('--json', action='store_true')
    s = sub.add_parser('init')
    s.add_argument('folder')
    s.add_argument('--profile', help='a profile name (clubmatch, erik, inspection-worx) or a path')
    s.add_argument('--project', help='project title, when there is no profile')
    s.add_argument('--types')
    a = ap.parse_args(argv)

    if a.cmd == 'scan':
        root = os.path.abspath(a.root)
        since = None
        if a.since:
            since = dt.date.fromisoformat(a.since)
        elif not a.all:
            since = last_sweep(os.path.join(root, 'docs', 'issues-info-docs'))
        found = scan(root, since)
        if a.json:
            print(json.dumps({'since': since.isoformat() if since else None, 'sources': found}, indent=2))
        elif a.group:
            print(f'sources since {since or "the start"}: {len(found)}')
            for folder, n in group(found).items():
                print(f'  {n:>4}  {folder}')
        else:
            print(f'sources since {since or "the start"}: {len(found)}')
            for x in found:
                print(f'  {x["date"]}  {x["kind"]:<30} {x["issue_lines"]:>4}  {x["path"]}')
        return 0
    if a.cmd == 'mark-run':
        outcomes = {}
        for item in a.outcomes:
            bug, sep, outcome = item.partition('=')
            if not sep or not outcome.strip():
                raise SystemExit(f'give each bug as <id>=<row ID or reason>: {item}')
            outcomes[bug.strip()] = outcome.strip()
        print('wrote ' + mark_run(a.run, outcomes))
        return 0
    if a.cmd == 'lint':
        problems = lint(a.folder)
        if a.json:
            print(json.dumps(problems, indent=2))
        else:
            for p in problems:
                print(f'{p["file"]}:{p["line"]}: {p["problem"]}')
            print(f'{len(problems)} problem(s)')
        return 1 if problems else 0
    if a.cmd == 'next-id':
        prefix = a.prefix.rstrip('-').upper()
        print(next_id(a.folder, prefix))
        return 0
    if a.cmd == 'stats':
        st = stats(a.folder)
        if a.json:
            print(json.dumps(st, indent=2))
        else:
            for name, x in st['files'].items():
                sev = ', '.join(f'{k} {v}' for k, v in sorted(x['severity'].items()))
                status = ', '.join(f'{k} {v}' for k, v in sorted(x['status'].items()))
                print(f'{name}: {x["rows"]} ({sev}; {status})')
            print(f'total: {st["total"]}')
        return 0
    if a.cmd == 'stale':
        rows = stale(a.folder, a.base, a.repo)
        if a.json:
            print(json.dumps(rows, indent=2))
            return 0
        for r in rows:
            print(f'{r["verdict"]:<9}  {r["id"]}  (row or sweep {r["since"]})')
            for p in r['paths']:
                if p['state'] == 'unchanged':
                    continue
                print(f'             {p["state"]:<11} {p["path"]}')
                for c in p['commits'][:5]:
                    print(f'                         {c}')
        counts = {}
        for r in rows:
            counts[r['verdict']] = counts.get(r['verdict'], 0) + 1
        print(', '.join(f'{k} {v}' for k, v in counts.items()))
        return 0
    if a.cmd == 'number':
        for r in number(a.folder, a.stage, a.prefix.rstrip('-').upper(), append=a.append):
            print(r)
        return 0
    if a.cmd == 'archive':
        res = archive(a.folder, a.files)
        print('moved: ' + ', '.join(res['moved']))
        print(f'files that still name them ({len(res["links"])}):')
        for x in res['links']:
            print('  ' + x)
        return 0
    if a.cmd == 'init':
        if not a.profile and not a.project:
            raise SystemExit('give --profile <name or path> or --project <title>')
        profile = read_profile(profile_path(a.profile)) if a.profile else {}
        if a.project:
            profile['title'] = a.project
        raw = a.types or profile.get('types') or ','.join(DEFAULT_TYPES)
        types = [t.strip().upper() for t in raw.split(',') if t.strip()]
        unknown = [t for t in types if t not in TYPES]
        if unknown:
            raise SystemExit(f'unknown type(s): {", ".join(unknown)}; known: {", ".join(TYPES)}')
        for p in init(a.folder, profile, types):
            print('wrote ' + p)
        return 0
    return 2


if __name__ == '__main__':
    sys.exit(main())

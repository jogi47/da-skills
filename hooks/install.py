#!/usr/bin/env python3
"""Link the global hooks into ~/.claude/hooks and register them in ~/.claude/settings.json.

Safe to run again: an existing link to this folder or an existing settings entry is left as it is. A real file (not a
link) already at a hook's path is left alone and reported, so nothing of the person's is overwritten.
Run on a new machine, or after adding a hook to HOOKS: python3 hooks/install.py
"""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
# hook file -> (event, matcher)
HOOKS = {
    'block-dangerous-git.sh': ('PreToolUse', 'Bash'),
}


def install(home):
    hooks_dir, settings_path = home / '.claude' / 'hooks', home / '.claude' / 'settings.json'
    hooks_dir.mkdir(parents=True, exist_ok=True)
    settings = json.loads(settings_path.read_text()) if settings_path.exists() else {}
    report = []
    for name, (event, matcher) in HOOKS.items():
        link, target = hooks_dir / name, HERE / name
        if link.is_symlink() and link.resolve() == target:
            report.append(f'{name}: already linked')
        elif link.exists() or link.is_symlink():
            report.append(f'{name}: left alone, {link} is not a link to {target}')
        else:
            link.symlink_to(target)
            report.append(f'{name}: linked')
        command = f'~/.claude/hooks/{name}'
        entries = settings.setdefault('hooks', {}).setdefault(event, [])
        if any(h.get('command') == command for e in entries for h in e.get('hooks', [])):
            report.append(f'{name}: already registered under {event}')
        else:
            entries.append({'matcher': matcher, 'hooks': [{'type': 'command', 'command': command}]})
            report.append(f'{name}: registered under {event}')
    settings_path.write_text(json.dumps(settings, indent=2) + '\n')
    return report


if __name__ == '__main__':
    print('\n'.join(install(Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home())))

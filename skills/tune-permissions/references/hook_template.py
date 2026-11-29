#!/usr/bin/env python3
"""Template for a Claude Code PreToolUse guard. Copy it into the project's hooks folder, rename it, and
change DANGEROUS, ALLOWED, REASON and the two test lists. Standard library only.

Claude Code runs it before each matching tool call with JSON on stdin (tool_name, tool_input, cwd, ...).
It blocks by printing a deny decision; it lets everything else go on to the normal rules by exiting 0.

    python3 guard.py --test     runs the must-block and must-pass lists (do this before registering it)

Register it in the project's settings:
    "hooks": {"PreToolUse": [{"matcher": "Bash|Read|Grep",
                              "hooks": [{"type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/.claude/hooks/guard.py\""}]}]}
and replay it over the project's history first (tune-permissions scan_prompts.py --replay-hook).
"""
import json
import os
import re
import sys

# What to refuse, matched against one simple command (or a file path for Read/Grep/Edit/Write).
DANGEROUS = re.compile(r'(^|/)\.mcp\.json$|(^|/)opencode\.json$')
# Forms the project's rules allow even though they look like DANGEROUS (keep this list honest).
ALLOWED = re.compile(r'\.example$')
# The message the agent sees: what was blocked, why, and the right way to do the task.
REASON = ('Blocked: this file holds credentials. Read only the facts you need with the project helper '
          '(for example tools/mcp-facts), never the whole file.')
READERS = {'cat', 'head', 'tail', 'less', 'more', 'bat', 'strings', 'base64', 'xxd', 'grep', 'rg', 'sed', 'awk',
           'jq', 'cp', 'scp', 'source', '.'}
WRAPPERS = {'sudo', 'command', 'time', 'nice', 'env', 'exec', 'builtin', 'nohup'}


def strip_shell_text(command):
    """Remove heredoc bodies and quoted strings, so text a command only carries (a script being written,
    a commit message) is not mistaken for what it runs. Keep quoted words that are plain file names."""
    command = re.sub(r"<<-?\s*['\"]?(\w+)['\"]?.*?\n.*?\n\1\b", ' ', command, flags=re.S)
    command = re.sub(r'"([^"\s$`]*)"', r'\1', command)        # "file.json" -> file.json
    command = re.sub(r"'([^'\s]*)'", r'\1', command)
    command = re.sub(r'"(?:\\.|[^"\\])*"', '""', command, flags=re.S)
    return re.sub(r"'[^']*'", "''", command)


def simple_commands(command):
    for part in re.split(r'\n|&&|\|\||;|\||\$\(|`|\)', strip_shell_text(command)):
        words = part.split()
        while words and (re.match(r'^[A-Za-z_][A-Za-z0-9_]*=', words[0]) or os.path.basename(words[0]) in WRAPPERS):
            words = words[1:]
        if words and words[0] == 'timeout' and len(words) > 2:
            words = words[2:]
        if words:
            yield words


def decide(event):
    """Return a reason to block, or None to let the call go on to the normal rules."""
    tool, data = event.get('tool_name'), event.get('tool_input') or {}
    if tool in ('Read', 'Edit', 'Write', 'Grep'):
        path = data.get('file_path') or data.get('path') or ''
        return REASON if DANGEROUS.search(path) and not ALLOWED.search(path) else None
    if tool != 'Bash':
        return None
    for words in simple_commands(data.get('command', '')):
        if os.path.basename(words[0]) not in READERS:
            continue
        for operand in words[1:]:
            if not operand.startswith('-') and DANGEROUS.search(operand) and not ALLOWED.search(operand):
                return REASON
    return None


MUST_BLOCK = [
    {'tool_name': 'Bash', 'tool_input': {'command': 'cat .mcp.json'}},
    {'tool_name': 'Bash', 'tool_input': {'command': 'cd x && grep -n url "opencode.json" | head'}},
    {'tool_name': 'Read', 'tool_input': {'file_path': '/repo/.mcp.json'}},
]
MUST_PASS = [
    {'tool_name': 'Bash', 'tool_input': {'command': 'ls -la .mcp.json'}},                    # names, not contents
    {'tool_name': 'Bash', 'tool_input': {'command': 'git check-ignore -v .mcp.json'}},
    {'tool_name': 'Bash', 'tool_input': {'command': "cat > note.md <<'EOF'\ndo not cat .mcp.json\nEOF"}},
    {'tool_name': 'Bash', 'tool_input': {'command': 'git commit -m "stop reading .mcp.json"'}},
    {'tool_name': 'Read', 'tool_input': {'file_path': '/repo/.mcp.json.example'}},
]


def test():
    wrong = [('should block', e) for e in MUST_BLOCK if not decide(e)]
    wrong += [('should pass', e) for e in MUST_PASS if decide(e)]
    for what, e in wrong:
        print(f'FAIL {what}: {json.dumps(e["tool_input"])}')
    print('ok' if not wrong else f'{len(wrong)} failing')
    return 1 if wrong else 0


def main():
    if '--test' in sys.argv:
        sys.exit(test())
    try:
        event = json.load(sys.stdin)
    except ValueError:
        sys.exit(0)  # not our input: let the normal rules decide
    reason = decide(event)
    if reason:
        print(json.dumps({'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'deny',
                                                 'permissionDecisionReason': reason}}))
    sys.exit(0)


if __name__ == '__main__':
    main()

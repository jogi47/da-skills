# Global hooks

Claude Code hooks that apply on every project, kept here so they are versioned like the skills. Each is linked from
`~/.claude/hooks/<name>` to this folder and registered in `~/.claude/settings.json`.

| Hook | Event and matcher | What it does |
| --- | --- | --- |
| `block-dangerous-git.sh` | `PreToolUse`, `Bash` | Refuses force pushes, `git reset --hard`, forced `git clean`, `git branch -D`, `git checkout .` and `git restore .`. It matches the whole command text, so a command that only mentions one of these (in an echo or a test string) is refused too: keep such text in a file. |

On a new machine, run `python3 hooks/install.py` from the repo root. It links each hook into `~/.claude/hooks/` and
adds its entry to `~/.claude/settings.json`, and it is safe to run again: it skips what is already there and never
replaces a real file. A new hook goes in this folder, in the `HOOKS` table at the top of `install.py` and in the table
above.

Edit the hook here, never through the link's target path in another copy.

# da-skills: rules for coding agents

This repository is the single source of truth for Jigar's global skills. Every installed skill is a
symlink from both `~/.claude/skills/<name>` and `~/.agents/skills/<name>` to `skills/<name>` here.
An edit here reaches every agent at once. [skills-status.md](skills-status.md) lists each skill as
installed, retired or archived; [README.md](README.md) describes the installed ones.

- Edit skills here only. Never copy a skill into `~/.claude/skills` or `~/.agents/skills`, and never
  edit it through another copy. Both global folders hold symlinks, not folders.
- Link a skill from both global folders, straight to `skills/<name>` here (not one link pointing
  through the other).
- A skill with no global symlink is retired on purpose. Do not link it again unless Jigar names that
  skill. Archived skills live in `skills/archive/` and are retired too.
- Every retired and archived skill has `disable-model-invocation: true`.
- When a skill is added, linked, retired or archived, update `skills-status.md` and the README list in
  the same commit.
- A skill used by one project belongs in that project's workspace (`<workspace>/.claude/skills`), not
  here.
- Commit on `main`; this repository uses no branches.

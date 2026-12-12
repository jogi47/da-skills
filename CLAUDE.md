# da-skills: rules for coding agents

This repository is the single source of truth for Jigar's global skills. Every installed skill is a
symlink from both `~/.claude/skills/<name>` and `~/.agents/skills/<name>` to `skills/<name>` here.
An edit here reaches every agent at once. [skills-status.md](skills-status.md) lists each skill as
installed, retired or archived; [README.md](README.md) describes the installed ones.

- Edit skills here only. Never copy a skill into `~/.claude/skills` or `~/.agents/skills`, and never
  edit it through another copy. Both global folders hold symlinks, not folders.
- Link a skill from both global folders, straight to `skills/<name>` here (not one link pointing
  through the other).
- Only installed skills sit directly in `skills/`. Retired skills live in `skills/retired/` and
  archived skills in `skills/archive/`; neither is linked anywhere, on purpose. Do not bring one back
  unless Jigar names that skill. To retire a skill, remove both symlinks, move it to
  `skills/retired/` with `git mv` and add `disable-model-invocation: true`.
- Every retired and archived skill has `disable-model-invocation: true`.
- A manual skill also has `agents/openai.yaml` with `policy:` / `allow_implicit_invocation: false`, since
  Codex ignores `disable-model-invocation`. Add or remove the two together, here and in agent-dev and
  agent-test.
- When a skill is added, linked, retired or archived, update `skills-status.md` and the README list in
  the same commit, and the page in `docs/readme-docs/` that covers its group (the user guide; its README
  lists the pages). A change to when a skill runs or what it hands to another skill updates that page too.
- A skill used by one project belongs in that project's workspace (`<workspace>/.claude/skills`), not
  here.
- Global Claude Code hooks live in `hooks/`, each linked from `~/.claude/hooks/<name>`; edit them here
  only. [hooks/README.md](hooks/README.md) lists them and how to install them on a new machine.
- When a skill tells the agent to use another skill that is manual (`disable-model-invocation: true`),
  give that skill's file path (`~/.claude/skills/<name>/SKILL.md`) and say to read it: the Skill tool
  cannot load a manual skill.
- Commit on `main`; this repository uses no branches.

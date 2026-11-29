---
name: git-commit
disable-model-invocation: true
description: Commit already staged Git changes using a conventional commit message. Use when the user explicitly wants to create a commit from the current index only, without auto-staging files.
---

# Git Commit

Use this skill only when the user explicitly asks to commit already staged changes.

## Workflow

1. Verify staged changes exist.
- Run `git diff --cached --name-only`.
- If nothing is staged, stop and report that no staged changes are available to commit.

2. Review the staged diff.
- Inspect staged changes only.
- Ignore unstaged and untracked files unless the user asks for them.

3. Draft the commit message.
- Use `type(scope): description`.
- Allowed types: `feat`, `fix`, `test`, `refactor`, `docs`, `style`, `chore`, `perf`, `ci`, `build`, `revert`.
- Keep type, scope, and subject lowercase.
- Use imperative mood.
- Keep the subject line at 72 characters or fewer.
- Do not end the subject with a period.
- Keep optional body lines at 100 characters or fewer.
- Keep optional footer lines at 100 characters or fewer.
- Prefer a specific subject that names the behavior or module changed.
- Avoid vague subjects like `update files`, `make changes`, `misc`, or `wip`.
- If staged changes span unrelated concerns, do not block the commit. Use a broader but accurate subject, or add a body that names the separate concerns.
- Add a body when the diff has multiple related changes or the reason is not obvious.
- In the body, explain what changed and why; do not restate file names mechanically.

4. Preflight the exact commit message.
- Write the complete message to a temporary file outside the repository.
- When the repository provides commitlint, run
  `npx commitlint --edit <temporary-message-file>` before `git commit`.
- If commitlint is unavailable, verify every subject, body, and footer line
  against the limits above.
- Revise and revalidate any rejected message before running repository hooks.

5. Commit non-interactively.
- Run `git commit -F <temporary-message-file>` so the validated message is used
  unchanged.
- Commit only the staged changes.
- Return the commit SHA and final subject line.

## Guardrails

- Do not stage files automatically.
- Do not amend, rebase, reset, restore, or force-push unless explicitly asked.
- Do not add generated-by or co-author trailers unless the user asked for them.

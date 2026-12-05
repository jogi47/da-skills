#!/bin/bash
# PreToolUse hook (Bash): block destructive git commands before they run.
# Based on mattpocock/skills git-guardrails-claude-code, changed so a plain
# `git push` is allowed (the user permits pushes case by case) while force
# pushes stay blocked.

INPUT=$(cat)
COMMAND=$(echo "$INPUT" | jq -r '.tool_input.command // empty')

DANGEROUS_PATTERNS=(
  "git push.*(--force|[[:space:]]-f([[:space:]]|$))"
  "git push.*[[:space:]]\\+[^[:space:]]"
  "git reset --hard"
  "git clean .*(-[a-zA-Z]*f|--force)"
  "git branch -D"
  "git checkout \\."
  "git restore \\."
)

for pattern in "${DANGEROUS_PATTERNS[@]}"; do
  if echo "$COMMAND" | grep -qE -- "$pattern"; then
    echo "BLOCKED: '$COMMAND' matches dangerous pattern '$pattern'. The user has prevented you from doing this." >&2
    exit 2
  fi
done

exit 0

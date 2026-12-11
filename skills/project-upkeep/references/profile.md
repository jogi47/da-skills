# The upkeep section of cli-tools.json

The pass reads the project's existing `.claude/cli-tools.json` (the manifest `maintain-cli-tools` defines in
`~/.claude/skills/maintain-cli-tools/references/manifest.md`) and one extra top-level section, `upkeep`. Paths are
relative to the workspace root, the folder holding `.claude/`.

| Field | Meaning |
|---|---|
| `issues` | the issue folder; default `docs/issues-info-docs` |
| `issues_write` | how new rows may land, in a plain sentence from the workspace rules (for example "in a worktree under tmp/worktrees/upkeep, landed on jp-dev") |
| `repos` | product repositories the tools do not already name, so `delta` reads them too |
| `agent_test` | the project's key in agent-test (`skills/test-session/projects/<key>.md`, `integrations/<key>/`) |
| `agent_test_watch` | more paths whose change should send a reader to agent-test's profile (the seed tool's folder and the launch config are always watched) |
| `agent_dev` | `{repo, project}`: agent-dev's checkout and the project file name (`projects/<project>.json`) |
| `layers` | optional extra layers: `{id, covers, look_for, prefix, fixer}` per entry, checked only when the delta touches `covers` |

## Example (ERIK)

```json
"upkeep": {
  "issues": "docs/issues-info-docs",
  "issues_write": "Tracked in the product repo: write in a worktree tmp/worktrees/upkeep/erik-platform on claude/upkeep cut from origin/jp-dev, commit, then land on jp-dev and push in one step",
  "agent_test": "erik",
  "agent_test_watch": ["apps/api/src/auth", "apps/api/.env.example"],
  "agent_dev": {"repo": "../agent-dev", "project": "erik"},
  "layers": [
    {"id": "explainers", "covers": ["apps/", "packages/"], "look_for": "an explainer in docs/readme-docs that the change makes wrong", "prefix": "TD", "fixer": "doc-tidy"}
  ]
}
```

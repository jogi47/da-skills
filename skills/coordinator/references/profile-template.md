# Coordinator profile template

Copy this into a workspace as `.claude/coordinator-profile.md` and fill in each section from the
workspace's own rule files, build files and pipeline files. The profile lives with the workspace, never in
this skill: it names the repo's commands, which change with the repo, and often client detail that must not
leave the team. Keep it short; point at the workspace's rule files rather than repeating them.

```markdown
# Coordinator profile: <project> (<workspace folder>)

What the coordinator skill needs to know about this workspace. The workspace's own rule files still apply
in full; this file only fills in what the skill leaves to the workspace.

## Repos

- Each product repo, what it holds, and any folder to ignore.
- Whether the workspace folder is itself a git repo with the product repos nested inside (then no worktree
  of the workspace folder, and sessions reach the repos by absolute path).

## Branches

- Base: what the user names for the batch, otherwise <branch>. When to use another base instead.
- Integration branch `claude/<topic>-int`, children `claude/<topic>-<slice>`, cut from the base with
  `--no-track`.
- Which pushes start a pipeline (the trigger files, read on <date>). Pushes to `claude/*` must start none.
- What enforces "agents commit, merge and push `claude/*` freely" (a hook, allow rules).
- Merge style: how a child's branch comes into the integration branch, and the conflict step a child's
  brief gives it. Leave it out to keep the default, `git merge --no-ff` and "merge the integration branch
  into your own branch". Name another when merge commits must stay out of the history the base feeds (for
  example `git merge --ff-only`, else `git cherry-pick`).
- How the gated integration head comes back to the base: the exact commands, the checks before them, and
  whether that needs a further word from the user.
- What still needs the user's message (merging the upstream branch in, rebase, force push, deleting a
  branch, pull requests).
- Any order across repos (for example, backend before the frontend that depends on it).

## Worktree setup

- Where worktrees go (integration branch and each child), and the create command.
- The commands a new worktree needs before its first commit (dependencies, shared builds, local settings),
  each alone in its call.
- What a worktree lacks (git-ignored rule files, skills) and where a child reads them instead.

## Pull requests

- Whether a batch opens a pull request at all, and when (for example, none when the base is a personal
  working branch).
- The command, its title rules, and where body files go.
- Who merges, and with what command. Pipelines never queued, re-run or cancelled.

## Children's targeted checks

| Area | While working | Once, on the reported commit |
| --- | --- | --- |
| <area> | <scoped command: one test, affected tests> | <full suite for that area> |

Plus how a child proves behaviour from the outside, and the project skills that carry the steps.

## Machine capacity

- Which machine the children run on (this Mac, a worker), and the most heavy children at once there
  (full suites, builds, emulators, local app stacks). The skill's default is two.
- The volume the worktrees use and the free-disk floor below which no new worktree is made. The skill's
  default is 20 GB.
- What else runs there and takes a share (a CI poller, the user's own runs).

## Shared local services

- Each shared database, server, port, emulator or session, and who may own it at a time.
- What children never touch (the user's own runs, shared environments).

## Gate (full checks on each integration head)

The numbered full checks, run in the integration worktree, reporting the SHA.

## Docs and writing

- Where plans go, the writing checker, and where working files go (`tmp/tasks/<topic>/`).
```

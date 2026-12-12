---
name: tappable-backups
description: Back up, check, restore and put back the local files Git does not keep (env files, keys, client material, tmp/keep, Claude memory and settings, agent-dev and agent-test set-up) for every Tappable workspace and the home folder, using the tappable-backups repository and its ./hub command. Use when asked to back up, to check how old the backups are, to restore a project or a whole new Mac, to add a workspace or a path to the backup, or to find out what would be lost if this Mac were lost.
disable-model-invocation: true
---

# Tappable backups

The repository is `~/tappable-repos/tappable-backups` (remote `jogi47/back-tap`). Its `README.md` is the
manual; read it before a restore, a profile change or a code change. A routine backup needs only this
skill. Every action goes through `./hub` in that folder. This skill lives in da-skills; on a new Mac it
loads once da-skills is cloned and the machine backup has put the skill links back.

## Rules

- Never ask for, print or pass the backup password. It is in Keychain; on a new Mac the user types it
  at `./hub setup`.
- Commit and push this repository on `master` after a backup without asking: stage only `backups/`,
  `profiles/`, `projects.json`, `repos.json` and `settings.json`, unless the task changed other files.
- A restore always goes to a new folder under `~/Restores/`. Only `put-back` writes into real places,
  and it never overwrites a different file unless the user agreed to `--force` for those files.
- `./hub backup` warns about a checkout with no `origin` remote, because `./hub clone` cannot bring it
  back. `~/playgrounds/assistant-toolbox` gives this warning until the user gives it a remote; that is
  expected. Mention any such warning in the report; never create a remote or push it yourself.

## Routine backup

1. `./hub status`. Each project prints `last backup today`, `last backup N days ago` (with `OLD`
   after it when older than 7 days) or `never backed up on this machine`. The last line says whether the
   repository is committed and pushed. Note anything old, missing or not pushed.
2. `./hub backup`, in the background. All projects take from about 2 minutes, when little changed, to
   10 minutes, when large folders changed. It fails per project and carries on.
3. For a failed project, read the error. `Backup source is missing` or `Required backup file is missing`
   means the profile in `profiles/<project>.json` names a path that has gone: check with the user
   whether it moved or can be dropped, edit the profile, and back up that project again.
4. Commit and push:

   ```bash
   git add -A backups profiles projects.json repos.json settings.json
   git commit -m "Back up all projects"
   git push origin master
   ```

5. Report each project's result, any warning, the commit id and how long the backup took.

## What is covered, and gaps

A workspace profile with source `.` takes every file Git does not track, at any depth, apart from
`scripts/backup/excludes.txt` and `tmp/` other than `tmp/keep`. To check a gap, run
`./hub inventory <project>`, or list a backup's files with
`restic -r backups/<project>-restic ls latest` using
`RESTIC_PASSWORD_COMMAND="security find-generic-password -s <service from settings.json> -w"`.
To cover something new, add its path to `sources` (or to `required_files` if it must never be
missed) in the right profile; home-folder paths go in `profiles/machine.json`. Back up that project
and confirm the file is in the new backup.

For an audit of what this Mac holds that neither Git nor the backup has, also check each checkout
for commits on no remote (`git log --branches --not --remotes`) and stashes, and repositories with no
remote at all.

## Restoring

- **One file or one project:** `./hub restore <project> ~/Restores/<name>`, then copy what is needed
  from that folder. Files sit at their path inside the project; `_home/` holds files from outside it.
- **A whole new Mac:** follow the README section "Restoring on a new Mac" in order. The machine project
  comes first because it holds the SSH keys that `./hub clone` needs.
- After `put-back`, report the files it listed as different and ask before using `--force`.

## Adding a workspace

`./hub add ~/tappable-repos/<folder>` registers it and lists its env and key files in
`profiles/<id>.json`. Review the profile with the user, back it up, and commit.

## Changing the code

The scripts are in `scripts/`; their tests run with `python3 -m unittest` in `scripts/` and in
`scripts/backup/` (several minutes; restic required). Add a test for any change to what is selected,
restored or put back.

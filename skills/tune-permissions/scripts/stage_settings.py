#!/usr/bin/env python3
"""Stage permission changes in a scratch folder and build one script the user runs to apply them.

An agent must not widen its own permissions, so it never edits a live settings file or hook. Instead:

    stage_settings.py stage --project .                 # copy the live files into the staging folder
    (edit the staged copies with the file-edit tool; add new hook files under staged/)
    stage_settings.py build --project .                 # check, diff, and write apply.sh
    bash <project>/tmp/skills/tune-permissions/apply.sh # the user runs this

apply.sh refuses to run if a live file changed after staging, backs up every file it replaces, copies the
staged files in, runs the project's generator and settings tests when it has them, and prints the undo
command.
"""

import argparse
import datetime as dt
import hashlib
import json
import os
import shlex
import shutil
import sys
from pathlib import Path

GENERATORS = ["scripts/agent-policy/sync.py"]
# (path that must exist, command run after the generator)
SETTINGS_CHECKS = [
    ("scripts/agent-policy/sync.py", "python3 scripts/agent-policy/sync.py --check"),
    ("scripts/agent-policy/tests", "python3 -m unittest discover -s scripts/agent-policy/tests"),
]
PERMISSION_LISTS = ("allow", "ask", "deny")


def staging_root(project):
    tmp = project / "tmp"
    if not tmp.is_dir():
        sys.exit(f"{tmp} does not exist; create a gitignored tmp/ or pass --staging")
    return tmp / "skills" / "tune-permissions"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def live_targets(project, include_user):
    targets = {"project/settings.json": project / ".claude" / "settings.json"}
    if include_user:
        targets["user/settings.json"] = Path.home() / ".claude" / "settings.json"
    return targets


def cmd_stage(args):
    project = Path(args.project).resolve()
    root = Path(args.staging).resolve() if args.staging else staging_root(project)
    staged = root / "staged"
    if staged.exists() and not args.force:
        sys.exit(f"{staged} already exists; build or delete it first, or pass --force")
    if staged.exists():
        shutil.rmtree(staged)
    staged.mkdir(parents=True)
    manifest = {"project": str(project), "staged_at": dt.datetime.now().isoformat(timespec="seconds"), "files": {}}
    for rel, live in live_targets(project, args.user).items():
        if not live.exists():
            continue
        dest = staged / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(live, dest)
        manifest["files"][rel] = {"live": str(live), "sha256": sha(live)}
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Staged in {staged}:")
    for rel, f in manifest["files"].items():
        print(f"  {staged / rel}  (from {f['live']})")
    print("Edit those copies. A new hook goes under staged/project/hooks/<name>; it is installed into .claude/hooks/.")


def load_json(path):
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError as e:
        sys.exit(f"{path} is not valid JSON: {e}")


def hook_commands(settings):
    out = set()
    for event, entries in (settings.get("hooks") or {}).items():
        for entry in entries or []:
            for h in entry.get("hooks", []):
                out.add((event, entry.get("matcher", ""), h.get("command", "")))
    return out


def diff_settings(old, new):
    lines, problems = [], []
    po, pn = old.get("permissions", {}), new.get("permissions", {})
    for key in PERMISSION_LISTS:
        a, b = po.get(key, []), pn.get(key, [])
        removed = [r for r in a if r not in b]
        added = [r for r in b if r not in a]
        dups = len(b) - len(set(b))
        for r in removed:
            lines.append(f"  - {key}: {r}")
        for r in added:
            lines.append(f"  + {key}: {r}")
        if dups:
            lines.append(f"  ! {key}: {dups} duplicate entries")
        if key == "deny" and removed:
            problems.append(f"removes deny entries: {removed}")
    for event, matcher, command in hook_commands(old) - hook_commands(new):
        problems.append(f"removes hook {event} [{matcher}] {command}")
    for event, matcher, command in hook_commands(new) - hook_commands(old):
        lines.append(f"  + hook {event} [{matcher}] {command}")
    mode = pn.get("defaultMode")
    if mode in ("bypassPermissions",) or new.get("skipDangerousModePermissionPrompt"):
        problems.append(f"turns on a bypass mode ({mode})")
    so, sn = old.get("sandbox", {}), new.get("sandbox", {})
    if so.get("enabled") and not sn.get("enabled"):
        problems.append("turns the sandbox off")
    for k in ("denyRead", "denyWrite"):
        a = (so.get("filesystem") or {}).get(k, [])
        b = (sn.get("filesystem") or {}).get(k, [])
        if [x for x in a if x not in b]:
            problems.append(f"removes sandbox {k} entries")
    ao, an = old.get("autoMode", {}), new.get("autoMode", {})
    for k in set(ao) | set(an):
        a, b = ao.get(k, []), an.get(k, [])
        if b and b[0] != "$defaults" and a and a[0] == "$defaults":
            problems.append(f"autoMode.{k} no longer starts with $defaults")
        for r in [x for x in a if x not in b]:
            lines.append(f"  - autoMode.{k}: {r}")
        for r in [x for x in b if x not in a]:
            lines.append(f"  + autoMode.{k}: {r}")
    other = sorted(k for k in set(old) | set(new)
                   if k not in ("permissions", "hooks", "sandbox", "autoMode") and old.get(k) != new.get(k))
    for k in other:
        lines.append(f"  ~ {k} changed")
    return lines, problems


def cmd_build(args):
    project = Path(args.project).resolve()
    root = Path(args.staging).resolve() if args.staging else staging_root(project)
    staged = root / "staged"
    manifest_path = root / "manifest.json"
    if not manifest_path.exists():
        sys.exit("nothing staged; run `stage` first")
    manifest = json.loads(manifest_path.read_text())

    copies, summary, problems = [], [], []
    for rel, f in manifest["files"].items():
        live, new = Path(f["live"]), staged / rel
        new_json = load_json(new)
        if sha(live) != f["sha256"]:
            problems.append(f"{live} changed after staging; re-run `stage --force` and redo the edits")
            continue
        lines, probs = diff_settings(load_json(live), new_json)
        problems += [f"{live}: {p}" for p in probs]
        if lines:
            summary.append(f"{live}")
            summary += lines
            copies.append((new, live))

    hooks_dir = staged / "project" / "hooks"
    if hooks_dir.is_dir():
        for src in sorted(p for p in hooks_dir.rglob("*") if p.is_file()):
            dest = project / ".claude" / "hooks" / src.relative_to(hooks_dir)
            if sha(dest) == sha(src):
                continue
            summary.append(f"{dest}  ({'replaced' if dest.exists() else 'new hook file'})")
            copies.append((src, dest))

    if problems:
        print("Refused:")
        for p in problems:
            print(f"  {p}")
        sys.exit(1)
    if not copies:
        print("No change between the staged files and the live ones.")
        return

    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = root / f"backup-{stamp}"
    q = shlex.quote
    script = ["#!/usr/bin/env bash", "set -euo pipefail", f"cd {q(str(project))}", ""]
    for rel, f in manifest["files"].items():
        script.append(f'[ "$(shasum -a 256 {q(f["live"])} | cut -d" " -f1)" = {q(f["sha256"])} ] '
                      f'|| {{ echo "{f["live"]} changed since staging; ask the agent to restage"; exit 1; }}')
    script.append(f"mkdir -p {q(str(backup))}")
    undo = []
    for src, dest in copies:
        bak = backup / dest.relative_to("/")
        script.append(f"mkdir -p {q(str(bak.parent))}")
        if dest.exists():
            script.append(f"cp -p {q(str(dest))} {q(str(bak))}")
            undo.append(f"cp -p {q(str(bak))} {q(str(dest))}")
        else:
            undo.append(f"rm {q(str(dest))}")
        script.append(f"mkdir -p {q(str(dest.parent))}")
        script.append(f"cp {q(str(src))} {q(str(dest))}")
        if dest.suffix in (".py", ".sh"):
            script.append(f"chmod +x {q(str(dest))}")
    for g in GENERATORS:
        if (project / g).exists():
            script.append(f"python3 {q(g)}")
            undo.append(f"python3 {q(g)}")
    for path, command in SETTINGS_CHECKS:
        if (project / path).exists():
            script.append(command)
    (backup.parent / f"undo-{stamp}.sh").write_text("#!/usr/bin/env bash\nset -euo pipefail\n" + "\n".join(undo) + "\n")
    script.append(f'echo "Applied. Restart Claude (and OpenCode). Undo: bash {backup.parent / f"undo-{stamp}.sh"}"')
    apply = root / "apply.sh"
    apply.write_text("\n".join(script) + "\n")
    apply.chmod(0o755)

    print("Changes:")
    print("\n".join(summary))
    print(f"\nRun:\n  bash {apply}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("stage", "build"):
        p = sub.add_parser(name)
        p.add_argument("--project", default=".")
        p.add_argument("--staging", help="staging folder (default <project>/tmp/skills/tune-permissions)")
        if name == "stage":
            p.add_argument("--user", action="store_true", help="also stage ~/.claude/settings.json")
            p.add_argument("--force", action="store_true", help="discard an earlier staging")
    args = ap.parse_args()
    {"stage": cmd_stage, "build": cmd_build}[args.cmd](args)


if __name__ == "__main__":
    main()

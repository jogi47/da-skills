#!/usr/bin/env python3
"""Report on a project's tmp/ folder against the tidy-tmp layout, and apply the saved plan.

Usage (from the project root, outside the sandbox: it calls git and gh):
  python3 tmp_report.py            # print the report and save tmp/run/tidy-tmp-plan.json
  python3 tmp_report.py --apply    # act on the saved plan (REMOVE and MOVE rows only)
  python3 tmp_report.py --apply --project erik   # finished topics through agent-test worktree finish
                                                 # (found by itself when agent-test manages tmp/worktrees)
  python3 tmp_report.py --root path/to/tmp
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

LAYOUT = {"worktrees", "tasks", "skills", "run", "keep"}
DAY = 86400
FRESH = 1 * DAY       # anything newer is KEEP: a session may be using it
LOOSE_AGE = 7 * DAY   # loose entries in tmp/ root older than this are removed, newer ones moved
RUN_AGE = 2 * DAY
TASK_AGE = 7 * DAY
SKILL_AGE = 14 * DAY
PLAN_NAME = "tidy-tmp-plan.json"
FETCHED = set()
# Remote branches that count as "merged" when they contain a worktree's tip (release/* included).
INTEGRATION = {"dev", "develop", "development", "main", "master", "stag", "stage", "staging",
               "production", "sandbox", "release", "jp-dev"}


def sh(args, cwd=None, with_stderr=False):
    """Exit code and stdout. with_stderr adds stderr, for commands whose failure reason is shown; callers
    that parse the output leave it off."""
    try:
        r = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=60)
        out = r.stdout + ("\n" + r.stderr if with_stderr else "")
        return r.returncode, out.strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e) if with_stderr else ""


def agent_test_project(root):
    """The registered agent-test project whose workspace.worktrees is <root>/worktrees, or None. agent-test
    has no read-only command that prints it, so this reads its registry: <home>/projects/<name>.json
    points at the config, and workspace.worktrees is relative to the config file."""
    wt = os.path.realpath(os.path.join(root, "worktrees"))
    home = os.environ.get("AGENT_TEST_HOME") or os.path.expanduser("~/.agent-test")
    projects = os.path.join(home, "projects")
    if not shutil.which("agent-test") or not os.path.isdir(wt) or not os.path.isdir(projects):
        return None
    for entry in sorted(os.listdir(projects)):
        if not entry.endswith(".json"):
            continue
        try:
            config = json.load(open(os.path.join(projects, entry)))["config"]
            worktrees = json.load(open(config))["workspace"]["worktrees"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if os.path.realpath(os.path.join(os.path.dirname(config), worktrees)) == wt:
            return entry.removesuffix(".json")
    return None


def newest_mtime(path):
    """Newest mtime of a file or anything inside a folder (skips node_modules and .git)."""
    try:
        best = os.lstat(path).st_mtime
    except OSError:
        return 0
    if os.path.isdir(path) and not os.path.islink(path):
        for d, dirs, files in os.walk(path):
            dirs[:] = [x for x in dirs if x not in ("node_modules", ".git", "build")]
            for f in files + dirs:
                try:
                    best = max(best, os.lstat(os.path.join(d, f)).st_mtime)
                except OSError:
                    pass
    return best


def size_kb(path):
    code, out = sh(["du", "-sk", path])
    try:
        return int(out.split()[0])
    except (ValueError, IndexError):
        return 0


def human(kb):
    for unit in ("K", "M", "G"):
        if kb < 1024:
            return f"{kb:.0f}{unit}"
        kb /= 1024
    return f"{kb:.1f}T"


def days(age):
    return f"{age / DAY:.1f}d"


def landed_by_patch(path):
    """The integration branch that holds every commit of HEAD as a copy with a new id (a cherry-pick or a
    rebase), or None. `git cherry` marks a commit `-` when an equal change is already upstream."""
    _, refs = sh(["git", "for-each-ref", "--format=%(refname:short)", "refs/remotes/origin"], path)
    for ref in refs.splitlines():
        if ref.removeprefix("origin/").split("/")[0] not in INTEGRATION:
            continue
        code, out = sh(["git", "cherry", ref, "HEAD"], path)
        if code == 0 and out and all(line.startswith("-") for line in out.splitlines()):
            return ref
    return None


def worktree_row(path, now):
    if not os.path.exists(os.path.join(path, ".git")):
        return "REMOVE", "not a git worktree (leftover folder)", {}
    _, branch = sh(["git", "branch", "--show-current"], path)
    _, dirty = sh(["git", "status", "--porcelain"], path)
    _, common = sh(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], path)
    if common not in FETCHED:      # once per repo, so "merged" and "unpushed" use fresh remote refs
        sh(["git", "-C", common, "fetch", "--prune", "--quiet", "origin"])
        FETCHED.add(common)
    _, unpushed = sh(["git", "rev-list", "--count", "HEAD", "--not", "--remotes"], path)
    _, commit_t = sh(["git", "log", "-1", "--format=%ct"], path)
    extra = {"branch": branch, "repo_git_dir": common}
    age = now - max(float(commit_t or 0), os.lstat(path).st_mtime)
    if not branch:
        return "KEEP", "detached HEAD (often a standing worktree a scheduled job reuses)", extra
    pr = "unknown"
    code, out = sh(["gh", "pr", "list", "--head", branch, "--state", "all",
                    "--json", "state,number", "--limit", "10"], path)
    if code == 0 and out:
        states = {p["state"] for p in json.loads(out)}
        pr = next((s for s in ("OPEN", "MERGED", "CLOSED") if s in states), "none")
        nums = ",".join(f"#{p['number']}" for p in json.loads(out))
        extra["prs"] = nums
    if pr in ("unknown", "none"):
        # No GitHub PR (Azure DevOps, or merged without a PR): merged if another remote branch
        # already contains the tip, or holds a copy of each of its commits. A squash merge is
        # not detected; that row stays KEEP.
        _, remotes = sh(["git", "branch", "-r", "--contains", "HEAD"], path)
        into = [r.strip() for r in remotes.splitlines()
                if r.strip().removeprefix("origin/").split("/")[0] in INTEGRATION]
        if into:
            pr, extra["prs"] = "MERGED", "into " + ",".join(into[:3])
        elif (copied := landed_by_patch(path)):
            pr, extra["prs"] = "MERGED", f"copied into {copied}"
    extra["pr"] = pr
    desc = f"branch {branch}, PR {pr.lower()} {extra.get('prs', '')}".strip()
    if dirty:
        return "KEEP", f"{desc}; {len(dirty.splitlines())} uncommitted changes", extra
    if unpushed not in ("", "0"):
        return "KEEP", f"{desc}; {unpushed} commits not on any remote", extra
    if age < FRESH:
        return "KEEP", f"{desc}; changed {days(age)} ago", extra
    if pr in ("MERGED", "CLOSED"):
        return "REMOVE", f"{desc}; clean and pushed", extra
    return "KEEP", f"{desc}; work not merged", extra


def pid_alive(path):
    try:
        pid = int(open(path).read().strip())
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except (OSError, ValueError):
        return False


def build_plan(root):
    now = time.time()
    rows = []

    def add(path, verdict, reason, **extra):
        rows.append({"path": path, "verdict": verdict, "reason": reason, **extra})

    skill_names = set()
    for d in (os.path.expanduser("~/.claude/skills"), os.path.expanduser("~/.agents/skills"),
              os.path.join(os.path.dirname(root), ".claude", "skills")):
        if os.path.isdir(d):
            skill_names.update(os.listdir(d))

    for name in sorted(os.listdir(root)):
        p = os.path.join(root, name)
        if name in LAYOUT:
            continue
        age = now - newest_mtime(p)
        if name == ".DS_Store":
            add(p, "REMOVE", "Finder file")
        elif os.path.isdir(p) and name in skill_names:
            add(p, "MOVE", f"named after the {name} skill",
                dest=os.path.join(root, "skills", name))
        elif age > LOOSE_AGE:
            add(p, "REMOVE", f"loose in tmp/ root, untouched {days(age)}")
        else:
            # Files group by the name before the first dot: 1-7-0-progress.json and
            # 1-7-0-progress.before-x.json both go to tasks/1-7-0-progress/.
            dest = (os.path.join(root, "tasks", name) if os.path.isdir(p)
                    else os.path.join(root, "tasks", re.split(r"\.(?=[A-Za-z])", name)[0] or name, name))
            add(p, "MOVE", f"loose in tmp/ root, changed {days(age)} ago", dest=dest)

    wt = os.path.join(root, "worktrees")
    topics_with_worktree = set()
    if os.path.isdir(wt):
        for topic in sorted(os.listdir(wt)):
            tp = os.path.join(wt, topic)
            if not os.path.isdir(tp):
                add(tp, "REMOVE", "file in worktrees/ (only worktrees belong there)")
                continue
            if os.path.exists(os.path.join(tp, ".git")):   # old style worktrees/<repo>
                v, why, extra = worktree_row(tp, now)
                add(tp, v, why, kind="worktree", **extra)
                topics_with_worktree.add(topic)
                continue
            subs = [s for s in sorted(os.listdir(tp)) if s != ".DS_Store"]
            if not subs:
                age = now - newest_mtime(tp)
                if age < FRESH:
                    add(tp, "KEEP", f"empty topic folder, changed {days(age)} ago")
                else:
                    add(tp, "REMOVE", "empty topic folder", kind="empty-topic")
                continue
            topics_with_worktree.add(topic)
            strays, kept_worktree = [], False
            for s in subs:
                sp = os.path.join(tp, s)
                v, why, extra = worktree_row(sp, now)
                if not extra:            # not a worktree: task files left beside one
                    strays.append(sp)
                    continue
                kept_worktree = kept_worktree or v == "KEEP"
                add(sp, v, why, kind="worktree", **extra)
            for sp in strays:
                if kept_worktree:
                    add(sp, "MOVE", "task file beside a kept worktree",
                        dest=os.path.join(root, "tasks", topic, os.path.basename(sp)))
                else:
                    add(sp, "REMOVE", "not a git worktree (leftover beside finished work)")

    tasks = os.path.join(root, "tasks")
    if os.path.isdir(tasks):
        for topic in sorted(os.listdir(tasks)):
            p = os.path.join(tasks, topic)
            age = now - newest_mtime(p)
            if topic in topics_with_worktree:
                add(p, "KEEP", "its worktree still exists")
            elif age > TASK_AGE:
                add(p, "REMOVE", f"no worktree, untouched {days(age)}")
            else:
                add(p, "KEEP", f"changed {days(age)} ago")

    skills = os.path.join(root, "skills")
    if os.path.isdir(skills):
        for skill in sorted(os.listdir(skills)):
            sp = os.path.join(skills, skill)
            if not os.path.isdir(sp):
                continue
            for entry in sorted(os.listdir(sp)):
                p = os.path.join(sp, entry)
                age = now - newest_mtime(p)
                if age > SKILL_AGE:
                    add(p, "REMOVE", f"skill file untouched {days(age)} (check the skill's own rules)")

    run = os.path.join(root, "run")
    if os.path.isdir(run):
        for name in sorted(os.listdir(run)):
            p = os.path.join(run, name)
            if name == PLAN_NAME:
                continue
            if name.endswith(".pid"):
                if not pid_alive(p):
                    add(p, "REMOVE", "process is gone")
            elif now - newest_mtime(p) > RUN_AGE:
                add(p, "REMOVE", "old run file")

    for r in rows:
        r["size_kb"] = size_kb(r["path"])
    return rows


def print_plan(rows, root):
    order = {"REMOVE": 0, "MOVE": 1, "KEEP": 2}
    rows = sorted(rows, key=lambda r: (order[r["verdict"]], r["path"]))
    for r in rows:
        rel = os.path.relpath(r["path"], os.path.dirname(root))
        dest = f" -> {os.path.relpath(r['dest'], os.path.dirname(root))}" if r.get("dest") else ""
        print(f"{r['verdict']:<7} {human(r['size_kb']):>6}  {rel}{dest}  ({r['reason']})")
    freed = sum(r["size_kb"] for r in rows if r["verdict"] == "REMOVE")
    counts = {v: sum(1 for r in rows if r["verdict"] == v) for v in order}
    print(f"\n{counts['REMOVE']} to remove ({human(freed)}), {counts['MOVE']} to move, "
          f"{counts['KEEP']} to keep.")


def finishable_topics(rows, root):
    """Topics under worktrees/ whose every worktree row is REMOVE, so `agent-test worktree finish` may
    take the whole topic down."""
    wt = os.path.join(root, "worktrees")
    verdicts = {}
    for r in rows:
        if r.get("kind") != "worktree":
            continue
        topic_dir = os.path.dirname(r["path"])
        if os.path.dirname(topic_dir) == wt:
            verdicts.setdefault(os.path.basename(topic_dir), set()).add(r["verdict"])
    return {topic for topic, seen in verdicts.items() if seen == {"REMOVE"}}


def is_empty_dir(path):
    return os.path.isdir(path) and not [x for x in os.listdir(path) if x != ".DS_Store"]


def delete(path):
    """Delete a file or folder; returns the error text, or None on success."""
    try:
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path)
        else:
            os.unlink(path)
    except OSError as e:
        return str(e)
    return None


def apply(root, project=None):
    plan_path = os.path.join(root, "run", PLAN_NAME)
    rows = json.load(open(plan_path))
    wt = os.path.join(root, "worktrees")
    if not project and (project := agent_test_project(root)):
        print(f"{wt} belongs to agent-test project {project}: finished topics go through "
              f"agent-test worktree finish --project {project}")
    repos = set()
    finish = finishable_topics(rows, root) if project else set()
    # Leftovers go first: `agent-test worktree finish` refuses a topic folder holding anything else.
    rows = sorted(rows, key=lambda r: r.get("kind") == "worktree")
    finished, failed = set(), []
    emptied = set()   # topic folders this run removed something from; deleted below if nothing is left

    def fail(what, why):
        failed.append(what)
        print(f"FAILED {what}: {why}")

    def delete_reported(path, label="deleted "):
        err = delete(path)
        if err is None:
            print(label + path)
        else:
            fail("delete " + path, err)
        return err is None

    for r in rows:
        p = r["path"]
        topic_dir = os.path.dirname(p) if os.path.dirname(os.path.dirname(p)) == wt else None
        if r["verdict"] == "REMOVE":
            if r.get("kind") == "worktree":
                topic = os.path.basename(os.path.dirname(p))
                if topic in finish:
                    if topic not in finished:
                        finished.add(topic)
                        code, out = sh(["agent-test", "worktree", "finish", topic, "--project", project],
                                       with_stderr=True)
                        if code == 0:
                            print("finished topic " + topic)
                        else:
                            fail("agent-test worktree finish " + topic, out[-400:] or f"exit {code}")
                    continue
                code, out = sh(["git", "-C", r["repo_git_dir"], "worktree", "remove", p], with_stderr=True)
                repos.add(r["repo_git_dir"])
                if code == 0:
                    print("removed worktree " + p)
                    emptied.add(topic_dir)
                else:
                    fail("worktree remove " + p, out[-400:] or f"exit {code}")
            elif r.get("kind") == "empty-topic":
                if is_empty_dir(p):
                    delete_reported(p, "deleted empty ")
                elif os.path.lexists(p):
                    print(f"skipped {p}: no longer empty")
            elif os.path.lexists(p):
                if delete_reported(p):
                    emptied.add(topic_dir)
        elif r["verdict"] == "MOVE":
            try:
                os.makedirs(os.path.dirname(r["dest"]), exist_ok=True)
                shutil.move(p, r["dest"])
                print(f"moved {p} -> {r['dest']}")
                emptied.add(topic_dir)
            except (OSError, shutil.Error) as e:
                fail(f"move {p}", e)
    for repo in repos:
        sh(["git", "-C", repo, "worktree", "prune"])
    for tp in sorted(t for t in emptied if t and is_empty_dir(t)):
        delete_reported(tp, "deleted empty ")
    if failed:
        print(f"\n{len(failed)} failed; plan kept at {plan_path}")
        sys.exit(1)
    os.unlink(plan_path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="tmp")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--project", help="agent-test project: finished topics go through agent-test worktree finish "
                                      "(default: the project whose workspace is <root>/worktrees, if any)")
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    if not os.path.isdir(root):
        sys.exit(f"no tmp folder at {root}")
    if a.apply:
        apply(root, a.project)
        return
    rows = build_plan(root)
    os.makedirs(os.path.join(root, "run"), exist_ok=True)
    with open(os.path.join(root, "run", PLAN_NAME), "w") as f:
        json.dump(rows, f, indent=1)
    print_plan(rows, root)


if __name__ == "__main__":
    main()

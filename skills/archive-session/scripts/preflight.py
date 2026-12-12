#!/usr/bin/env python3
"""Pre-archive check for a Claude desktop app session and every session it started. Read-only.

Finds the family (the named session plus its children, their children and so on; never its parent,
its siblings or sessions the user moved to top level), reads each session's app record and
transcript, and checks the git state of every repo and worktree the family wrote to. Prints a report
with three kinds of rows:

    BLOCK   something is unfinished and archiving now would lose or hide it
    CHECK   something the agent must look at before deciding (a PR, a background job, a last reply)
    CLEAN   a worktree this family created that can be removed safely

Usage:
    preflight.py                      # this session, from the environment
    preflight.py --session local_...  # another session (a local_ id or a transcript uuid)
    preflight.py --json               # the same data as JSON

Standard library only. It runs git and lsof read-only and changes nothing.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

HOME = os.path.expanduser("~")
PROJECTS = os.path.join(HOME, ".claude", "projects")
APP_SESSIONS = os.path.join(HOME, "Library", "Application Support", "Claude", "claude-code-sessions")

NOISE = re.compile(
    r"^(<(command-|local-command|system-reminder|task-|ide_|agent-|side-sessions|ci-monitor)|\[Image|"
    r"Request interrupted|This session is being continued|Another Claude session|Update on pull request|"
    r"\[Cross-session idle notice\]|Your response above was cut off|\[Subagent hand-back\]|Caveat: The messages below)"
)
WORKTREE_ADD = re.compile(r"git\s+(?:-C\s+(\S+)\s+)?worktree\s+add\s+([^;&|\n]+)")
BACKGROUND_HINT = re.compile(r"\b(agent-test\s+(start|up|session)|iwx\s+(up|world)|npm\s+run\s+dev|dotnet\s+run|flutter\s+run|docker\s+compose\s+up)\b")
# A project world outlives the shell that started it: its containers and database stay up until its own
# `world down`, a prune, or the workspace's land or finish command takes it down.
WORLD_UP = re.compile(r"\b(?:pnpm\s+(?:--dir\s+\S+\s+)?ex|cmx|iwx)\s+world\s+up\b[^\n;&|]*")
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
# Tools with their own cleanup. Their ids and agent names are collected so the agent can ask each
# tool what is still held, instead of removing anything by hand.
AGENT_TEST_CMD = re.compile(r"\bagent-test\s+(start|stop|status|owned)\b")
AGENT_TEST_AGENT = re.compile(r"\bagent-test\b[^\n|;&]*?--agent[ =]([\w.-]+)")
AGENT_TEST_ENV = re.compile(r"\benv-[0-9a-z]{6,}\b")
AGENT_DEV_CMD = re.compile(r"\bagent-dev\s+(run|task\s+add|task\s+start|resume)\b")
AGENT_DEV_RUN = re.compile(r"\bdev-[0-9a-f]{8}\b")


def clip(s, n):
    s = " ".join((s or "").split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def iso(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%d %H:%M") if ms else ""


def run(args, cwd=None):
    try:
        p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=30)
        return p.returncode, p.stdout.rstrip()  # keep leading spaces: porcelain status needs them
    except Exception as e:  # noqa: BLE001
        return 1, str(e)


# ---------------------------------------------------------------- session records

def load_app_sessions():
    meta = {}
    for f in glob.glob(os.path.join(APP_SESSIONS, "*", "*", "local_*.json")):
        try:
            d = json.load(open(f))
        except Exception:  # noqa: BLE001
            continue
        sid = d.get("sessionId")
        if sid and (sid not in meta or d.get("lastActivityAt", 0) > meta[sid].get("lastActivityAt", 0)):
            meta[sid] = d
    return meta


def cli_ids(m):
    ids = [m.get("cliSessionId")] + list(m.get("priorCliSessionIds") or []) + [m.get("lastAssistantCliSessionId")]
    out = []
    for i in ids:
        if i and i not in out:
            out.append(i)
    return out


def parent_of(m):
    sf = m.get("spawnedFrom") or {}
    return sf.get("sessionId") or m.get("forkedFromSessionId")


def resolve(meta, given):
    if given in meta:
        return given
    for sid, m in meta.items():
        if given in cli_ids(m):
            return sid
    return None


def family(meta, root):
    """The root and everything started under it. Sessions moved to top level are listed apart."""
    kids = {}
    for sid, m in meta.items():
        p = parent_of(m)
        if p:
            kids.setdefault(p, []).append(sid)
    members, detached, stack = [], [], [(root, 0)]
    while stack:
        sid, depth = stack.pop()
        if any(x["id"] == sid for x in members):
            continue
        members.append({"id": sid, "depth": depth})
        for k in sorted(kids.get(sid, []), key=lambda k: meta[k].get("createdAt", 0)):
            if meta[k].get("lineageDetached"):
                detached.append(k)
            else:
                stack.append((k, depth + 1))
    return members, detached


# ---------------------------------------------------------------- transcripts

def read_lines(path):
    try:
        with open(path, errors="replace") as fh:
            for line in fh:
                try:
                    yield json.loads(line)
                except Exception:  # noqa: BLE001
                    continue
    except OSError:
        return


def content(d):
    c = (d.get("message") or {}).get("content")
    if isinstance(c, str):
        return [{"type": "text", "text": c}]
    return c if isinstance(c, list) else []


def user_text(d):
    if d.get("type") != "user" or d.get("isMeta"):
        return ""
    t = "\n".join(c.get("text", "") for c in content(d) if c.get("type") == "text").strip()
    return "" if not t or NOISE.search(t) else t


def apply_plan(state, inp):
    if inp.get("items"):
        return [{"content": i.get("content", ""), "status": i.get("status", "pending")} for i in inp["items"]]
    if inp.get("advance"):
        cur = next((i for i, x in enumerate(state) if x["status"] == "in_progress"), None)
        if cur is not None:
            state[cur]["status"] = "completed"
        nxt = next((i for i, x in enumerate(state) if x["status"] == "pending"), None)
        if nxt is not None:
            state[nxt]["status"] = "in_progress"
    for n in inp.get("done") or []:
        if 0 < n <= len(state):
            state[n - 1]["status"] = "completed"
    s = inp.get("start")
    if isinstance(s, int) and 0 < s <= len(state):
        state[s - 1]["status"] = "in_progress"
    return state


ASSIGN = re.compile(r"(?:^|[\s;&(])([A-Za-z_][A-Za-z0-9_]*)=(\"[^\"]*\"|'[^']*'|[^\s;&|)]+)")


def expand(cmd):
    """Resolve plain NAME=value assignments, $HOME and ~ in a command, so paths kept in variables count."""
    env = {"HOME": HOME}
    for name, val in ASSIGN.findall(cmd):
        env[name] = os.path.expanduser(val.strip("\"'"))
    for name in sorted(env, key=len, reverse=True):
        cmd = cmd.replace("${" + name + "}", env[name]).replace("$" + name, env[name])
    return re.sub(r"(^|\s)~/", lambda mm: mm.group(1) + HOME + "/", cmd)


def scan_transcript(m):
    """Read the session's own lines only: a fork or side chat repeats its parent's history first."""
    born = datetime.fromtimestamp((m.get("createdAt") or 0) / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    ev = {"last_user": None, "last_user_text": "", "last_said": "", "wrap": None, "plan": [], "plan_at": None,
          "open_questions": [], "worktrees_added": [], "edited": set(), "plan_left_at_wrap": [], "background": [], "proposals": [],
          "worlds": [], "scheduled": [], "agent_test_agents": set(), "agent_test_envs": set(), "agent_dev_runs": set()}
    pending_q = {}
    tool_names = {}
    files = []
    for cid in cli_ids(m):
        files += sorted(glob.glob(os.path.join(PROJECTS, "*", cid + ".jsonl")))
    for path in files:
        for d in read_lines(path):
            ts = d.get("timestamp") or ""
            if ts and ts < born:
                continue
            if d.get("type") == "user":
                t = user_text(d)
                if t:
                    ev["last_user"], ev["last_user_text"] = ts, clip(t, 300)
                for c in content(d):
                    if c.get("type") != "tool_result":
                        continue
                    pending_q.pop(c.get("tool_use_id"), None)
                    kind = tool_names.get(c.get("tool_use_id"))
                    if kind:
                        body = c.get("content")
                        text = body if isinstance(body, str) else "\n".join(
                            b.get("text", "") for b in body or [] if isinstance(b, dict))
                        if kind == "agent-test":
                            ev["agent_test_envs"] |= set(AGENT_TEST_ENV.findall(text))
                        else:
                            ev["agent_dev_runs"] |= set(AGENT_DEV_RUN.findall(text))
                continue
            if d.get("type") != "assistant":
                continue
            for c in content(d):
                if c.get("type") == "text" and c.get("text", "").strip():
                    ev["last_said"] = clip(c["text"], 600)
                if c.get("type") != "tool_use":
                    continue
                name, inp = c.get("name", ""), c.get("input") or {}
                if name in EDIT_TOOLS and inp.get("file_path"):
                    ev["edited"].add(os.path.realpath(inp["file_path"]))
                elif name == "Bash":
                    cmd = inp.get("command", "")
                    for mm in WORKTREE_ADD.finditer(expand(cmd)):
                        ev["worktrees_added"].append({"repo": mm.group(1), "args": clip(mm.group(2), 300)})
                    bare = re.sub(r"'[^']*'|\"[^\"]*\"", "", cmd)
                    if inp.get("run_in_background") or BACKGROUND_HINT.search(bare):
                        ev["background"].append(clip(cmd, 160))
                    ev["worlds"] += [clip(w.group(0), 160) for w in WORLD_UP.finditer(bare)]
                    if AGENT_TEST_CMD.search(cmd):
                        tool_names[c.get("id")] = "agent-test"
                        ev["agent_test_agents"] |= set(AGENT_TEST_AGENT.findall(cmd))
                        ev["agent_test_envs"] |= set(AGENT_TEST_ENV.findall(cmd))
                    if AGENT_DEV_CMD.search(cmd):
                        tool_names[c.get("id")] = "agent-dev"
                        ev["agent_dev_runs"] |= set(AGENT_DEV_RUN.findall(cmd))
                elif name == "EnterWorktree":
                    ev["worktrees_added"].append({"repo": None, "args": "EnterWorktree " + json.dumps(inp)})
                elif name.endswith("preview_start") or name in ("Monitor",):
                    ev["background"].append(f"{name.split('__')[-1]} {clip(json.dumps(inp), 120)}")
                elif name in ("CronCreate", "ScheduleWakeup") or name.endswith("create_scheduled_task"):
                    ev["scheduled"].append(f"{name.split('__')[-1]} {clip(json.dumps(inp), 160)}")
                elif name.endswith("__update_plan"):
                    ev["plan"] = apply_plan(ev["plan"], inp)
                    ev["plan_at"] = ts
                elif name.endswith("__wrap_up"):
                    ev["wrap"] = {"at": ts, "ask": inp.get("ask"), "recap": clip(inp.get("recap", ""), 300)}
                    ev["plan_left_at_wrap"] = [i["content"] for i in ev["plan"] if i["status"] != "completed"]
                elif name == "AskUserQuestion":
                    qs = [q.get("question", "") for q in inp.get("questions") or []]
                    pending_q[c.get("id")] = {"at": ts, "questions": qs}
                elif name.endswith("__start_session") and inp.get("initiation") == "own_initiative":
                    ev["proposals"].append({"at": ts, "title": inp.get("title")})
    ev["open_questions"] = list(pending_q.values())
    ev["background"] = list(dict.fromkeys(ev["background"]))
    ev["worlds"] = list(dict.fromkeys(ev["worlds"]))
    ev["scheduled"] = list(dict.fromkeys(ev["scheduled"]))
    return ev


# ---------------------------------------------------------------- git

def git_root(path):
    if not path or not os.path.isdir(path):
        return None
    rc, out = run(["git", "-C", path, "rev-parse", "--show-toplevel"])
    return os.path.realpath(out) if rc == 0 and out else None


def repo_state(root):
    st = {"root": root, "exists": os.path.isdir(root)}
    if not st["exists"]:
        return st
    _, st["branch"] = run(["git", "-C", root, "branch", "--show-current"])
    _, out = run(["git", "-C", root, "status", "--porcelain=v1", "--untracked-files=all"])
    st["dirty"] = [line[3:] for line in out.splitlines() if line.strip()]
    _, common = run(["git", "-C", root, "rev-parse", "--path-format=absolute", "--git-common-dir"])
    st["main_repo"] = os.path.dirname(common) if common.endswith("/.git") else common
    st["is_linked_worktree"] = os.path.realpath(st["main_repo"]) != os.path.realpath(root)
    return st


def unpushed(repo, branch, since=None):
    """Commits on the branch that no remote branch holds; with since, only those committed after it."""
    rc, _ = run(["git", "-C", repo, "rev-parse", "--verify", "--quiet", "refs/heads/" + branch])
    if rc != 0:
        return None
    args = ["git", "-C", repo, "rev-list", "--count"]
    if since:
        args.append(f"--since={since}")
    _, out = run(args + ["refs/heads/" + branch, "--not", "--remotes"])
    try:
        return int(out)
    except ValueError:
        return None


def process_cwds():
    rc, out = run(["lsof", "-a", "-d", "cwd", "-Fpcn"])
    procs, cur = [], {}
    for line in out.splitlines():
        if line.startswith("p"):
            cur = {"pid": line[1:]}
        elif line.startswith("c"):
            cur["cmd"] = line[1:]
        elif line.startswith("n"):
            cur["cwd"] = os.path.realpath(line[1:])
            procs.append(dict(cur))
    return procs


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--session", default=os.environ.get("CLAUDE_CODE_HOST_SESSION_ID") or os.environ.get("CLAUDE_CODE_SESSION_ID"))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    meta = load_app_sessions()
    if not meta:
        sys.exit("No Claude desktop app session records found; this skill needs the desktop app.")
    root = resolve(meta, a.session or "")
    if not root:
        sys.exit(f"Session {a.session!r} not found in the desktop app records.")

    members, detached = family(meta, root)
    member_ids = {x["id"] for x in members}
    report = {"root": root, "sessions": [], "repos": [], "block": [], "check": [], "clean": [], "detached": []}

    for sid in detached:
        report["detached"].append({"id": sid, "title": meta[sid].get("title")})

    edited, repos, worktree_paths = set(), {}, {}
    for x in members:
        m = meta[x["id"]]
        ev = scan_transcript(m)
        edited |= ev["edited"]
        s = {"id": x["id"], "depth": x["depth"], "title": m.get("title"), "archived": bool(m.get("isArchived")),
             "cwd": m.get("cwd"), "worktree": m.get("worktreePath"), "branch": m.get("branch"),
             "last_activity": iso(m.get("lastActivityAt")), "prs": [p.get("url") for p in m.get("prs") or []],
             "last_user": ev["last_user_text"], "last_said": ev["last_said"], "wrap": ev["wrap"],
             "worktrees_added": ev["worktrees_added"], "background": ev["background"],
             "scheduled": ev["scheduled"], "proposals": ev["proposals"]}
        report["sessions"].append(s)
        label = f"{s['title']} ({x['id']})"
        if s["archived"]:
            continue

        wrap = ev["wrap"]
        if wrap and wrap.get("ask") and (not ev["last_user"] or ev["last_user"] < wrap["at"]):
            report["block"].append(f"{label}: question left unanswered: {wrap['ask']}")
        if ev["plan"] and (not wrap or (ev["plan_at"] or "") > wrap["at"]):
            left = [i["content"] for i in ev["plan"] if i["status"] != "completed"]
            if left:
                report["block"].append(f"{label}: task list steps not finished: " + "; ".join(left))
        if wrap and ev["plan_left_at_wrap"] and (ev["plan_at"] or "") <= wrap["at"]:
            report["check"].append(f"{label}: last wrap-up closed the task list with steps not marked done: "
                                   + "; ".join(ev["plan_left_at_wrap"]))
        for q in ev["open_questions"]:
            report["block"].append(f"{label}: question never answered: " + " / ".join(q["questions"]))
        for p in s["prs"]:
            report["check"].append(f"{label}: PR {p}: confirm it is merged, closed or meant to stay open")
        if ev["background"]:
            shown = ev["background"][-6:]
            more = len(ev["background"]) - len(shown)
            report["check"].append(f"{label}: started servers or background jobs ({len(ev['background'])}"
                                   + (f", last {len(shown)} shown" if more else "") + "), confirm none still runs: "
                                   + " | ".join(shown))
        if ev["worlds"]:
            report["check"].append(f"{label}: project worlds started ({len(ev['worlds'])}): run the tool's `world list` in the "
                                   "checkout or worktree that started each, and take down any still up with its `world down`: "
                                   + " | ".join(ev["worlds"][-6:]))
        for sc in ev["scheduled"]:
            if sc.startswith("ScheduleWakeup") and '"stop": true' not in sc:
                report["check"].append(
                    f"{label}: wake-up scheduled; if it has not fired yet, archive_session refuses with "
                    f"'live work' and it cannot be cancelled outside /loop, so the user archives from the "
                    f"sidebar or waits: {sc}")
            else:
                report["check"].append(f"{label}: scheduled something, confirm it should outlive the session: {sc}")
        for pr in ev["proposals"]:
            report["check"].append(f"{label}: proposed a follow-up card '{pr['title']}': started, dismissed or still wanted?")
        for name in sorted(ev["agent_test_agents"]):
            report["check"].append(f"{label}: agent-test sessions started as agent '{name}': run `agent-test owned --agent {name}` and follow its `next` per session")
        if ev["agent_test_envs"] and not ev["agent_test_agents"]:
            report["check"].append(f"{label}: agent-test sessions named: {', '.join(sorted(ev['agent_test_envs']))}: check each with `agent-test status --env <id>`")
        for rid in sorted(ev["agent_dev_runs"]):
            report["check"].append(f"{label}: agent-dev run {rid}: check with `agent-dev status --run {rid}`; never stop or gc a run without the user's word")
        report["check"].append(f"{label}: last thing said: {s['last_said'] or '(nothing)'}")

        for f in ev["edited"]:
            g = git_root(os.path.dirname(f))
            if g:
                repos.setdefault(g, set())
        for entry in m.get("writtenBranches") or []:
            r, _, br = entry.partition("\x00")
            g = git_root(r) or r
            repos.setdefault(g, set()).add(br)
        for p in (m.get("worktreePath"), m.get("cwd")):
            g = git_root(p)
            if g:
                repos.setdefault(g, set())
                if p == m.get("worktreePath"):
                    worktree_paths[g] = {"by": x["id"], "how": "app worktree (goes with archive)"}
        for w in ev["worktrees_added"]:
            for tok in w["args"].split():
                if tok.startswith("/") or tok.startswith("tmp/"):
                    path = tok if tok.startswith("/") else os.path.join(m.get("cwd") or "", tok)
                    g = git_root(path)
                    if g:
                        repos.setdefault(g, set())
                        worktree_paths.setdefault(g, {"by": x["id"], "how": "git worktree add"})
                    break

    others_live = {}
    for sid, m in meta.items():
        if sid in member_ids or m.get("isArchived"):
            continue
        for p in (m.get("worktreePath"), m.get("cwd")):
            if p:
                others_live.setdefault(os.path.realpath(p), []).append(f"{m.get('title')} ({sid})")
    procs = process_cwds()
    started = min(meta[x["id"]].get("createdAt") or 0 for x in members)
    since = datetime.fromtimestamp(started / 1000, timezone.utc).isoformat() if started else None

    for g in sorted(repos):
        st = repo_state(g)
        if not st["exists"]:
            continue
        st["branches"] = sorted(b for b in repos[g] if b)
        mine_dirty = [f for f in st["dirty"] if os.path.realpath(os.path.join(g, f)) in edited]
        other_dirty = [f for f in st["dirty"] if f not in mine_dirty]
        if mine_dirty:
            report["block"].append(f"{g}: uncommitted changes to files this family edited: " + ", ".join(mine_dirty[:15]))
        if other_dirty:
            report["check"].append(f"{g}: {len(other_dirty)} other uncommitted paths (maybe another session's): " + ", ".join(other_dirty[:8]))
        for br in sorted(set(st["branches"]) | ({st["branch"]} if st.get("branch") else set())):
            total = unpushed(g, br)
            if not total:
                continue
            recent = unpushed(g, br, since) or 0
            if recent:
                report["block"].append(f"{g}: branch {br} has {recent} commit(s) made since this family started that are on no remote")
            if total > recent:
                report["check"].append(f"{g}: branch {br} has {total - recent} older commit(s) on no remote (from before this family started)")
        wt = worktree_paths.get(g)
        if wt and st["is_linked_worktree"]:
            users = [o for p, o in others_live.items() if p == g or p.startswith(g + "/")]
            running = [f"{p['cmd']} (pid {p['pid']})" for p in procs if p["cwd"] == g or p["cwd"].startswith(g + "/")]
            n = unpushed(g, st["branch"]) if st.get("branch") else None
            reasons = []
            if st["dirty"]:
                reasons.append("uncommitted changes")
            if n:
                reasons.append(f"{n} unpushed commit(s)")
            if users:
                reasons.append("also used by " + "; ".join(users))
            if running:
                reasons.append("processes running in it: " + ", ".join(running[:5]))
            if not st.get("branch"):
                reasons.append("detached HEAD")
            entry = f"{g} (branch {st.get('branch') or '-'}, {wt['how']}, made by {wt['by']}, repo {st['main_repo']})"
            if reasons:
                report["check"].append(f"worktree kept: {entry}: " + "; ".join(reasons))
            else:
                report["clean"].append(entry)
        report["repos"].append(st)

    if a.json:
        print(json.dumps(report, indent=2, default=list))
        return

    print(f"Family of {root}:")
    for s in report["sessions"]:
        flag = " [archived]" if s["archived"] else ""
        print(f"  {'  ' * s['depth']}- {s['title']} ({s['id']}){flag}, last active {s['last_activity']}")
    for d in report["detached"]:
        print(f"  moved to top level by the user, left alone: {d['title']} ({d['id']})")
    for key, head in (("block", "BLOCK"), ("check", "CHECK"), ("clean", "CLEAN")):
        print(f"\n{head} ({len(report[key])})")
        for line in report[key]:
            print(f"  - {line}")


if __name__ == "__main__":
    main()

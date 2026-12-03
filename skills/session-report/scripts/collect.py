#!/usr/bin/env python3
"""Collect the evidence for a session report from past Claude Code history. Read-only.

Finds the session chain (hand-offs walked up to their first session, then every child, hand-off
and fork under it), reads each session's transcripts and its sub-agent transcripts, and writes:

    <out>/evidence.json   sessions, prompts, recaps, edits, commits, links, screenshots
    <out>/digest.md       the same as a readable timeline, for the agent writing the report
    <out>/shots/          every screenshot, copied once (named by content hash)

Screenshots come from tool results (browser, simulator, Read of an image), images the user pasted,
and image files named by absolute path in tool calls or results. Each is copied into shots/, so the
report keeps working after transcripts, scratch folders or test sessions are gone.

Usage:
    collect.py                       # this session (from the environment)
    collect.py --session local_...   # a desktop-app session id, or a transcript uuid
    collect.py --out <dir>           # default: <workspace>/tmp/keep/session-report/<id8>-<slug>/
    collect.py --no-chain            # only the named session and its sub-agents

Standard library only. Nothing here starts, stops or changes anything outside <out>.
"""
import argparse
import base64
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone

HOME = os.path.expanduser("~")
PROJECTS = os.path.join(HOME, ".claude", "projects")
APP_SESSIONS = os.path.join(HOME, "Library", "Application Support", "Claude", "claude-code-sessions")

NOISE = [
    re.compile(p)
    for p in (
        r"^<(command-|local-command|system-reminder|task-|ide_|agent-|side-sessions|ci-monitor)",
        r"^\[Image",
        r"Request interrupted",
        r"^This session is being continued",
        r"^Another Claude session",
        r"^Update on pull request",
        r"^\[Cross-session idle notice\]",
        r"^Your response above was cut off",
        r"^\[Subagent hand-back\]",
        r"^Caveat: The messages below",
    )
]
HANDOFF_PROMPT = re.compile(r"continuing work handed off|handed off from session|Handoff\b", re.I)
IMAGE_PATH = re.compile(r"(/[^\s\"'`<>()\[\]]+\.(?:png|jpe?g|webp|gif))\b", re.I)
IMAGE_SOURCE = re.compile(r"\[Image: source: ([^\]\n]+)")
COMMIT_LINE = re.compile(r"^\[([^\]\s]+)(?: \([^)]*\))? ([0-9a-f]{7,40})\] (.+)$", re.M)
URL = re.compile(r"https://(?:dev\.azure\.com/[^\s\"'<>)]+/pullrequest/\d+|github\.com/[^\s\"'<>)]+/pull/\d+|claude\.ai/(?:code/)?artifact/[\w-]+)")
INTERESTING_BASH = re.compile(r"\b(git (commit|push|merge|rebase|cherry-pick|worktree add|switch -c|checkout -b)|gh pr|az repos pr|agent-test|iwx |flutter build|dotnet ef)")
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}


def clip(s, n):
    s = (s or "").strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def iso(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat() if ms else None


# ---------------------------------------------------------------- session index and chain

def load_app_sessions():
    meta = {}
    for f in glob.glob(os.path.join(APP_SESSIONS, "*", "*", "local_*.json")):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        sid = d.get("sessionId")
        if sid and (sid not in meta or d.get("lastActivityAt", 0) > meta[sid].get("lastActivityAt", 0)):
            meta[sid] = d
    return meta


def cli_ids(m):
    ids = [m.get("cliSessionId")] + list(m.get("priorCliSessionIds") or [])
    ids.append(m.get("lastAssistantCliSessionId"))
    ids += list((m.get("transcriptModelStates") or {}).keys())
    for e in m.get("rewindEdges") or []:
        ids += [e.get("parent"), e.get("child")]
    out = []
    for i in ids:
        if i and i not in out:
            out.append(i)
    return out


def parent_of(m):
    sf = m.get("spawnedFrom") or {}
    return sf.get("sessionId") or m.get("forkedFromSessionId")


def first_prompt(m):
    for cid in cli_ids(m)[:1]:
        for f in transcript_files(cid):
            for d in read_lines(f):
                t = user_text(d)
                if t:
                    return t
    return ""


def edge_kind(m):
    """How this session relates to its parent: handoff, fork or child."""
    sf = m.get("spawnedFrom") or {}
    if sf.get("userFork") or sf.get("btw"):
        return "fork"
    if m.get("lineageDetached"):
        return "handoff"
    if m.get("forkedFromSessionId") and not sf:
        return "handoff"
    if HANDOFF_PROMPT.search(first_prompt(m)[:400]):
        return "handoff"
    return "child"


def resolve(meta, given):
    if given in meta:
        return given
    for sid, m in meta.items():
        if given in cli_ids(m):
            return sid
    return None


def build_chain(meta, start, follow):
    """Walk up through hand-offs and forks, then down through every edge."""
    root = start
    if follow:
        seen = {root}
        while True:
            m = meta[root]
            p = parent_of(m)
            if not p or p not in meta or p in seen or edge_kind(m) == "child":
                break
            root = p
            seen.add(p)
    children = {}
    for sid, m in meta.items():
        p = parent_of(m)
        if p:
            children.setdefault(p, []).append(sid)
    order, stack = [], [(root, None, 0)]
    while stack:
        sid, kind, depth = stack.pop()
        if any(o["id"] == sid for o in order):
            continue
        order.append({"id": sid, "edge": kind or "root", "depth": depth, "parent": parent_of(meta[sid]) if kind else None})
        if not follow and sid != root:
            continue
        if follow:
            kids = sorted(children.get(sid, []), key=lambda k: meta[k].get("createdAt", 0), reverse=True)
            for k in kids:
                stack.append((k, edge_kind(meta[k]), depth + 1))
    return root, order


# ---------------------------------------------------------------- transcripts

def transcript_files(cid):
    return sorted(glob.glob(os.path.join(PROJECTS, "*", cid + ".jsonl")))


def subagent_files(cid):
    return sorted(glob.glob(os.path.join(PROJECTS, "*", cid, "subagents", "*.jsonl")))


def read_lines(path):
    try:
        with open(path, errors="replace") as fh:
            for line in fh:
                try:
                    yield json.loads(line)
                except Exception:
                    continue
    except OSError:
        return


def content_list(d):
    m = d.get("message") or {}
    c = m.get("content")
    if isinstance(c, str):
        return [{"type": "text", "text": c}]
    return c if isinstance(c, list) else []


def user_text(d):
    if d.get("type") != "user" or d.get("isMeta"):
        return ""
    parts = [c.get("text", "") for c in content_list(d) if c.get("type") == "text"]
    t = "\n".join(p for p in parts if p).strip()
    if not t or any(rx.search(t) for rx in NOISE):
        return ""
    return t


def tool_summary(name, inp):
    inp = inp or {}
    if name in EDIT_TOOLS:
        return inp.get("file_path") or inp.get("notebook_path") or ""
    if name == "Bash":
        return inp.get("command", "")
    for k in ("url", "action", "file_path", "title", "name", "query"):
        if inp.get(k):
            return f"{k}={inp[k]}"
    return clip(json.dumps(inp)[:200], 200)


class Collector:
    def __init__(self, out):
        self.out = out
        self.shots_dir = os.path.join(out, "shots")
        os.makedirs(self.shots_dir, exist_ok=True)
        self.shots = {}  # id -> record
        self.seen_uuids = set()

    def save_image(self, data, ext, rec):
        h = hashlib.sha1(data).hexdigest()[:12]
        ext = {"jpeg": "jpg"}.get(ext.lower().lstrip("."), ext.lower().lstrip("."))
        name = f"{h}.{ext}"
        path = os.path.join(self.shots_dir, name)
        if not os.path.exists(path):
            with open(path, "wb") as fh:
                fh.write(data)
        if h in self.shots:
            self.shots[h]["seen"] += 1
            return h
        rec.update({"id": h, "file": f"shots/{name}", "seen": 1})
        self.shots[h] = rec
        return h

    def image_from_block(self, block, rec):
        src = block.get("source") or {}
        if src.get("type") == "base64" and src.get("data"):
            try:
                data = base64.b64decode(src["data"])
            except Exception:
                return None
            ext = (src.get("media_type") or "image/png").split("/")[-1]
            return self.save_image(data, ext, rec)
        return None

    def image_from_path(self, path, rec):
        if not os.path.isfile(path) or os.path.getsize(path) > 25_000_000:
            return None
        try:
            data = open(path, "rb").read()
        except OSError:
            return None
        rec["original_path"] = path
        return self.save_image(data, os.path.splitext(path)[1], rec)

    def read_transcript(self, path, session_id, agent=None):
        ev = {"prompts": [], "said": [], "edits": {}, "commands": [], "commits": [], "links": set(),
              "recaps": [], "shots": [], "sessions_started": [], "first": None, "last": None}
        pending = {}  # tool_use_id -> (name, summary)
        last_shots = []  # shot ids waiting for the next assistant text as context
        for d in read_lines(path):
            ts = d.get("timestamp")
            if ts:
                ev["first"] = ev["first"] or ts
                ev["last"] = ts
            uid = d.get("uuid")
            dup = uid in self.seen_uuids if uid else False
            if uid:
                self.seen_uuids.add(uid)
            typ = d.get("type")
            if typ == "assistant":
                for c in content_list(d):
                    if c.get("type") == "text" and c.get("text", "").strip():
                        txt = c["text"].strip()
                        if not dup:
                            ev["said"].append({"at": ts, "text": clip(txt, 700)})
                        for sid in last_shots:
                            self.shots[sid].setdefault("said_after", clip(txt, 400))
                        last_shots = []
                    elif c.get("type") == "tool_use":
                        name, inp = c.get("name", ""), c.get("input") or {}
                        summ = tool_summary(name, inp)
                        pending[c.get("id")] = (name, summ, inp)
                        if dup:
                            continue
                        if name in EDIT_TOOLS and summ:
                            ev["edits"][summ] = ev["edits"].get(summ, 0) + 1
                        elif name == "Bash" and INTERESTING_BASH.search(summ):
                            ev["commands"].append({"at": ts, "cmd": clip(summ, 300)})
                        elif name.endswith("__wrap_up"):
                            ev["recaps"].append({"at": ts, "recap": inp.get("recap", ""), "ask": inp.get("ask")})
                        elif name.endswith("__start_session") or name.endswith("__hand_off_to_session"):
                            ev["sessions_started"].append({"at": ts, "title": inp.get("title"), "brief": clip(inp.get("prompt") or inp.get("remaining_plan") or "", 400)})
                        elif name == "Artifact" and inp.get("file_path"):
                            ev["links"].add("artifact source: " + inp["file_path"])
                        for p in IMAGE_PATH.findall(json.dumps(inp)):
                            if name in ("Read",) or "screencap" in summ or "screenshot" in summ.lower():
                                sid = self.image_from_path(p, {"session": session_id, "agent": agent, "at": ts, "via": f"{name} {clip(summ, 160)}", "kind": "file"})
                                if sid:
                                    ev["shots"].append(sid)
                                    last_shots.append(sid)
            elif typ == "user":
                t = user_text(d)
                if t and not dup:
                    ev["prompts"].append({"at": ts, "text": clip(t, 1500)})
                for c in content_list(d):
                    if c.get("type") == "image":
                        sid = self.image_from_block(c, {"session": session_id, "agent": agent, "at": ts, "via": "pasted by the user", "kind": "pasted"})
                        if sid:
                            ev["shots"].append(sid)
                    if c.get("type") != "tool_result":
                        continue
                    name, summ, inp = pending.get(c.get("tool_use_id"), ("", "", {}))
                    body = c.get("content")
                    blocks = body if isinstance(body, list) else [{"type": "text", "text": body or ""}]
                    text = "\n".join(b.get("text", "") for b in blocks if b.get("type") == "text")
                    for u in URL.findall(text):
                        ev["links"].add(u)
                    if name == "Bash" and "git commit" in summ:
                        for br, sha, msg in COMMIT_LINE.findall(text):
                            ev["commits"].append({"at": ts, "branch": br, "sha": sha, "subject": msg})
                    for b in blocks:
                        if b.get("type") != "image":
                            continue
                        rec = {"session": session_id, "agent": agent, "at": ts, "via": f"{name} {clip(summ, 160)}".strip(), "kind": "tool",
                               "context": clip(re.sub(r"\[Image: source: [^\]]+\]", "", text), 300)}
                        m = IMAGE_SOURCE.search(text)
                        sid = None
                        if m and os.path.isfile(m.group(1).strip()):
                            sid = self.image_from_path(m.group(1).strip(), rec)
                        sid = sid or self.image_from_block(b, rec)
                        if sid:
                            ev["shots"].append(sid)
                            last_shots.append(sid)
                    if name == "Bash" and ("screencap" in summ or "screenshot" in summ.lower()):
                        for p in IMAGE_PATH.findall(summ + "\n" + text):
                            sid = self.image_from_path(p, {"session": session_id, "agent": agent, "at": ts, "via": f"Bash {clip(summ, 160)}", "kind": "file"})
                            if sid:
                                ev["shots"].append(sid)
                                last_shots.append(sid)
        ev["links"] = sorted(ev["links"])
        return ev


def merge(a, b):
    for k in ("prompts", "said", "commands", "commits", "recaps", "shots", "sessions_started"):
        a[k] += b[k]
    for p, n in b["edits"].items():
        a["edits"][p] = a["edits"].get(p, 0) + n
    a["links"] = sorted(set(a["links"]) | set(b["links"]))
    a["first"] = min(x for x in (a["first"], b["first"]) if x) if (a["first"] or b["first"]) else None
    a["last"] = max(x for x in (a["last"], b["last"]) if x) if (a["last"] or b["last"]) else None
    return a


def empty():
    return {"prompts": [], "said": [], "edits": {}, "commands": [], "commits": [], "links": [], "recaps": [],
            "shots": [], "sessions_started": [], "first": None, "last": None}


# ---------------------------------------------------------------- output

def slug(s):
    s = re.sub(r"[^a-z0-9]+", "-", (s or "session").lower()).strip("-")
    return s[:40] or "session"


def workspace_root():
    try:
        return subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return os.getcwd()


def default_out(root_id, title):
    base = os.path.join(workspace_root(), "tmp", "keep", "session-report")
    short = root_id.replace("local_", "")[:8]
    existing = sorted(glob.glob(os.path.join(base, short + "-*")))
    return existing[0] if existing else os.path.join(base, f"{short}-{slug(title)}")


def write_digest(out, data):
    L = [f"# Evidence digest: {data['title']}", "", f"Collected {data['collected_at']}. Sessions: {len(data['sessions'])}. Screenshots: {len(data['shots'])}.", ""]
    L.append("## Session chain")
    for s in data["sessions"]:
        L.append(f"{'  ' * s['depth']}- [{s['edge']}] {s['title']} ({s['id']}) {s['first'] or ''} → {s['last'] or ''}")
    for s in data["sessions"]:
        L += ["", f"## {s['title']} ({s['id']}, {s['edge']})", ""]
        meta = s.get("app", {})
        for k in ("lastTurnReport", "turnWrapUp", "postTurnSummary", "prs", "publishedArtifacts", "writtenRepositories", "writtenBranches", "worktreePath", "branch"):
            if meta.get(k):
                L.append(f"- **{k}**: {clip(json.dumps(meta[k], ensure_ascii=False), 600)}")
        for n in meta.get("sideSessionNotes") or []:
            L.append(f"- **child report** {n.get('title')}: {clip(n.get('report', ''), 600)}")
        if s["edits"]:
            L += ["", "### Files edited", *[f"- {p} ({n})" for p, n in sorted(s["edits"].items())]]
        if s["commits"]:
            L += ["", "### Commits", *[f"- {c['sha']} on {c['branch']}: {c['subject']}" for c in s["commits"]]]
        if s["links"]:
            L += ["", "### Links", *[f"- {u}" for u in s["links"]]]
        if s["sessions_started"]:
            L += ["", "### Sessions it started", *[f"- {x['title']}: {x['brief']}" for x in s["sessions_started"]]]
        if s["commands"]:
            L += ["", "### Notable commands", *[f"- {c['at']}: `{c['cmd']}`" for c in s["commands"]]]
        L += ["", "### Timeline"]
        items = [(p["at"] or "", "USER", p["text"]) for p in s["prompts"]]
        items += [(x["at"] or "", "CLAUDE", x["text"]) for x in s["said"]]
        items += [(r["at"] or "", "RECAP", r["recap"] + (f" | ASK: {r['ask']}" if r.get("ask") else "")) for r in s["recaps"]]
        items += [(data["shots"][i]["at"] or "", "SHOT", f"{i} via {data['shots'][i]['via']}") for i in s["shots"] if i in data["shots"]]
        for at, who, txt in sorted(items, key=lambda x: x[0]):
            L.append(f"- {at[:19]} **{who}** {txt}".replace("\n", " ⏎ "))
    L += ["", "## Screenshots", ""]
    for i, r in data["shots"].items():
        L.append(f"- {i} ({r['file']}) {r['at']} session {r['session']}{' agent ' + r['agent'] if r.get('agent') else ''} via {r['via']}"
                 + (f" | context: {r['context']}" if r.get("context") else "")
                 + (f" | Claude then said: {r['said_after']}" if r.get("said_after") else ""))
    open(os.path.join(out, "digest.md"), "w").write("\n".join(L) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--session", default=os.environ.get("CLAUDE_CODE_HOST_SESSION_ID") or os.environ.get("CLAUDE_CODE_SESSION_ID"))
    ap.add_argument("--out")
    ap.add_argument("--no-chain", action="store_true")
    a = ap.parse_args()
    if not a.session:
        sys.exit("No session id: pass --session (no CLAUDE_CODE_HOST_SESSION_ID or CLAUDE_CODE_SESSION_ID in the environment).")

    meta = load_app_sessions()
    sid = resolve(meta, a.session)
    if sid:
        root, order = build_chain(meta, sid, not a.no_chain)
    else:  # plain CLI session: no app metadata, one transcript
        root, order = a.session, [{"id": a.session, "edge": "root", "depth": 0, "parent": None}]
        meta[a.session] = {"sessionId": a.session, "cliSessionId": a.session, "title": a.session}

    title = meta[root].get("title") or root
    out = a.out or default_out(root, title)
    os.makedirs(out, exist_ok=True)
    col = Collector(out)

    sessions = []
    for o in order:
        m = meta[o["id"]]
        acc = empty()
        files = []
        for cid in cli_ids(m):
            for f in transcript_files(cid):
                files.append(f)
                acc = merge(acc, col.read_transcript(f, o["id"]))
            for f in subagent_files(cid):
                files.append(f)
                acc = merge(acc, col.read_transcript(f, o["id"], agent=os.path.basename(f)[:-6]))
        keep = {k: m.get(k) for k in ("lastTurnReport", "turnWrapUp", "postTurnSummary", "prs", "publishedArtifacts",
                                        "writtenRepositories", "writtenBranches", "worktreePath", "branch", "sideSessionNotes", "queuedSideSessionNotes") if m.get(k)}
        if keep.get("sideSessionNotes"):
            keep["sideSessionNotes"] = [{"title": n.get("title"), "sessionId": n.get("sessionId"), "report": n.get("report")} for n in keep["sideSessionNotes"]]
        keep.pop("queuedSideSessionNotes", None)
        sessions.append({**o, "title": m.get("title") or o["id"], "cwd": m.get("cwd"), "model": m.get("model"),
                         "created": iso(m.get("createdAt")), "transcripts": files, "app": keep, **acc})

    data = {"title": title, "root": root, "collected_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "out": out, "sessions": sessions, "shots": col.shots}
    json.dump(data, open(os.path.join(out, "evidence.json"), "w"), indent=1, ensure_ascii=False)
    write_digest(out, data)
    print(f"out: {out}")
    print(f"sessions: {len(sessions)} ({', '.join(s['edge'] + ':' + s['title'][:40] for s in sessions)})")
    print(f"screenshots: {len(col.shots)} in {col.shots_dir}")
    print(f"digest: {os.path.join(out, 'digest.md')} ({os.path.getsize(os.path.join(out, 'digest.md')) // 1024} KB)")
    print(f"report.json exists: {os.path.exists(os.path.join(out, 'report.json'))}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""List what the user worked on during given days, from their Claude Code transcripts.

Reads ~/.claude/projects/*/*.jsonl (top-level session files only, so sub-agent and side-chain
traffic is skipped), keeps the messages the user typed inside each local calendar day, drops
system noise, collapses forked duplicates, and groups the rest by project and session. It also
keeps the last assistant reply of each session, which says what the short prompts ("Yes, apply")
were about.

Usage:
    day_activity.py 2026-11-17
    day_activity.py today yesterday
    day_activity.py 2026-11-16..2026-11-20 --tz Europe/London

Output goes to a file (default: <tmpdir>/timesheet-report/<dates>.txt) because a busy day is
several hundred lines and long command output gets cut off. Read that file. Standard library only.
"""
import argparse
import glob
import json
import os
import re
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
except ImportError:  # Python < 3.9
    sys.exit("Python 3.9+ is needed (zoneinfo).")

HOME = os.path.expanduser("~")
PROJECTS = os.path.join(HOME, ".claude", "projects")

# Project folder name (after the home and repo-folder prefixes are removed) -> name on the timesheet.
# A folder that matches nothing is listed under its own folder name. Add a row when a new project starts.
LABELS = [
    (r"^clubmatch", "ClubMatch"),
    (r"^inspection-worx", "Inspection Worx (Veridate)"),
    (r"^erik", "ERIK"),
    (r"^(snapable|swigable)", "Snapable"),
    (r"^hudmac", "HudMac"),
    (r"^med-eze", "Med-eze"),
    (r"^etraklogic", "Etraklogic"),
    (r"^iss(-|$)", "ISS"),
    (r"^cinetopia", "Cinetopia"),
    (r"^agent-test", "Internal test tooling"),
    (r"^private-tmp-.*agent-test", "Internal test tooling"),
    (r"^agent-dev", "Development automation tooling"),
    (r"^tappable-support-agent", "Internal support assistant"),
    (r"^da-skills", "Development tooling"),
]

# Messages that are system traffic, not the user's own words.
NOISE = [
    re.compile(p)
    for p in (
        r"^<(command-|local-command|system-reminder|task-|ide_|agent-|side-sessions)",
        r"^\[Image",
        r"Request interrupted",
        r"^This session is being continued",
        r"^Another Claude session",
        r"^Update on pull request",
        r"^\[Cross-session idle notice\]",
        r"^Your response above was cut off",
        r"^\[Subagent hand-back\]",
    )
]


def project_dir_to_name(dirname):
    s = dirname
    home_prefix = "-" + HOME.strip("/").replace("/", "-") + "-"
    if s.startswith(home_prefix):
        s = s[len(home_prefix):]
    for p in ("tappable-repos-", "playgrounds-"):
        if s.startswith(p):
            s = s[len(p):]
            break
    s = s.lstrip("-")
    for rx, label in LABELS:
        if re.search(rx, s):
            return label, s
    return s or dirname, s


def parse_ts(s):
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(
            c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text"
        )
    return ""


def clean(msg, limit):
    """Return the text worth keeping, or None for noise."""
    m = re.sub(r"\s+", " ", msg).strip()
    if not m:
        return None
    sk = re.match(r"Base directory for this skill: (\S+)", m)
    if sk:
        return "[skill] " + os.path.basename(sk.group(1).rstrip("/"))
    if m.startswith("Delegated task node:"):
        t = re.search(r"\((.{0,90})", m)
        return "[delegated] " + (t.group(1) if t else "")
    if m.startswith("Quickstart, for the Artifact") or m.startswith("## Page contract"):
        return "[artifact page]"
    for rx in NOISE:
        if rx.search(m):
            return None
    m = re.sub(r"</?pasted_content[^>]*>", "", m).strip()
    # A message another thread sent into this session, not typed by the user.
    m = re.sub(r"^\[T3 Code: [^\]]*not the user\.\]\s*", "[relayed] ", m)
    if re.match(r"^#{1,2} ", m) and len(m) > 300:  # a skill or command expanded into the prompt
        return "[skill] " + m[:80]
    lim = 300 if m.startswith("Background (from the session") else limit
    return m[:lim]


def local_day_window(d, tz):
    lo = datetime(d.year, d.month, d.day, tzinfo=tz)
    hi = datetime.combine(d + timedelta(days=1), datetime.min.time(), tzinfo=tz)
    return lo, hi


def read_sessions(lo_utc, hi_utc, tz, limit, want_last, last_chars=500):
    """Return {project label: [session dicts]} for messages inside [lo_utc, hi_utc)."""
    found = {}
    lo_epoch = lo_utc.timestamp()
    for path in sorted(glob.glob(os.path.join(PROJECTS, "*", "*.jsonl"))):
        try:
            if os.path.getmtime(path) < lo_epoch:
                continue
        except OSError:
            continue
        label, slug = project_dir_to_name(os.path.basename(os.path.dirname(path)))
        prompts, last_reply = [], ""
        try:
            fh = open(path, errors="ignore")
        except OSError:
            continue
        with fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if d.get("isSidechain") or d.get("type") not in ("user", "assistant"):
                    continue
                ts = parse_ts(d.get("timestamp", ""))
                if ts is None or not (lo_utc <= ts < hi_utc):
                    continue
                body = text_of((d.get("message") or {}).get("content"))
                if d["type"] == "assistant":
                    if want_last and body.strip():
                        last_reply = re.sub(r"\s+", " ", body).strip()[:last_chars]
                    continue
                kept = clean(body, limit)
                if kept is None:
                    continue
                stamp = ts.astimezone(tz).strftime("%H:%M")
                if prompts and prompts[-1][1] == kept and kept.startswith("["):
                    continue  # collapse repeated markers such as [artifact page]
                prompts.append((stamp, kept))
        if prompts:
            found.setdefault(label, []).append(
                {"sid": os.path.basename(path)[:8], "slug": slug, "prompts": prompts,
                 "last": last_reply, "copies": 1}
            )
    # Forked sessions repeat the same prompt list under several ids: keep one, count the rest.
    for label, sessions in found.items():
        seen, unique = {}, []
        for s in sessions:
            key = (s["slug"], tuple(t for _, t in s["prompts"]))
            if key in seen:
                seen[key]["copies"] += 1
            else:
                seen[key] = s
                unique.append(s)
        found[label] = sorted(unique, key=lambda s: s["prompts"][0][0])
    return found


def expand_dates(tokens, tz):
    today = datetime.now(tz).date()
    days = []
    for tok in tokens:
        t = tok.strip().lower()
        if t == "today":
            days.append(today)
        elif t == "yesterday":
            days.append(today - timedelta(days=1))
        elif ".." in t:
            a, b = t.split("..", 1)
            start, end = date.fromisoformat(a), date.fromisoformat(b)
            while start <= end:
                days.append(start)
                start += timedelta(days=1)
        else:
            days.append(date.fromisoformat(t))
    return days


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dates", nargs="+", help="YYYY-MM-DD, today, yesterday, or START..END")
    ap.add_argument("--tz", default="Asia/Kolkata", help="time zone that defines the calendar day")
    ap.add_argument("--out", default=os.path.join(tempfile.gettempdir(), "timesheet-report"))
    ap.add_argument("--chars", type=int, default=170, help="characters kept per prompt")
    ap.add_argument("--last-chars", type=int, default=500, help="characters kept of each session's last reply")
    ap.add_argument("--no-last", action="store_true", help="leave out each session's last reply")
    ap.add_argument("--stdout", action="store_true", help="print instead of writing a file")
    args = ap.parse_args()

    try:
        tz = ZoneInfo(args.tz)
    except Exception:
        sys.exit("Unknown time zone: " + args.tz)
    try:
        days = expand_dates(args.dates, tz)
    except ValueError as e:
        sys.exit("Bad date (" + str(e) + "). Use YYYY-MM-DD, today, yesterday or START..END.")

    days = sorted(set(days))
    now = datetime.now(timezone.utc)
    lines = []
    for d in days:
        lo, hi = local_day_window(d, tz)
        lo_u, hi_u = lo.astimezone(timezone.utc), hi.astimezone(timezone.utc)
        found = read_sessions(lo_u, hi_u, tz, args.chars, not args.no_last, args.last_chars)
        n_sessions = sum(len(v) for v in found.values())
        n_copies = sum(s["copies"] - 1 for v in found.values() for s in v)
        n_prompts = sum(len(s["prompts"]) for v in found.values() for s in v)
        stamps = sorted(p[0] for v in found.values() for s in v for p in s["prompts"])
        partial = " (today, day not over yet)" if lo_u <= now < hi_u else ""
        lines.append("=== %s %s, %s%s ===" % (d.strftime("%A"), d.isoformat(), args.tz, partial))
        if not found:
            lines.append("No Claude Code activity recorded on this day.")
            lines.append("")
            continue
        lines.append(
            "sessions %d (%d duplicate forks collapsed), prompts %d, first %s, last %s"
            % (n_sessions, n_copies, n_prompts, stamps[0], stamps[-1])
        )
        order = sorted(found, key=lambda k: -sum(len(s["prompts"]) for s in found[k]))
        for label in order:
            lines.append("")
            lines.append("## %s  [folders: %s]" % (label, ", ".join(sorted({s["slug"] for s in found[label]}))))
            for s in found[label]:
                first, last = s["prompts"][0][0], s["prompts"][-1][0]
                extra = " +%d identical fork(s)" % (s["copies"] - 1) if s["copies"] > 1 else ""
                lines.append("### %s %s-%s (%d prompts)%s" % (s["sid"], first, last, len(s["prompts"]), extra))
                for stamp, text in s["prompts"]:
                    lines.append("%s %s" % (stamp, text))
                if s["last"]:
                    lines.append("last reply: " + s["last"])
        lines.append("")

    text = "\n".join(lines)
    if args.stdout:
        print(text)
        return
    os.makedirs(args.out, exist_ok=True)
    name = days[0].isoformat() if len(days) == 1 else "%s_to_%s" % (days[0].isoformat(), days[-1].isoformat())
    out_path = os.path.join(args.out, name + ".txt")
    with open(out_path, "w") as fh:
        fh.write(text + "\n")
    print("wrote %s (%d lines)" % (out_path, len(lines)))
    for ln in lines:
        if ln.startswith("===") or ln.startswith("sessions ") or ln.startswith("No Claude Code"):
            print(ln)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Build one ordered work list from a project's issue backlogs and trap register, for the backlog-worker skill.

Usage:
  worklist.py queue <workspace> [--limit N]       the ordered list, as JSON
  worklist.py claim <workspace> <trap id> [--release]
                                                 set an open trap to planned (or a planned one back to open)

The workspace holds docs/issues-info-docs/ (or the folder .claude/cli-tools.json's upkeep.issues names) and
docs/traps/register.json. Order: security, tooling, High product rows, open traps, then the rest; inside a tier,
High before Medium before Low, then by ID.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SEV = {"high": 0, "medium": 1, "low": 2}
PICK = {"open", "partly"}
SECURITY_WORDS = re.compile(
    r"\b(security|access|tenan\w*|permission\w*|another (school|club|tenant|customer)|reach(able)?|leak\w*|"
    r"sign-in|authori[sz]\w*|role)\b", re.I)
ROUTES = [
    (re.compile(r"agent-test", re.I), "agent-test"),
    (re.compile(r"agent-dev", re.I), "agent-dev"),
    (re.compile(r"seed|scenario|ledger|\bcli\b|cmx|iwx|pnpm ex|runner|fixture", re.I), "maintain-cli-tools"),
    (re.compile(r"feature map|map entry", re.I), "feature-map"),
    (re.compile(r"\bskills?\b", re.I), "maintain-verification-skill-advanced"),
]


def issue_folder(ws):
    manifest = Path(ws) / ".claude" / "cli-tools.json"
    rel = "docs/issues-info-docs"
    if manifest.exists():
        rel = json.loads(manifest.read_text(encoding="utf-8")).get("upkeep", {}).get("issues", rel)
    return Path(ws) / rel


def split_row(line):
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def rows(folder):
    for path in sorted(Path(folder).glob("*backlog*.md")):
        lines = path.read_text(encoding="utf-8").splitlines()
        header = next((l for l in lines if re.match(r"^\|\s*ID\s*\|", l)), None)
        if not header:
            continue
        cols = [c.lower() for c in split_row(header)]
        for line in lines:
            if not re.match(r"^\|\s*[A-Z]+-\d+\s*\|", line):
                continue
            cells = dict(zip(cols, split_row(line)))
            yield path, cells


def severity(text):
    return SEV.get(re.sub(r"[^a-z]", "", (text or "").lower()), 3)


def status_word(text):
    return re.split(r"[:(\s]", (text or "").strip(), maxsplit=1)[0].lower()


def tooling_route(area, finding):
    for text in (area, finding):
        route = next((route for rx, route in ROUTES if rx.search(text)), None)
        if route:
            return route
    return "tooling"


def number(item_id):
    m = re.search(r"(\d+)$", item_id)
    return int(m.group(1)) if m else 0


BUG_HUNT_REF = re.compile(r"bug-hunt:([\w.-]+)#([\w-]+(?:,[\w-]+)*)")


def bug_hunt_evidence(ws, cells):
    """The kept bug hunt record a row cites (`bug-hunt:<topic>#BUG-003`), with absolute screenshot paths."""
    m = BUG_HUNT_REF.search(" ".join(cells.values()))
    if not m:
        return None
    topic, ids = m.group(1), m.group(2).split(",")
    run = (Path(ws) / "tmp" / "keep" / "bug-hunt" / topic).resolve()
    bugs_file = run / "bugs.json"
    if not bugs_file.exists():
        return {"missing": f"bug hunt run {topic} not found at {run}: work from the row's own text"}
    data = json.loads(bugs_file.read_text(encoding="utf-8"))
    by_id = {str(b.get("id")): b for b in (data.get("bugs", []) if isinstance(data, dict) else data)}
    bugs = []
    for bug_id in ids:
        bug = dict(by_id.get(bug_id, {"id": bug_id, "missing": "not in bugs.json"}))
        bug["screenshots"] = [
            {**shot, "file": str(run / shot["file"])} for shot in bug.get("screenshots", []) if "file" in shot
        ]
        bugs.append(bug)
    return {"run": str(run), "report": f"{run}/bug-report.html#{ids[0]}", "bugs": bugs}


def register_path(ws):
    return Path(ws) / "docs" / "traps" / "register.json"


def load_register(ws):
    path = register_path(ws)
    if not path.exists():
        return None, []
    data = json.loads(path.read_text(encoding="utf-8"))
    return data, data["traps"] if isinstance(data, dict) else data


def build(ws, limit=None):
    queue, unchecked, skipped, person = [], [], [], []
    folder = issue_folder(ws)
    security_backlog = any(folder.glob("security-*backlog*.md"))
    for path, c in rows(folder):
        item_id = c.get("id", "")
        prefix = item_id.split("-")[0]
        sev = severity(c.get("sev") or c.get("severity"))
        text = f"{c.get('area', '')} {c.get('finding', '')}"
        item = {"kind": "row", "id": item_id, "file": path.name, "sev": sev, "area": c.get("area", ""),
                "repo": c.get("repo", ""), "status": c.get("status", ""), "summary": c.get("finding", "")[:240]}
        word = status_word(c.get("status"))
        if prefix == "ENV":
            person.append(item)
            continue
        if word == "unchecked":
            unchecked.append(item)
            continue
        if word not in PICK:
            skipped.append(item)
            continue
        if prefix == "SEC" or (not security_backlog and prefix == "FN" and sev == 0 and SECURITY_WORDS.search(text)):
            tier = 1
        elif prefix == "TL":
            tier = 2
        elif prefix in ("FN", "UX") and sev == 0:
            tier = 3
        else:
            tier = 5
        item["tier"] = tier
        item["route"] = tooling_route(c.get("area", ""), c.get("finding", "")) if prefix == "TL" else "product-fix"
        evidence = bug_hunt_evidence(ws, c)
        if evidence:
            item["evidence"] = evidence
        queue.append(item)
    _, traps = load_register(ws)
    for t in traps:
        if t.get("status") != "open":
            continue
        queue.append({"kind": "trap", "id": t["id"], "file": "docs/traps/register.json",
                      "sev": severity(t.get("severity")), "area": t.get("family", ""), "repo": t.get("repo", ""),
                      "status": "open", "summary": (t.get("summary") or t.get("harm") or "")[:240],
                      "tier": 4, "route": "trap-hunt"})
    queue.sort(key=lambda i: (i["tier"], i["sev"], i["kind"] == "trap", number(i["id"]), i["id"]))
    if limit:
        queue = queue[:limit]
    return {"workspace": str(Path(ws).resolve()), "queue": queue, "unchecked": unchecked,
            "skipped": skipped, "for_a_person": person}


def claim(ws, trap_id, release=False):
    _, traps = load_register(ws)
    trap = next((t for t in traps if t.get("id") == trap_id), None)
    if trap is None:
        raise SystemExit(f"no trap {trap_id} in {register_path(ws)}")
    want, new = ("planned", "open") if release else ("open", "planned")
    if trap.get("status") != want:
        raise SystemExit(f"trap {trap_id} is {trap.get('status')}, not {want}" if release
                         else f"trap {trap_id} is {trap.get('status')}, not open")
    path = register_path(ws)
    text = path.read_text(encoding="utf-8")
    start = re.search(r'"id"\s*:\s*' + re.escape(json.dumps(trap_id)), text)
    nxt = re.search(r'"id"\s*:', text[start.end():])
    end = start.end() + nxt.start() if nxt else len(text)
    status = re.compile(r'("status"\s*:\s*)"' + want + '"')
    before = text[:start.start()]
    block = text[start.start():end]
    if not status.search(block):
        head = before.rfind("{")
        block, before = text[head:end], text[:head]
    new_block, n = status.subn(r'\1"' + new + '"', block, count=1)
    if n != 1:
        raise SystemExit(f"could not find the status of {trap_id} in {path}")
    path.write_text(before + new_block + text[len(before) + len(block):], encoding="utf-8")
    return {"id": trap_id, "status": new}


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("queue")
    s.add_argument("workspace")
    s.add_argument("--limit", type=int)
    s = sub.add_parser("claim")
    s.add_argument("workspace")
    s.add_argument("trap")
    s.add_argument("--release", action="store_true")
    a = ap.parse_args(argv)
    out = build(a.workspace, a.limit) if a.cmd == "queue" else claim(a.workspace, a.trap, a.release)
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

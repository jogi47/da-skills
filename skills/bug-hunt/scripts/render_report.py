#!/usr/bin/env python3
"""Render a bug hunt's bugs.json into bug-report.md and a self-contained bug-report.html.

Usage:
    python3 render_report.py <run folder> [--no-embed] [--check]

<run folder> holds bugs.json and the shots/ it references. The HTML embeds every screenshot as a
data URI so the one file can be shared as it is; --no-embed links them by relative path instead.
--check validates bugs.json and exits without writing anything.

Standard library only.
"""

import argparse
import base64
import html
import json
import mimetypes
import sys
from pathlib import Path

SEVERITIES = ["blocker", "major", "minor", "cosmetic"]
STATUSES = ["confirmed", "not-reproduced", "known"]
AREA_STATUSES = ["covered", "partly", "unreachable"]
FORBIDDEN_KEYS = {
    "fix", "fixes", "solution", "suggestion", "suggested_fix", "root_cause", "cause",
    "recommendation", "proposed_fix",
}
REQUIRED_BUG = [
    "id", "title", "severity", "status", "area", "impact", "steps", "expected", "actual",
    "screenshots",
]
STATUS_LABEL = {"confirmed": "Confirmed", "not-reproduced": "Seen once", "known": "Already known"}


def fail(errors):
    for e in errors:
        print(f"error: {e}", file=sys.stderr)
    sys.exit(1)


def find_forbidden(obj, path="$"):
    hits = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k.lower() in FORBIDDEN_KEYS:
                hits.append(f"{path}.{k}: fixes and causes do not belong in a bug report")
            hits.extend(find_forbidden(v, f"{path}.{k}"))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            hits.extend(find_forbidden(v, f"{path}[{i}]"))
    return hits


def validate(data, root):
    errors = find_forbidden(data)
    if not isinstance(data.get("bugs"), list):
        return errors + ["bugs must be a list"]
    area_names = set()
    for i, a in enumerate(data.get("areas", [])):
        if not a.get("name"):
            errors.append(f"areas[{i}] has no name")
        area_names.add(a.get("name"))
        if a.get("status") not in AREA_STATUSES:
            errors.append(f"areas[{i}].status must be one of {AREA_STATUSES}")
    seen_ids = set()
    for i, b in enumerate(data["bugs"]):
        where = b.get("id") or f"bugs[{i}]"
        for f in REQUIRED_BUG:
            if f not in b or b[f] in ("", None):
                errors.append(f"{where}: missing {f}")
        if b.get("id") in seen_ids:
            errors.append(f"{where}: duplicate id")
        seen_ids.add(b.get("id"))
        if b.get("severity") not in SEVERITIES:
            errors.append(f"{where}: severity must be one of {SEVERITIES}")
        if b.get("status") not in STATUSES:
            errors.append(f"{where}: status must be one of {STATUSES}")
        if b.get("status") == "known" and not b.get("known_ref"):
            errors.append(f"{where}: status known needs known_ref")
        if area_names and b.get("area") not in area_names:
            errors.append(f"{where}: area {b.get('area')!r} is not in areas")
        if not isinstance(b.get("steps", []), list):
            errors.append(f"{where}: steps must be a list")
        shots = b.get("screenshots", [])
        if not isinstance(shots, list):
            errors.append(f"{where}: screenshots must be a list")
            continue
        if not shots and not b.get("evidence"):
            errors.append(f"{where}: no screenshot and no evidence saying why")
        for s in shots:
            p = root / s.get("file", "")
            if not s.get("file") or not p.is_file():
                errors.append(f"{where}: screenshot not found: {s.get('file')}")
    return errors


def sort_bugs(bugs):
    return sorted(bugs, key=lambda b: (SEVERITIES.index(b["severity"]), b["id"]))


def counts(bugs):
    return {s: sum(1 for b in bugs if b["severity"] == s) for s in SEVERITIES}


# ---------- Markdown ----------

def render_md(data):
    bugs = sort_bugs(data["bugs"])
    run = data.get("run", {})
    c = counts(bugs)
    out = [f"# {data.get('title', 'Bug hunt')}", ""]
    if run.get("scope"):
        out += [run["scope"], ""]
    out += [
        f"- Date: {run.get('date', '')}",
        f"- Stack: {run.get('stack', '')}",
    ]
    for repo, sha in (run.get("commits") or {}).items():
        out.append(f"- {repo}: `{sha}`")
    out += ["", "## Summary", "",
            "| Severity | Bugs |", "| --- | --- |"]
    out += [f"| {s.capitalize()} | {c[s]} |" for s in SEVERITIES]
    out += [f"| Total | {len(bugs)} |", ""]
    out += ["| ID | Severity | Title | Area | Status |", "| --- | --- | --- | --- | --- |"]
    for b in bugs:
        out.append(f"| [{b['id']}](#{b['id'].lower()}) | {b['severity']} | {b['title']} | "
                   f"{b['area']} | {STATUS_LABEL[b['status']]} |")
    out.append("")
    for b in bugs:
        out += [f"## {b['id']}: {b['title']}", "",
                f"**Severity:** {b['severity']} · **Status:** {STATUS_LABEL[b['status']]}"
                + (f" ({b['known_ref']})" if b.get("known_ref") else ""),
                ""]
        meta = [("Area", b.get("area")), ("Surface", b.get("surface")), ("Role", b.get("role")),
                ("Where", b.get("where")), ("Frequency", b.get("frequency"))]
        out += [f"- {k}: {v}" for k, v in meta if v]
        out += ["", "### Effect on users now", "", b["impact"], ""]
        if b.get("preconditions"):
            out += ["### Before you start", "", b["preconditions"], ""]
        out += ["### Steps", ""]
        out += [f"{i}. {s}" for i, s in enumerate(b["steps"], 1)]
        out += ["", "### Expected", "", b["expected"]
                + (f" (source: {b['expected_source']})" if b.get("expected_source") else ""),
                "", "### Actual", "", b["actual"], ""]
        if b.get("screenshots"):
            out += ["### Screenshots", ""]
            for s in b["screenshots"]:
                cap = s.get("caption", "")
                out += [f"![{cap or b['id']}]({s['file']})", ""]
                if cap:
                    out += [f"*{cap}*", ""]
        if b.get("evidence"):
            out += ["### Other evidence", ""] + [f"- {e}" for e in b["evidence"]] + [""]
    areas = data.get("areas", [])
    if areas:
        out += ["## Coverage", "", "| Area | Surface | Role | Status | Notes |",
                "| --- | --- | --- | --- | --- |"]
        out += [f"| {a['name']} | {a.get('surface', '')} | {a.get('role', '')} | {a['status']} | "
                f"{a.get('notes', '')} |" for a in areas]
        out.append("")
    return "\n".join(out)


# ---------- HTML ----------

CSS = """
:root{--bg:#f7f7f5;--card:#fff;--ink:#1d1d1b;--muted:#64625d;--line:#e3e1dc;--accent:#2f5d8a;
--blocker:#b42318;--blocker-bg:#fde8e6;--major:#b54708;--major-bg:#fdeedc;--minor:#8a6d00;--minor-bg:#fbf3cf;
--cosmetic:#475467;--cosmetic-bg:#eef0f3;--impact-bg:#f1f5fa}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#161615;--card:#20201e;--ink:#eceae5;
--muted:#a3a09a;--line:#34332f;--accent:#8ab4e0;--blocker:#ff8a80;--blocker-bg:#3a1714;--major:#ffb066;
--major-bg:#3a2410;--minor:#e8cf5c;--minor-bg:#33290a;--cosmetic:#b4bcc8;--cosmetic-bg:#2a2d31;--impact-bg:#1e2733}}
:root[data-theme="dark"]{--bg:#161615;--card:#20201e;--ink:#eceae5;--muted:#a3a09a;--line:#34332f;--accent:#8ab4e0;
--blocker:#ff8a80;--blocker-bg:#3a1714;--major:#ffb066;--major-bg:#3a2410;--minor:#e8cf5c;--minor-bg:#33290a;
--cosmetic:#b4bcc8;--cosmetic-bg:#2a2d31;--impact-bg:#1e2733}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
main{max-width:980px;margin:0 auto;padding:32px 16px 64px}
h1{font-size:26px;margin:0 0 4px}
.sub{color:var(--muted);margin:0 0 20px}
.strip{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 20px}
.chip{border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:999px;padding:6px 14px;
font:inherit;font-size:14px;cursor:pointer}
.chip[aria-pressed="true"]{border-color:var(--accent);box-shadow:inset 0 0 0 1px var(--accent)}
.chip b{margin-left:4px}
.sev{display:inline-block;border-radius:6px;padding:1px 8px;font-size:12px;font-weight:600;text-transform:uppercase;letter-spacing:.03em}
.sev.blocker{color:var(--blocker);background:var(--blocker-bg)}.sev.major{color:var(--major);background:var(--major-bg)}
.sev.minor{color:var(--minor);background:var(--minor-bg)}.sev.cosmetic{color:var(--cosmetic);background:var(--cosmetic-bg)}
.stat{font-size:12px;color:var(--muted);border:1px solid var(--line);border-radius:6px;padding:1px 8px}
details.bug{background:var(--card);border:1px solid var(--line);border-radius:10px;margin:0 0 10px}
details.bug>summary{list-style:none;cursor:pointer;padding:14px 16px;display:flex;gap:10px;align-items:baseline;flex-wrap:wrap}
details.bug>summary::-webkit-details-marker{display:none}
.bid{font-variant-numeric:tabular-nums;color:var(--muted);font-size:13px}
.btitle{font-weight:600;flex:1 1 300px}
.body{padding:0 16px 16px;border-top:1px solid var(--line)}
.meta{display:flex;flex-wrap:wrap;gap:6px 18px;color:var(--muted);font-size:13px;margin:12px 0}
.impact{background:var(--impact-bg);border-left:3px solid var(--accent);padding:10px 14px;border-radius:6px;margin:12px 0}
.impact h3{margin:0 0 4px}
h3{font-size:13px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);margin:16px 0 6px}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:12px}
@media (max-width:640px){.cols{grid-template-columns:1fr}}
.box{border:1px solid var(--line);border-radius:8px;padding:10px 12px}
ol{margin:0;padding-left:22px}
.shots{display:flex;flex-wrap:wrap;gap:12px}
figure{margin:0;width:280px;max-width:100%}
figure img{width:100%;border:1px solid var(--line);border-radius:6px;cursor:zoom-in;display:block}
figcaption{font-size:13px;color:var(--muted);margin-top:4px}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{text-align:left;padding:8px;border-bottom:1px solid var(--line);vertical-align:top}
.wrap{overflow-x:auto}
footer{color:var(--muted);font-size:13px;margin-top:28px}
code{font-size:12px;word-break:break-all}
#lb{position:fixed;inset:0;background:rgba(0,0,0,.85);display:none;align-items:center;justify-content:center;padding:16px;cursor:zoom-out;z-index:9}
#lb.open{display:flex}#lb img{max-width:100%;max-height:100%;border-radius:6px}
.toolbar{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:center;margin-bottom:10px}
.toolbar button{font:inherit;font-size:13px;background:none;border:none;color:var(--accent);cursor:pointer;padding:0}
"""

JS = """
(function(){
  var chips=document.querySelectorAll('.chip[data-sev]');var bugs=document.querySelectorAll('details.bug');
  var active=null;
  chips.forEach(function(c){c.addEventListener('click',function(){
    active=(active===c.dataset.sev)?null:c.dataset.sev;
    chips.forEach(function(x){x.setAttribute('aria-pressed',String(x.dataset.sev===active));});
    bugs.forEach(function(b){b.hidden=!!active&&b.dataset.sev!==active;});
  });});
  document.getElementById('expand').addEventListener('click',function(){
    var open=this.dataset.open!=='1';bugs.forEach(function(b){if(!b.hidden)b.open=open;});
    this.dataset.open=open?'1':'0';this.textContent=open?'Close all':'Open all';
  });
  var lb=document.getElementById('lb'),li=lb.querySelector('img');
  document.querySelectorAll('figure img').forEach(function(i){i.addEventListener('click',function(){
    li.src=i.src;li.alt=i.alt;lb.classList.add('open');});});
  lb.addEventListener('click',function(){lb.classList.remove('open');li.src='';});
  document.addEventListener('keydown',function(e){if(e.key==='Escape'){lb.classList.remove('open');li.src='';}});
  if(location.hash){var t=document.querySelector(location.hash);if(t&&t.tagName==='DETAILS')t.open=true;}
})();
"""


def e(s):
    return html.escape(str(s or ""), quote=True)


def img_src(root, rel, embed):
    if not embed:
        return e(rel)
    p = root / rel
    mime = mimetypes.guess_type(p.name)[0] or "image/png"
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode("ascii")


def render_html(data, root, embed):
    bugs = sort_bugs(data["bugs"])
    run = data.get("run", {})
    c = counts(bugs)
    title = data.get("title", "Bug hunt")
    parts = [
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">",
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">",
        f"<title>{e(title)}</title><style>{CSS}</style></head><body><main>",
        f"<h1>{e(title)}</h1>",
        f"<p class=\"sub\">{e(run.get('scope', ''))}"
        f"{' · ' if run.get('scope') else ''}{e(run.get('date', ''))} · {len(bugs)} bugs</p>",
        "<div class=\"strip\">",
    ]
    for s in SEVERITIES:
        parts.append(f"<button class=\"chip\" data-sev=\"{s}\" aria-pressed=\"false\">"
                     f"<span class=\"sev {s}\">{s}</span><b>{c[s]}</b></button>")
    parts.append("</div><div class=\"toolbar\"><span class=\"sub\" style=\"margin:0\">"
                 "Press a severity to show only those bugs. Press a bug to open it.</span>"
                 "<button id=\"expand\">Open all</button></div>")
    for b in bugs:
        sev = b["severity"]
        known = f" ({e(b['known_ref'])})" if b.get("known_ref") else ""
        parts.append(
            f"<details class=\"bug\" id=\"{e(b['id'].lower())}\" data-sev=\"{sev}\"><summary>"
            f"<span class=\"bid\">{e(b['id'])}</span><span class=\"sev {sev}\">{sev}</span>"
            f"<span class=\"btitle\">{e(b['title'])}</span>"
            f"<span class=\"stat\">{e(STATUS_LABEL[b['status']])}{known}</span></summary><div class=\"body\">")
        meta = [("Area", b.get("area")), ("Surface", b.get("surface")), ("Role", b.get("role")),
                ("Where", b.get("where")), ("Seen", b.get("frequency"))]
        parts.append("<div class=\"meta\">" + "".join(
            f"<span>{k}: <strong>{e(v)}</strong></span>" for k, v in meta if v) + "</div>")
        parts.append(f"<div class=\"impact\"><h3>Effect on users now</h3>{e(b['impact'])}</div>")
        if b.get("preconditions"):
            parts.append(f"<h3>Before you start</h3><p>{e(b['preconditions'])}</p>")
        parts.append("<h3>Steps</h3><ol>" + "".join(f"<li>{e(s)}</li>" for s in b["steps"]) + "</ol>")
        src = f"<br><small>Source: {e(b['expected_source'])}</small>" if b.get("expected_source") else ""
        parts.append(f"<div class=\"cols\"><div><h3>Expected</h3><div class=\"box\">{e(b['expected'])}{src}"
                     f"</div></div><div><h3>Actual</h3><div class=\"box\">{e(b['actual'])}</div></div></div>")
        if b.get("screenshots"):
            parts.append("<h3>Screenshots</h3><div class=\"shots\">")
            for s in b["screenshots"]:
                cap = s.get("caption", "")
                parts.append(f"<figure><img loading=\"lazy\" src=\"{img_src(root, s['file'], embed)}\" "
                             f"alt=\"{e(cap or b['id'])}\"><figcaption>{e(cap)}</figcaption></figure>")
            parts.append("</div>")
        if b.get("evidence"):
            parts.append("<h3>Other evidence</h3><ul>" + "".join(
                f"<li>{e(x)}</li>" for x in b["evidence"]) + "</ul>")
        parts.append("</div></details>")
    if not bugs:
        parts.append("<p>No bugs were confirmed in this hunt.</p>")
    areas = data.get("areas", [])
    if areas:
        parts.append("<h2>Coverage</h2><div class=\"wrap\"><table><thead><tr><th>Area</th><th>Surface</th>"
                     "<th>Role</th><th>Status</th><th>Notes</th></tr></thead><tbody>")
        for a in areas:
            parts.append(f"<tr><td>{e(a['name'])}</td><td>{e(a.get('surface'))}</td><td>{e(a.get('role'))}"
                         f"</td><td>{e(a['status'])}</td><td>{e(a.get('notes'))}</td></tr>")
        parts.append("</tbody></table></div>")
    commits = run.get("commits") or {}
    parts.append("<footer><p>Stack: " + e(run.get("stack", "")) + "</p>")
    if commits:
        parts.append("<p>" + "<br>".join(f"{e(k)}: <code>{e(v)}</code>" for k, v in commits.items()) + "</p>")
    parts.append("</footer></main><div id=\"lb\" role=\"dialog\" aria-label=\"Screenshot\"><img alt=\"\"></div>"
                 f"<script>{JS}</script></body></html>")
    return "".join(parts)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_folder")
    ap.add_argument("--no-embed", action="store_true", help="link screenshots instead of embedding them")
    ap.add_argument("--check", action="store_true", help="validate bugs.json only")
    args = ap.parse_args()
    root = Path(args.run_folder).resolve()
    src = root / "bugs.json"
    if not src.is_file():
        fail([f"{src} not found"])
    try:
        data = json.loads(src.read_text(encoding="utf-8"))
    except json.JSONDecodeError as ex:
        fail([f"bugs.json is not valid JSON: {ex}"])
    errors = validate(data, root)
    if errors:
        fail(errors)
    if args.check:
        print(f"ok: {len(data['bugs'])} bugs valid")
        return
    md = root / "bug-report.md"
    page = root / "bug-report.html"
    md.write_text(render_md(data), encoding="utf-8")
    page.write_text(render_html(data, root, not args.no_embed), encoding="utf-8")
    c = counts(data["bugs"])
    size_mb = page.stat().st_size / 1_000_000
    print(f"wrote {md}\nwrote {page} ({size_mb:.1f} MB)")
    print("bugs: " + ", ".join(f"{s} {c[s]}" for s in SEVERITIES))
    if size_mb > 15:
        print("warning: HTML is over 15 MB; use --no-embed or smaller screenshots before publishing",
              file=sys.stderr)


if __name__ == "__main__":
    main()

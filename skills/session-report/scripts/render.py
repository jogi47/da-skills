#!/usr/bin/env python3
"""Render a session report page from report.json (written by the agent) and evidence.json (written by
collect.py). Both live in the same folder; the page is written there as index.html and points at the
screenshots in shots/ by relative path, so the folder is the whole report.

Usage:
    render.py <report folder>
    render.py <report folder> --check     # validate only, print problems, write nothing

Exit code 1 when report.json is invalid (unknown screenshot ids, missing fields, bad status).
Standard library only.
"""
import argparse
import html
import json
import os
import sys
from datetime import datetime

STATUSES = {
    "done": ("Done", "ok"),
    "partly": ("Partly done", "warn"),
    "not-verified": ("Built, not verified", "warn"),
    "not-done": ("Not done", "bad"),
}
KINDS = {"feature": "New", "bugfix": "Bug fix", "change": "Changed", "removal": "Removed"}


def esc(s):
    return html.escape(str(s or ""), quote=True)


def para(s):
    """Plain text with blank-line paragraphs and '- ' bullet lines."""
    out, bullets = [], []
    for block in str(s or "").strip().split("\n\n"):
        lines = [l for l in block.split("\n") if l.strip()]
        if lines and all(l.lstrip().startswith("- ") for l in lines):
            out.append("<ul>" + "".join(f"<li>{esc(l.lstrip()[2:])}</li>" for l in lines) + "</ul>")
        elif lines:
            out.append("<p>" + "<br>".join(esc(l) for l in lines) + "</p>")
    return "".join(out)


def validate(rep, ev):
    errs = []
    shots = ev.get("shots", {})
    for f in ("title", "summary", "changes"):
        if f not in rep:
            errs.append(f"report.json: missing '{f}'")
    for i, c in enumerate(rep.get("changes", [])):
        where = f"changes[{i}] '{c.get('title', '?')}'"
        for f in ("title", "status", "before", "after"):
            if not c.get(f):
                errs.append(f"{where}: missing '{f}'")
        if c.get("status") not in STATUSES:
            errs.append(f"{where}: status must be one of {sorted(STATUSES)}")
        if c.get("kind") and c["kind"] not in KINDS:
            errs.append(f"{where}: kind must be one of {sorted(KINDS)}")
        for k in ("shots_before", "shots_after"):
            for s in c.get(k, []):
                if s not in shots:
                    errs.append(f"{where}: {k} has unknown screenshot id {s}")
    for s in rep.get("captions", {}):
        if s not in shots:
            errs.append(f"captions: unknown screenshot id {s}")
    for s in rep.get("hide_shots", []):
        if s not in shots:
            errs.append(f"hide_shots: unknown screenshot id {s}")
    return errs


def fmt_time(ts):
    if not ts:
        return ""
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone().strftime("%d %b %H:%M")
    except ValueError:
        return ts[:16]


CSS = """
:root{--bg:#f6f7f9;--card:#fff;--ink:#1c2128;--mute:#5b6572;--line:#e1e5ea;--accent:#2f6f5e;
--ok:#1f7a4d;--ok-bg:#e3f4ea;--warn:#8a5a00;--warn-bg:#fdf1d8;--bad:#a12a2a;--bad-bg:#fbe4e4;--chip:#eef1f4;
--before:#fbeeee;--after:#e9f5ee;--shadow:0 1px 2px rgba(0,0,0,.06)}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#121518;--card:#1b1f24;--ink:#e6e9ed;
--mute:#9aa4af;--line:#2c323a;--accent:#6cc1a6;--ok:#7fd3a3;--ok-bg:#1d3327;--warn:#f0c46b;--warn-bg:#3a2f17;
--bad:#f29b9b;--bad-bg:#3d2020;--chip:#262c33;--before:#2e2022;--after:#1c2e25;--shadow:none}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
main{max-width:1180px;margin:0 auto;padding:28px 16px 80px}
h1{font-size:26px;margin:0 0 6px}h2{font-size:19px;margin:36px 0 12px}h3{font-size:17px;margin:0}
.meta{color:var(--mute);font-size:13px}
.summary{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 18px;margin:16px 0;box-shadow:var(--shadow)}
.strip{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}
.chip{display:inline-block;font-size:12px;padding:2px 9px;border-radius:999px;background:var(--chip);color:var(--mute);white-space:nowrap}
.chip.ok{background:var(--ok-bg);color:var(--ok)}.chip.warn{background:var(--warn-bg);color:var(--warn)}.chip.bad{background:var(--bad-bg);color:var(--bad)}
.change{background:var(--card);border:1px solid var(--line);border-radius:12px;margin:0 0 18px;box-shadow:var(--shadow);overflow:hidden}
.change>header{padding:14px 18px;border-bottom:1px solid var(--line);display:flex;gap:10px;align-items:baseline;flex-wrap:wrap}
.ba{display:grid;grid-template-columns:1fr 1fr}
.ba>div{padding:14px 18px}.ba .b{background:var(--before)}.ba .a{background:var(--after)}
.ba h4{margin:0 0 6px;font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:var(--mute)}
.ba p{margin:0 0 8px}.ba ul{margin:0 0 8px;padding-left:20px}
.thumbs{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
.thumbs button{border:1px solid var(--line);padding:0;background:var(--card);border-radius:8px;cursor:zoom-in;overflow:hidden;width:180px}
.thumbs img{display:block;width:180px;height:120px;object-fit:cover;object-position:top}
.thumbs span{display:block;font-size:11px;color:var(--mute);padding:4px 6px;text-align:left;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.extra{padding:12px 18px;border-top:1px solid var(--line);font-size:14px}
.extra p{margin:4px 0}.extra .k{color:var(--mute)}
.noshot{font-size:13px;color:var(--mute);font-style:italic;margin-top:8px}
.list{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:4px 18px}
.list>div{padding:10px 0;border-bottom:1px solid var(--line)}.list>div:last-child{border:0}
details{background:var(--card);border:1px solid var(--line);border-radius:10px;margin:0 0 12px}
details>summary{cursor:pointer;padding:12px 18px;font-weight:600}
details>div{padding:0 18px 14px}
.tree{font-size:14px}.tree div{padding:3px 0}
.gallery{display:flex;flex-wrap:wrap;gap:8px}
a{color:var(--accent)}
#lb{position:fixed;inset:0;background:#0b0d0f;display:none;z-index:9;flex-direction:column}
#lb.on{display:flex}
#lb .stage{flex:1;display:flex;align-items:center;justify-content:center;min-height:0;padding:12px 60px}
#lb img{max-width:100%;max-height:100%;object-fit:contain;border-radius:4px;background:#fff}
#lb .cap{color:#e6e9ed;padding:10px 20px 16px;font-size:14px;text-align:center;max-height:22vh;overflow:auto}
#lb .cap b{color:#fff}#lb .cap .m{color:#9aa4af;font-size:12px}
#lb .nav{position:absolute;top:50%;transform:translateY(-50%);background:rgba(255,255,255,.12);color:#fff;border:0;font-size:28px;width:46px;height:64px;border-radius:8px;cursor:pointer}
#lb .prev{left:8px}#lb .next{right:8px}
#lb .bar{display:flex;justify-content:space-between;color:#cfd5db;padding:10px 16px;font-size:13px}
#lb .bar button{background:rgba(255,255,255,.12);color:#fff;border:0;border-radius:6px;padding:5px 12px;cursor:pointer;margin-left:6px}
@media (max-width:760px){.ba{grid-template-columns:1fr}.thumbs button,.thumbs img{width:140px}.thumbs img{height:95px}#lb .stage{padding:8px}}
"""

JS = """
const shots=[...document.querySelectorAll('[data-shot]')];
const seen=new Map();const order=[];
shots.forEach(b=>{const k=b.dataset.key;if(!seen.has(k)){seen.set(k,order.length);order.push(b)}b.addEventListener('click',()=>open(seen.get(k)))});
const lb=document.getElementById('lb'),img=lb.querySelector('img'),cap=lb.querySelector('.cap'),cnt=lb.querySelector('.count'),play=lb.querySelector('.play');
let i=0,timer=null;
const srcOf=b=>{const t=b.querySelector('img');return (t&&t.src)||b.dataset.src};
function show(){const b=order[i];img.src=srcOf(b);cap.innerHTML=b.dataset.cap;cnt.textContent=(i+1)+' / '+order.length;
 new Image().src=srcOf(order[(i+1)%order.length])}
function open(k){i=k;lb.classList.add('on');show();document.body.style.overflow='hidden'}
function close(){lb.classList.remove('on');document.body.style.overflow='';stop()}
function go(d){i=(i+d+order.length)%order.length;show()}
function stop(){clearInterval(timer);timer=null;play.textContent='Play'}
lb.querySelector('.prev').onclick=()=>go(-1);lb.querySelector('.next').onclick=()=>go(1);
lb.querySelector('.close').onclick=close;
play.onclick=()=>{if(timer)stop();else{timer=setInterval(()=>go(1),3500);play.textContent='Pause'}};
lb.querySelector('.stage').addEventListener('click',e=>{if(e.target===e.currentTarget)close()});
document.addEventListener('keydown',e=>{if(!lb.classList.contains('on'))return;
 if(e.key==='ArrowRight')go(1);else if(e.key==='ArrowLeft')go(-1);else if(e.key==='Escape')close();else if(e.key===' '){e.preventDefault();play.click()}});
let tx=null;lb.addEventListener('touchstart',e=>tx=e.touches[0].clientX);
lb.addEventListener('touchend',e=>{if(tx===null)return;const d=e.changedTouches[0].clientX-tx;if(Math.abs(d)>40)go(d<0?1:-1);tx=null});
"""


def render(rep, ev):
    shots = ev["shots"]
    captions = rep.get("captions", {})
    hidden = set(rep.get("hide_shots", []))
    sessions = {s["id"]: s for s in ev["sessions"]}

    def caption(sid, label=""):
        r = shots[sid]
        text = captions.get(sid) or r.get("said_after") or r.get("context") or r.get("via") or ""
        s = sessions.get(r.get("session"), {})
        m = f"{fmt_time(r.get('at'))} · {s.get('title', r.get('session', ''))}" + (" · sub-agent" if r.get("agent") else "")
        return (f"<b>{esc(label)}</b> " if label else "") + esc(text) + f"<br><span class=m>{esc(m)}</span>"

    def thumb(sid, label=""):
        r = shots[sid]
        short = captions.get(sid) or label or r.get("via") or ""
        return (f'<button data-shot data-key="{esc(sid)}" data-src="{esc(r["file"])}" data-cap="{esc(caption(sid, label))}">'
                f'<img loading="lazy" src="{esc(r["file"])}" alt="{esc(short)}"><span>{esc(short)}</span></button>')

    counts = {}
    for c in rep["changes"]:
        counts[c["status"]] = counts.get(c["status"], 0) + 1
    strip = "".join(f'<span class="chip {STATUSES[k][1]}">{n} {STATUSES[k][0].lower()}</span>' for k, n in counts.items())
    first = min((s["first"] for s in ev["sessions"] if s.get("first")), default=None)
    last = max((s["last"] for s in ev["sessions"] if s.get("last")), default=None)
    used = set()

    parts = [f"<h1>{esc(rep['title'])}</h1>",
             f'<div class=meta>{len(ev["sessions"])} session{"s" if len(ev["sessions"]) != 1 else ""}, {fmt_time(first)} to {fmt_time(last)}. '
             f'Updated {datetime.now().strftime("%d %b %Y %H:%M")}.</div>',
             f'<div class=strip>{strip}<span class=chip>{len([s for s in shots if s not in hidden])} screenshots</span></div>',
             f'<div class=summary>{para(rep["summary"])}</div>',
             "<h2>What changed for users</h2>"]
    if not rep["changes"]:
        parts.append('<div class=list><div>No user-visible change in these sessions.</div></div>')
    for c in rep["changes"]:
        lab, cls = STATUSES[c["status"]]
        chips = f'<span class="chip {cls}">{lab}</span>'
        if c.get("kind"):
            chips += f'<span class=chip>{esc(KINDS[c["kind"]])}</span>'
        if c.get("surface"):
            chips += f'<span class=chip>{esc(c["surface"])}</span>'
        tb = "".join(thumb(s, "Before") for s in c.get("shots_before", []))
        ta = "".join(thumb(s, "After") for s in c.get("shots_after", []))
        used |= set(c.get("shots_before", [])) | set(c.get("shots_after", []))
        nb = '<div class=noshot>No screenshot of this in the history.</div>'
        extra = ""
        for k, label in (("impact", "Who it affects"), ("verified", "How it was checked"), ("left", "What is left")):
            if c.get(k):
                extra += f'<p><span class=k>{label}:</span> {esc(c[k])}</p>'
        refs = c.get("refs") or []
        if refs:
            extra += '<p><span class=k>Where:</span> ' + ", ".join(
                f'<a href="{esc(r["url"])}">{esc(r["label"])}</a>' if r.get("url") else esc(r["label"]) for r in refs) + "</p>"
        parts.append(
            f'<section class=change><header><h3>{esc(c["title"])}</h3>{chips}</header>'
            f'<div class=ba><div class=b><h4>Before</h4>{para(c["before"])}<div class=thumbs>{tb}</div>{"" if tb else nb}</div>'
            f'<div class=a><h4>Now</h4>{para(c["after"])}<div class=thumbs>{ta}</div>{"" if ta else nb}</div></div>'
            + (f"<div class=extra>{extra}</div>" if extra else "") + "</section>")

    if rep.get("open"):
        parts.append("<h2>Not done or still open</h2><div class=list>")
        parts += [f"<div><b>{esc(o['title'])}</b>{para(o.get('detail'))}</div>" for o in rep["open"]]
        parts.append("</div>")
    if rep.get("other"):
        parts.append("<h2>Other work (no change users see)</h2><div class=list>")
        parts += [f"<div><b>{esc(o['title'])}</b>{para(o.get('detail'))}</div>" for o in rep["other"]]
        parts.append("</div>")

    rest = [s for s in shots if s not in used and s not in hidden]
    if rest:
        by = {}
        for s in sorted(rest, key=lambda s: shots[s].get("at") or ""):
            by.setdefault(shots[s]["session"], []).append(s)
        parts.append(f"<h2>All other screenshots ({len(rest)})</h2>")
        for sid, ids in by.items():
            parts.append(f'<details><summary>{esc(sessions.get(sid, {}).get("title", sid))} ({len(ids)})</summary>'
                         f'<div class="thumbs gallery">{"".join(thumb(s) for s in ids)}</div></details>')

    parts.append("<h2>Sessions in this report</h2><details><summary>"
                 f"{len(ev['sessions'])} session{'s' if len(ev['sessions']) != 1 else ''}</summary><div class=tree>")
    for s in ev["sessions"]:
        role = {"root": "first", "handoff": "handed over", "child": "child", "fork": "fork"}.get(s["edge"], s["edge"])
        parts.append(f'<div style="padding-left:{s["depth"] * 20}px">{esc(s["title"])} <span class=chip>{role}</span> '
                     f'<span class=meta>{esc(fmt_time(s.get("first")))} to {esc(fmt_time(s.get("last")))} · {esc(s["id"])}</span></div>')
    parts.append("</div></details>")

    lb = ('<div id=lb role=dialog aria-modal=true><div class=bar><span class=count></span><span>'
          '<button class=play>Play</button><button class=close>Close</button></span></div>'
          '<div class=stage><img alt=""></div><div class=cap></div>'
          '<button class="nav prev" aria-label=Previous>‹</button><button class="nav next" aria-label=Next>›</button></div>')
    return (f'<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">'
            f'<title>{esc(rep["title"])}</title><style>{CSS}</style></head><body><main>{"".join(parts)}</main>{lb}<script>{JS}</script></body></html>')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    rp, ep = os.path.join(a.folder, "report.json"), os.path.join(a.folder, "evidence.json")
    if not os.path.exists(ep):
        sys.exit(f"{ep} missing: run collect.py first")
    if not os.path.exists(rp):
        sys.exit(f"{rp} missing: write it first (see references/report-format.md)")
    rep, ev = json.load(open(rp)), json.load(open(ep))
    errs = validate(rep, ev)
    if errs:
        print("\n".join(errs))
        sys.exit(1)
    if a.check:
        print("report.json is valid")
        return
    out = os.path.join(a.folder, "index.html")
    open(out, "w").write(render(rep, ev))
    print(out)


if __name__ == "__main__":
    main()

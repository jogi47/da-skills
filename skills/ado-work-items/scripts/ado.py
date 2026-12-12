#!/usr/bin/env python3
"""Fast Azure DevOps ticket helper for the projects that have a profile (Clubmatch, Inspection Worx, ERIK).

Wraps the az CLI (already signed in) so an agent can read and update tickets in one call each,
without hand-writing WIQL, JMESPath or HTML parsing. Reads batch many tickets into one request.
Every write is a dry run that prints the exact plan; add --apply to perform it, which then reads
every touched item back.

  ado.py sprint [--profile P] [--mine] [--open]      current sprint, its items, board links
  ado.py show <ids...> [--full] [--comments] [--images DIR]
  ado.py links <ids...>                              board links only
  ado.py query "<WIQL WHERE clause>" [--profile P]   items matching a clause, same table as sprint
  ado.py state "<state>" <ids...> [--apply]          status only: change state, nothing else
  ado.py handoff <ids...> [--apply]                  finished work to QA, per the profile's rules
  ado.py block <ids...> [--apply]                    park a ticket waiting on an answer: Blocked, same tasks
  ado.py comment <id> --file body.html|.txt [--apply]
  ado.py attach <id> <files...> [--apply]            upload screenshots/files to the ticket's Attachments
  ado.py profiles                                    show the profiles and their fixed values

The profile is taken from each ticket's own project, else --profile, else the current folder.
Stdlib only. Python 3.8+.
"""
import argparse
import concurrent.futures as cf
import html
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.parse

ORG = "https://dev.azure.com/Tappable"  # tappable.visualstudio.com is the same organisation

PROFILES = {
    "clubmatch": {
        "project": "Clubmatch",
        "team": "Clubmatch Team",
        "link_host": "https://dev.azure.com/Tappable",
        "board_sprint": "item",          # board link uses the item's own iteration
        "task_iteration": "parent",      # new tasks go in the parent's sprint
        "dev": "jigar@tappable.co.uk",
        "qa": "ryan@tappable.co.uk",
        "qa_name": "Ryan",
        "blocked_types": {"Bug"},
        "folder_hint": "clubmatch",
    },
    "inspection-worx": {
        "project": "Inspection Worx",
        "team": "Inspection Worx Team",
        "link_host": "https://tappable.visualstudio.com",
        "board_sprint": "current",       # board link uses the current sprint
        "task_iteration": "current",     # new tasks go in the current sprint
        "dev": "jigar@tappable.co.uk",
        "qa": "mark@tappable.co.uk",
        "qa_name": "Mark",
        "blocked_types": {"Bug", "Product Backlog Item", "Task"},
        "folder_hint": "inspection-worx",
    },
    "erik": {
        "project": "ERIK",
        "team": "ERIK Team",
        "link_host": "https://dev.azure.com/Tappable",
        "board_sprint": "item",
        "task_iteration": "parent",
        # Many ERIK bugs sit in the backlog with no sprint; tasks made there never reach the taskboard.
        "tasks_need_sprint": True,
        "dev": "jigar@tappable.co.uk",
        "qa": "mark@tappable.co.uk",
        "qa_name": "Mark",
        "blocked_types": {"Bug", "Product Backlog Item", "Story Bug", "Infrastructure Change", "Task"},
        "folder_hint": "erik-workspace",
    },
}
PROJECT_TO_PROFILE = {p["project"]: k for k, p in PROFILES.items()}

# Child task titles that count as the developer's task (Fix, Implement, or a split such as Portal/Mobile).
DEV_TASK_RE = re.compile(r"^\s*(fix|implement|portal|mobile|backend|frontend|web|dev)\b", re.I)
QA_TASK_RE = re.compile(r"^\s*qa\b", re.I)
NO_TASK_TYPES = {"Story Bug"}
NO_TASK_PARENT_TYPES = {"Product Backlog Item", "Story Bug"}

LIST_FIELDS = ["System.Id", "System.WorkItemType", "System.Title", "System.State",
               "System.AssignedTo", "System.IterationPath", "System.TeamProject"]
TEXT_FIELDS = [("Description", "System.Description"),
               ("Repro steps", "Microsoft.VSTS.TCM.ReproSteps"),
               ("Acceptance criteria", "Microsoft.VSTS.Common.AcceptanceCriteria")]
ATT_RE = re.compile(r"_apis/wit/attachments/([0-9a-fA-F-]{36})")


# ---------------------------------------------------------------- az plumbing

class AzError(RuntimeError):
    pass


def az(args, body=None):
    """Run az with a list of arguments (no shell, so no quoting traps). Returns parsed JSON or None."""
    cmd = ["az"] + args + ["--only-show-errors", "-o", "json"]
    tmp = None
    if body is not None:
        tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        json.dump(body, tmp)
        tmp.close()
        cmd += ["--in-file", tmp.name]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True)
    finally:
        if tmp:
            os.unlink(tmp.name)
    if r.returncode != 0:
        msg = (r.stderr or r.stdout).strip()
        if "az login" in msg or "az devops login" in msg:
            msg += "\n(az is not signed in. Do not sign in on the user's behalf: report it.)"
        raise AzError(msg)
    out = r.stdout.strip()
    return json.loads(out) if out else None


def invoke(area, resource, route=None, query=None, method="GET", body=None, version="7.1"):
    a = ["devops", "invoke", "--org", ORG, "--area", area, "--resource", resource,
         "--http-method", method, "--api-version", version]
    if route:
        a += ["--route-parameters"] + [f"{k}={v}" for k, v in route.items()]
    if query:
        a += ["--query-parameters"] + [f"{k}={v}" for k, v in query.items()]
    return az(a, body)


def pmap(fn, items, workers=8):
    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(fn, items))


# ---------------------------------------------------------------- reads

def batch(ids, relations=False, fields=None):
    """Fetch many work items in one request per 200 ids. Missing ids are left out."""
    ids = list(dict.fromkeys(int(i) for i in ids))

    def one(chunk):
        body = {"ids": chunk, "errorPolicy": "Omit"}
        if relations:
            body["$expand"] = "Relations"   # REST refuses $expand together with fields
        elif fields:
            body["fields"] = fields
        return invoke("wit", "workitemsbatch", method="POST", body=body)

    out = {}
    for res in pmap(one, [ids[i:i + 200] for i in range(0, len(ids), 200)]):
        for v in res.get("value", []) if res else []:
            if v:
                out[v["id"]] = v
    return out


def comments(item_id, project):
    res, token, allc = None, None, []
    while True:
        q = {"$top": "200"}
        if token:
            q["continuationToken"] = token
        res = invoke("wit", "comments", route={"project": project, "workItemId": item_id},
                     query=q, version="7.1-preview")
        allc += res.get("comments", [])
        token = res.get("continuationToken")
        if not token:
            return allc, res.get("totalCount", len(allc))


_sprint_cache = {}


def current_sprint(profile_key):
    if profile_key not in _sprint_cache:
        p = PROFILES[profile_key]
        res = az(["boards", "iteration", "team", "list", "--org", ORG, "--project", p["project"],
                  "--team", p["team"], "--timeframe", "current"])
        _sprint_cache[profile_key] = res[0] if res else None
    return _sprint_cache[profile_key]


def wiql_ids(project, where, order="[System.Id]"):
    q = f"SELECT [System.Id] FROM WorkItems WHERE [System.TeamProject] = '{project}' AND ({where}) ORDER BY {order}"
    res = az(["boards", "query", "--org", ORG, "--project", project, "--wiql", q])
    return [r["id"] for r in res or []]


# ---------------------------------------------------------------- helpers

def f(item, name, default=""):
    return item.get("fields", {}).get(name, default)


def who(v):
    if isinstance(v, dict):
        return v.get("displayName") or v.get("uniqueName") or ""
    return v or ""


def who_email(v):
    return (v.get("uniqueName") or "").lower() if isinstance(v, dict) else (v or "").lower()


def profile_for(item=None, explicit=None):
    if item is not None:
        k = PROJECT_TO_PROFILE.get(f(item, "System.TeamProject"))
        if k:
            return k
    if explicit:
        return explicit
    cwd = os.getcwd().lower()
    for k, p in PROFILES.items():
        if p["folder_hint"] in cwd:
            return k
    return None


def rel_ids(item, kind):
    rt = {"children": "System.LinkTypes.Hierarchy-Forward", "parent": "System.LinkTypes.Hierarchy-Reverse"}[kind]
    return [int(r["url"].rsplit("/", 1)[1]) for r in item.get("relations") or [] if r.get("rel") == rt]


def attachments(item, comment_list=()):
    guids = []
    for r in item.get("relations") or []:
        if r.get("rel") == "AttachedFile":
            guids.append((r["url"].rsplit("/", 1)[1], r.get("attributes", {}).get("name", "file")))
    blobs = [str(v) for v in item.get("fields", {}).values()] + [c.get("text", "") for c in comment_list]
    seen = {g for g, _ in guids}
    for b in blobs:
        for g in ATT_RE.findall(b):
            if g not in seen:
                seen.add(g)
                guids.append((g, "inline image"))
    return guids


def html_to_text(s):
    if not s:
        return ""
    s = re.sub(r"<img[^>]*attachments/([0-9a-fA-F-]{36})[^>]*>", r"[image \1]", s, flags=re.I)
    s = re.sub(r"<li[^>]*>", "\n- ", s, flags=re.I)
    s = re.sub(r"<br\s*/?>|</(p|div|li|h\d|tr)>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s).replace("\xa0", " ")
    s = re.sub(r"[ \t]+\n", "\n", s)
    return re.sub(r"\n{3,}", "\n\n", s).strip()


def board_link(item, profile_key):
    p = PROFILES[profile_key]
    proj = urllib.parse.quote(p["project"])
    team = urllib.parse.quote(p["team"])
    path = f(item, "System.IterationPath")
    if p["board_sprint"] == "current":
        cur = current_sprint(profile_key)
        path = cur["path"] if cur else path
    path = path.lstrip("\\")
    if not path or "\\" not in path:   # root iteration has no sprint board
        return f"{p['link_host']}/{proj}/_workitems/edit/{item['id']}"
    enc = "/".join(urllib.parse.quote(part, safe="") for part in path.split("\\"))
    return f"{p['link_host']}/{proj}/_sprints/taskboard/{team}/{enc}?workitem={item['id']}"


def page_link(item, profile_key):
    p = PROFILES[profile_key]
    return f"{p['link_host']}/{urllib.parse.quote(p['project'])}/_workitems/edit/{item['id']}"


def row(item):
    return (f"{item['id']:>6}  {f(item, 'System.WorkItemType')[:22]:<22} {f(item, 'System.State')[:13]:<13} "
            f"{who(f(item, 'System.AssignedTo'))[:18]:<18} {f(item, 'System.Title')}")


def die(msg):
    print(f"ado.py: {msg}", file=sys.stderr)
    sys.exit(2)


# ---------------------------------------------------------------- commands

def cmd_profiles(a):
    for k, p in PROFILES.items():
        print(f"{k}: org {ORG}, project {p['project']}, team {p['team']}, dev {p['dev']}, "
              f"QA {p['qa_name']} <{p['qa']}>, board link = {p['board_sprint']} sprint, "
              f"new tasks in {p['task_iteration']} sprint")


def print_table(items, profile_key, links=True):
    for it in items:
        print(row(it))
        if links:
            print(f"        {board_link(it, profile_key)}")


def cmd_sprint(a):
    k = profile_for(explicit=a.profile) or die("no profile: pass --profile clubmatch|inspection-worx|erik")
    p = PROFILES[k]
    cur = current_sprint(k) or die("no current sprint for the team")
    print(f"{p['project']} current sprint: {cur['name']}  ({cur['path']})")
    where = f"[System.IterationPath] = '{cur['path']}'"
    if a.mine:
        where += " AND [System.AssignedTo] = @Me"
    if a.open:
        where += " AND [System.State] NOT IN ('Done','Removed','Closed')"
    if not a.tasks:
        where += " AND [System.WorkItemType] <> 'Task'"
    ids = wiql_ids(p["project"], where)
    items = batch(ids, fields=LIST_FIELDS)
    print(f"{len(ids)} items\n")
    print_table([items[i] for i in ids if i in items], k, links=not a.no_links)


def cmd_query(a):
    k = profile_for(explicit=a.profile) or die("no profile: pass --profile")
    ids = wiql_ids(PROFILES[k]["project"], a.where)
    items = batch(ids, fields=LIST_FIELDS)
    print(f"{len(ids)} items")
    print_table([items[i] for i in ids if i in items], k, links=not a.no_links)


def cmd_links(a):
    items = batch(a.ids, fields=LIST_FIELDS)
    for i in a.ids:
        it = items.get(int(i))
        if not it:
            print(f"{i}: not found or no access")
            continue
        k = profile_for(it, a.profile)
        print(f"[{i}]({board_link(it, k)})  {f(it, 'System.State')}  {f(it, 'System.Title')}")


def cmd_show(a):
    items = batch(a.ids, relations=True)
    missing = [i for i in a.ids if int(i) not in items]
    kids_ids = sorted({c for it in items.values() for c in rel_ids(it, "children") + rel_ids(it, "parent")})
    # Run the follow-up reads side by side: related items, comments, and the current sprint for board links.
    jobs = [("related", None)] if kids_ids else []
    if a.comments or a.images:
        jobs += [("comments", i) for i in items]
    jobs += [("sprint", k) for k in {profile_for(it, a.profile) for it in items.values()} - {None}
             if PROFILES[k]["board_sprint"] == "current"]

    def run(job):
        kind, arg = job
        if kind == "related":
            return batch(kids_ids, fields=LIST_FIELDS)
        if kind == "comments":
            return comments(arg, f(items[arg], "System.TeamProject"))
        return current_sprint(arg)
    results = dict(zip(jobs, pmap(run, jobs)))
    related = results.get(("related", None), {})
    comm = {arg: r for (kind, arg), r in results.items() if kind == "comments"}
    for i in a.ids:
        it = items.get(int(i))
        if not it:
            continue
        k = profile_for(it, a.profile)
        print("=" * 100)
        print(f"{it['id']}  [{f(it, 'System.WorkItemType')}]  {f(it, 'System.State')}  {f(it, 'System.Title')}")
        print(f"  sprint   {f(it, 'System.IterationPath')}   assigned {who(f(it, 'System.AssignedTo')) or '-'}")
        print(f"  board    {board_link(it, k) if k else '-'}")
        print(f"  page     {page_link(it, k) if k else '-'}")
        extra = {n: f(it, n) for n in ("Custom.ExpectedReleaseVersion", "Microsoft.VSTS.Common.Priority",
                                        "Microsoft.VSTS.Common.Severity", "System.Tags") if f(it, n)}
        if extra:
            print("  " + "   ".join(f"{n.split('.')[-1]} {v}" for n, v in extra.items()))
        for pid in rel_ids(it, "parent"):
            par = related.get(pid)
            print(f"  parent   {row(par).strip() if par else pid}")
        kids = [related[c] for c in rel_ids(it, "children") if c in related]
        for c in kids:
            print(f"  child  {row(c)}")
        for label, name in TEXT_FIELDS:
            txt = html_to_text(f(it, name))
            if txt:
                if not a.full and len(txt) > 1500:
                    txt = txt[:1500] + f"\n  ... ({len(txt)} chars, --full for all)"
                print(f"  --- {label}\n" + "\n".join("  " + l for l in txt.splitlines()))
        clist, total = comm.get(it["id"], ([], None))
        if a.comments:
            print(f"  --- Comments ({total})")
            for c in sorted(clist, key=lambda c: c.get("createdDate", "")):
                print(f"  [{c.get('id')}] {c.get('createdDate', '')[:16]} {who(c.get('createdBy'))}:")
                print("\n".join("     " + l for l in html_to_text(c.get("text", "")).splitlines()))
        att = attachments(it, clist)
        if att:
            print(f"  --- Attachments and images ({len(att)})" + ("" if a.comments or a.images else
                                                                     ", comment images not scanned: add --comments"))
            for g, name in att:
                print(f"     {g}  {name}")
        if a.images and att:
            folder = os.path.join(a.images, f"att-{it['id']}")
            os.makedirs(folder, exist_ok=True)

            def dl(g):
                out = os.path.join(folder, f"{g}.png")
                subprocess.run(["az", "devops", "invoke", "--org", ORG, "--area", "wit", "--resource", "attachments",
                                "--route-parameters", f"project={f(it, 'System.TeamProject')}", f"id={g}",
                                "--query-parameters", "download=true", "--api-version", "7.1",
                                "--accept-media-type", "application/octet-stream", "--out-file", out,
                                "--only-show-errors"], capture_output=True)
                return out
            for path in pmap(dl, [g for g, _ in att]):
                print(f"     saved {path}")
    for i in missing:
        print(f"{i}: not found or no access")


# ---------------------------------------------------------------- writes

def update(item_id, state=None, assign=None):
    a = ["boards", "work-item", "update", "--org", ORG, "--id", str(item_id)]
    if state:
        a += ["--state", state]
    if assign:
        a += ["--assigned-to", assign]
    return az(a)


def create_child(profile_key, parent, title, assign, iteration, state=None):
    p = PROFILES[profile_key]
    new = az(["boards", "work-item", "create", "--org", ORG, "--project", p["project"], "--type", "Task",
              "--title", title, "--assigned-to", assign, "--iteration", iteration])
    az(["boards", "work-item", "relation", "add", "--org", ORG, "--id", str(new["id"]),
        "--relation-type", "parent", "--target-id", str(parent)])
    if state and state != f(new, "System.State"):
        update(new["id"], state=state)
    return new["id"]


def readback(ids, profile_key=None):
    items = batch(ids, relations=True)
    print("\nRead back:")
    for i in ids:
        it = items.get(int(i))
        if not it:
            print(f"  {i}: not found")
            continue
        par = rel_ids(it, "parent")
        k = profile_for(it, profile_key)
        print(f"  {row(it)}" + (f"   parent {par[0]}" if par else ""))
        print(f"          {board_link(it, k)}")


def cmd_state(a):
    items = batch(a.ids, fields=LIST_FIELDS)
    plan = []
    for i in a.ids:
        it = items.get(int(i))
        if not it:
            print(f"  {i}: not found, skipped")
            continue
        cur = f(it, "System.State")
        if cur == a.state:
            print(f"  {i}: already {cur}, no change")
        else:
            plan.append(it)
            print(f"  {i}: {cur} -> {a.state}   [{f(it, 'System.WorkItemType')}] {f(it, 'System.Title')}")
    print("Status only: no tasks, comments, assignees or other items change.")
    if not a.apply:
        print("\nDRY RUN. Re-run with --apply once the user has approved exactly this.")
        return
    errs = []
    for it in plan:
        try:
            update(it["id"], state=a.state)
        except AzError as e:
            errs.append((it["id"], str(e).splitlines()[0]))
    for i, e in errs:
        print(f"  FAILED {i}: {e}")
    readback([it["id"] for it in plan], a.profile)


def handoff_plan(items, related, cur_paths, target="In Review"):
    """Return a list of steps: (kind, target, detail dict).

    target "In Review" hands finished work to QA; "Blocked" parks a ticket that waits on an answer.
    Both give the ticket the same work and QA tasks, so the board shows who owns it either way.
    """
    steps, notes = [], []
    for it in items:
        k = profile_for(it)
        if not k:
            notes.append(f"{it['id']}: project {f(it, 'System.TeamProject')} has no profile; nothing planned")
            continue
        p = PROFILES[k]
        typ, state = f(it, "System.WorkItemType"), f(it, "System.State")
        parent = [related[x] for x in rel_ids(it, "parent") if x in related]
        parent_type = f(parent[0], "System.WorkItemType") if parent else ""
        if typ == "Task":
            notes.append(f"{it['id']}: is a Task; hand off its parent instead. Skipped")
            continue
        if state == "Done":
            notes.append(f"{it['id']}: already Done; not moved back. Skipped")
            continue
        blocked_types = p.get("blocked_types", set())
        if target == "Blocked" and typ not in blocked_types:
            notes.append(f"{it['id']}: a {typ} has no Blocked state in {p['project']}; nothing planned, ask the user")
            continue
        task_state = target if target != "Blocked" or "Task" in blocked_types else None
        if task_state is None:
            notes.append(f"{it['id']}: a Task has no Blocked state in {p['project']}; the work task stays as it is "
                         f"(new ones in To Do)")
        if state != target:
            steps.append(("state", it["id"], {"from": state, "to": target, "title": f(it, "System.Title")}))
        if typ in NO_TASK_TYPES or parent_type in NO_TASK_PARENT_TYPES:
            why = typ if typ in NO_TASK_TYPES else f"parent is a {parent_type}"
            notes.append(f"{it['id']}: {why}, so no Fix or QA task (taskboard would hide it)")
            continue
        kids = [related[c] for c in rel_ids(it, "children") if c in related
                and f(related[c], "System.WorkItemType") == "Task"]
        dev_tasks = [c for c in kids if DEV_TASK_RE.match(f(c, "System.Title")) and not QA_TASK_RE.match(f(c, "System.Title"))]
        qa_tasks = [c for c in kids if QA_TASK_RE.match(f(c, "System.Title"))]
        iteration = f(it, "System.IterationPath") if p["task_iteration"] == "parent" else cur_paths.get(k)
        if p.get("tasks_need_sprint") and "\\" not in (iteration or "").lstrip("\\"):
            notes.append(f"{it['id']}: not in a sprint, so no Fix or QA task planned; ask which sprint "
                         f"it belongs in, move it there, then run handoff again")
            continue
        if p.get("tasks_need_sprint") and cur_paths.get(k) and iteration != cur_paths[k]:
            notes.append(f"{it['id']}: its sprint {iteration} is not the current sprint {cur_paths[k]}; "
                         f"ask whether to move it before applying")
        if dev_tasks:
            for t in dev_tasks:
                if f(t, "System.State") in ("Done", "Removed"):
                    notes.append(f"{t['id']}: dev task already {f(t, 'System.State')}; left alone")
                    continue
                assign = p["dev"] if not f(t, "System.AssignedTo") else None
                to = task_state or f(t, "System.State")
                if f(t, "System.State") != to or assign:
                    steps.append(("state", t["id"], {"from": f(t, "System.State"), "to": to,
                                                      "assign": assign, "title": f(t, "System.Title")}))
        else:
            title = "Implement" if typ == "Product Backlog Item" else "Fix"
            steps.append(("create", it["id"], {"title": title, "assign": p["dev"], "iteration": iteration,
                                               "state": task_state}))
        if qa_tasks:
            notes.append(f"{it['id']}: QA task {', '.join(str(q['id']) for q in qa_tasks)} exists; not touched")
        else:
            steps.append(("create", it["id"], {"title": "QA", "assign": p["qa"], "iteration": iteration,
                                               "state": None}))
    return steps, notes


def cmd_handoff(a):
    items = batch(a.ids, relations=True)
    for i in a.ids:
        if int(i) not in items:
            print(f"  {i}: not found, skipped")
    rel = sorted({x for it in items.values() for x in rel_ids(it, "children") + rel_ids(it, "parent")})
    related = batch(rel, fields=LIST_FIELDS) if rel else {}
    keys = {profile_for(it) for it in items.values()} - {None}
    cur_paths = {}
    for k in keys:
        if PROFILES[k]["task_iteration"] == "current" or PROFILES[k].get("tasks_need_sprint"):
            cur = current_sprint(k)
            cur_paths[k] = cur["path"] if cur else None
    ordered = [items[int(i)] for i in a.ids if int(i) in items]
    target = getattr(a, "target", "In Review")
    steps, notes = handoff_plan(ordered, related, cur_paths, target=target)
    print("Hand-off plan:" if target == "In Review" else f"{target} plan:")
    for kind, target, d in steps:
        if kind == "state":
            extra = f", assign {d['assign']}" if d.get("assign") else ""
            print(f"  {target}: {d['from']} -> {d['to']}{extra}   {d['title']}")
        else:
            print(f"  {target}: create child Task \"{d['title']}\" assigned {d['assign']}, "
                  f"sprint {d['iteration']}, state {d['state'] or 'To Do'}")
    for n in notes:
        print(f"  note  {n}")
    if not steps:
        print("  nothing to do")
        return
    if not a.apply:
        print("\nDRY RUN. Show this plan to the user; re-run with --apply once approved.")
        return
    touched, errs = [], []
    for kind, target, d in steps:
        try:
            if kind == "state":
                update(target, state=d["to"], assign=d.get("assign"))
                touched.append(target)
            else:
                if not d["iteration"]:
                    raise AzError("no sprint resolved for the new task")
                k = profile_for(items[target])
                touched.append(create_child(k, target, d["title"], d["assign"], d["iteration"], d["state"]))
        except AzError as e:
            errs.append(f"{kind} {target} {d.get('title', '')}: {str(e).splitlines()[0]}")
            print(f"  FAILED {errs[-1]}  -> stop; read back before retrying, to avoid a duplicate task")
            break
    readback(sorted(set(touched + [int(i) for i in a.ids if int(i) in items])))


def text_to_html(t):
    paras = [p.strip() for p in re.split(r"\n\s*\n", t.strip()) if p.strip()]
    out = []
    for p in paras:
        lines = p.splitlines()
        if all(re.match(r"^\s*(\d+[.)]|[-*])\s+", l) for l in lines):
            tag = "ol" if re.match(r"^\s*\d", lines[0]) else "ul"
            li = "".join(f"<li>{html.escape(re.sub(r'^\s*(\d+[.)]|[-*])\s+', '', l))}</li>" for l in lines)
            out.append(f"<{tag}>{li}</{tag}>")
        else:
            out.append("<div>" + "<br>".join(html.escape(l) for l in lines) + "</div>")
    return "".join(out)


def cmd_comment(a):
    items = batch([a.id], fields=LIST_FIELDS)
    it = items.get(int(a.id)) or die(f"{a.id}: not found or no access")
    with open(a.file) as fh:
        raw = fh.read()
    body = raw if a.file.endswith((".html", ".htm")) else text_to_html(raw)
    k = profile_for(it, a.profile)
    print(f"Target: {a.id} [{f(it, 'System.WorkItemType')}] {f(it, 'System.Title')}")
    print(f"        {board_link(it, k) if k else ''}")
    print("Text as it will read:\n" + "\n".join("  | " + l for l in html_to_text(body).splitlines()))
    checker = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..",
                           "writing-standard", "scripts", "check_writing.py")
    if os.path.exists(checker):
        args = ["python3", checker, "--format", "html"]
        args += ["--product", "veridate"] if k == "inspection-worx" else []
        r = subprocess.run(args + ["-"], input=body, capture_output=True, text=True)
        out = (r.stdout + r.stderr).strip()
        print("\nwriting-standard check:\n" + "\n".join("  " + l for l in out.splitlines()))
        if r.returncode != 0 and a.apply:
            die("HARD findings in the draft: fix them before posting")
    if not a.apply:
        print("\nDRY RUN. Show this exact text to the user; post only after an explicit yes, with --apply.")
        return
    proj = f(it, "System.TeamProject")
    before = {c["id"] for c in comments(a.id, proj)[0]}
    res = invoke("wit", "comments", route={"project": proj, "workItemId": a.id}, method="POST",
                 body={"text": body}, version="7.1-preview")
    after, total = comments(a.id, proj)
    new = [c for c in after if c["id"] not in before]
    ok = any(c["id"] == (res or {}).get("id") for c in new)
    print(f"\nPosted comment {res.get('id') if res else '?'}; read back {'OK' if ok else 'NOT FOUND'} "
          f"({total} comments now). Edit later with: az devops invoke ... --route-parameters commentId=<id> --http-method PATCH")


IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".txt", ".csv", ".log", ".mp4", ".mov"}
MAX_ATTACH_BYTES = 60 * 1024 * 1024


def az_python():
    """The Python that runs the az CLI: the azure-devops extension's SDK only imports there."""
    env = os.environ.get("ADO_AZ_PYTHON")
    if env:
        return env
    import shutil
    exe = shutil.which("az")
    if exe:
        base = os.path.dirname(os.path.dirname(os.path.realpath(exe)))
        for cand in ("libexec/bin/python", "libexec/bin/python3", "bin/python3"):
            p = os.path.join(base, cand)
            if os.path.exists(p):
                return p
    r = subprocess.run(["az", "--version"], capture_output=True, text=True)
    m = re.search(r"Python location '([^']+)'", r.stdout)
    if m:
        return m.group(1)
    die("cannot find the az CLI's Python; set ADO_AZ_PYTHON to it (az --version shows 'Python location')")


def cmd_attach(a):
    items = batch([a.id], relations=True)
    it = items.get(int(a.id)) or die(f"{a.id}: not found or no access")
    k = profile_for(it, a.profile)
    have = {name for _, name in attachments(it) if name != "inline image"}
    print(f"Target: {a.id} [{f(it, 'System.WorkItemType')}] {f(it, 'System.Title')}")
    print(f"        {board_link(it, k) if k else ''}")
    files = []
    for p in a.files:
        if not os.path.isfile(p):
            die(f"{p}: no such file")
        size = os.path.getsize(p)
        if size > MAX_ATTACH_BYTES:
            die(f"{p}: {size} bytes is over the {MAX_ATTACH_BYTES} byte limit")
        name = os.path.basename(p)
        ext = os.path.splitext(name)[1].lower()
        note = "already attached, skipped" if name in have else ("" if ext in IMAGE_EXT else "unusual type")
        print(f"  + {name}  ({size // 1024} KB){'  ' + note if note else ''}")
        files.append(os.path.abspath(p))
    if not a.apply:
        print("\nDRY RUN. Show this to the user; re-run with --apply once approved.")
        return
    helper = os.path.join(os.path.dirname(os.path.realpath(__file__)), "ado_upload.py")
    r = subprocess.run([az_python(), "-I", helper, ORG, f(it, "System.TeamProject"), str(a.id)] + files,
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("upload failed:\n" + (r.stderr or r.stdout).strip()[-1500:])
    res = json.loads(r.stdout.strip().splitlines()[-1])
    after = batch([a.id], relations=True)[int(a.id)]
    now = {name for _, name in attachments(after)}
    for x in res["attached"]:
        print(f"  attached {x['file']}: read back {'OK' if x['file'] in now else 'NOT FOUND'}")
    for name in res["skipped"]:
        print(f"  skipped {name}: already on the ticket")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--profile", choices=list(PROFILES), help="default: the ticket's project, else the folder")
    sub = ap.add_subparsers(dest="cmd", required=True)
    _add = sub.add_parser
    sub.add_parser = lambda name, **kw: _add(name, parents=[common], **kw)

    s = sub.add_parser("sprint"); s.add_argument("--mine", action="store_true")
    s.add_argument("--open", action="store_true", help="hide Done and Removed")
    s.add_argument("--tasks", action="store_true", help="include Tasks")
    s.add_argument("--no-links", action="store_true"); s.set_defaults(fn=cmd_sprint)

    s = sub.add_parser("query"); s.add_argument("where"); s.add_argument("--no-links", action="store_true")
    s.set_defaults(fn=cmd_query)

    s = sub.add_parser("show"); s.add_argument("ids", nargs="+", type=int)
    s.add_argument("--full", action="store_true"); s.add_argument("--comments", action="store_true")
    s.add_argument("--images", metavar="DIR", help="download attachments and inline images here")
    s.set_defaults(fn=cmd_show)

    s = sub.add_parser("links"); s.add_argument("ids", nargs="+", type=int); s.set_defaults(fn=cmd_links)

    s = sub.add_parser("state"); s.add_argument("state"); s.add_argument("ids", nargs="+", type=int)
    s.add_argument("--apply", action="store_true"); s.set_defaults(fn=cmd_state)

    s = sub.add_parser("handoff"); s.add_argument("ids", nargs="+", type=int)
    s.add_argument("--apply", action="store_true"); s.set_defaults(fn=cmd_handoff)

    s = sub.add_parser("block"); s.add_argument("ids", nargs="+", type=int)
    s.add_argument("--apply", action="store_true"); s.set_defaults(fn=cmd_handoff, target="Blocked")

    s = sub.add_parser("comment"); s.add_argument("id", type=int); s.add_argument("--file", required=True)
    s.add_argument("--apply", action="store_true"); s.set_defaults(fn=cmd_comment)

    s = sub.add_parser("attach"); s.add_argument("id", type=int); s.add_argument("files", nargs="+")
    s.add_argument("--apply", action="store_true"); s.set_defaults(fn=cmd_attach)

    s = sub.add_parser("profiles"); s.set_defaults(fn=cmd_profiles)

    a = ap.parse_args()
    try:
        a.fn(a)
    except AzError as e:
        die(str(e))


if __name__ == "__main__":
    main()

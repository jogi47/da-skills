#!/usr/bin/env python3
"""Find the gaps a project change leaves in its supporting layers, for the project-upkeep skill.

Usage:
  upkeep.py delta  <workspace> [--days N]       commits and changed files per repository since the last pass
  upkeep.py gaps   <workspace> [--needs none,db] mechanical gap findings, as JSON
  upkeep.py stage  <workspace> <findings.json> <out folder> [--issues <folder>]
                                                 staging files per backlog prefix, skipping findings already logged
  upkeep.py record <workspace>                   write the head commit per repository as the last pass

The workspace is the folder holding .claude/cli-tools.json. The last pass lives in tmp/skills/project-upkeep/state.json,
because every workspace's git ignores tmp/. Exit 0 on success, 1 when gaps prints findings, 2 on bad usage.
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

STATE = "tmp/skills/project-upkeep/state.json"
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
MANIFEST = ".claude/cli-tools.json"


def git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def load(ws):
    path = Path(ws) / MANIFEST
    if not path.exists():
        raise SystemExit(f"no manifest at {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def repos(ws, manifest):
    """Every git repository the project's layers live in, as paths relative to the workspace."""
    names = ["."]
    for tool in manifest.get("tools", []):
        names.append(tool.get("repo", "."))
    up = manifest.get("upkeep", {})
    names += up.get("repos", [])
    if up.get("agent_dev"):
        names.append(up["agent_dev"].get("repo", "../agent-dev"))
    out = []
    for n in names:
        n = os.path.normpath(n)
        if n not in out and git(Path(ws) / n, "rev-parse", "--git-dir") is not None:
            out.append(n)
    return out


def read_state(ws):
    p = Path(ws) / STATE
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def delta(ws, days):
    manifest = load(ws)
    state = read_state(ws).get("repos", {})
    result = []
    for name in repos(ws, manifest):
        repo = Path(ws) / name
        since = state.get(name)
        if since and git(repo, "cat-file", "-e", since + "^{commit}") is not None:
            rng = [f"{since}..HEAD"]
            basis = f"since {since[:9]}"
        else:
            first = git(repo, "rev-list", "-1", f"--before={days} days ago", "HEAD")
            rng = [f"{first or EMPTY_TREE}..HEAD"] if first else ["HEAD"]
            basis = f"last {days} days (no recorded pass)"
        log = git(repo, "log", "--format=%h %as %s", *rng) or ""
        base = rng[0].split("..")[0] if ".." in rng[0] else EMPTY_TREE
        files = git(repo, "diff", "--name-only", base, "HEAD") or ""
        result.append({
            "name": name,
            "basis": basis,
            "head": git(repo, "rev-parse", "HEAD"),
            "commits": [line for line in log.splitlines() if line],
            "files": sorted(f for f in files.splitlines() if f),
            "dirty": bool(git(repo, "status", "--short")),
        })
    return {"workspace": str(Path(ws).resolve()), "repos": result}


SKILL_REFS = Path(__file__).resolve().parents[2] / "maintain-verification-skill-advanced" / "scripts" / "check-skill-refs.py"
TAIL = 60


def finding(key, area, repo, text, fix, evidence, prefix="TL", sev="Medium"):
    return {"key": key, "prefix": prefix, "sev": sev, "area": area, "repo": repo,
            "finding": text, "fix": fix, "evidence": evidence}


def runner(manifest):
    return next((t for t in manifest.get("tools", []) if t.get("kind") == "runner"), None)


def last_change(path):
    """Unix time of the last commit that touched path, or None when git does not know it."""
    path = Path(path)
    folder = path if path.is_dir() else path.parent
    while not folder.exists() and folder != folder.parent:
        folder = folder.parent
    out = git(folder, "log", "-1", "--format=%ct", "--", str(path.resolve()))
    return int(out) if out else None


def run_command(what, command, cwd):
    try:
        r = subprocess.run(command, shell=True, cwd=cwd, capture_output=True, text=True, timeout=600)
        lines = (r.stdout + r.stderr).strip().splitlines()
        return {"what": what, "command": command, "exit": r.returncode, "output": "\n".join(lines[-TAIL:])}
    except subprocess.TimeoutExpired:
        return {"what": what, "command": command, "exit": None, "output": "timed out after 600 seconds"}


def gap_commands(ws, manifest, allowed):
    reports, unmeasured = [], []
    fmap = manifest.get("suite", {}).get("feature_map", {})
    jobs = []
    if fmap.get("check"):
        jobs.append(("feature map check", fmap["check"], "none", "."))
    for tool in manifest.get("tools", []):
        for g in tool.get("gap_report", []):
            jobs.append((g["what"], g["command"], g.get("needs", "none"), tool.get("run_from", ".")))
    for what, command, needs, run_from in jobs:
        if needs not in allowed:
            unmeasured.append({"what": what, "command": command, "why": f"needs {needs}"})
        elif re.search(r"<[a-z][^>]*>", command):
            unmeasured.append({"what": what, "command": command, "why": "needs a value for a placeholder"})
        else:
            reports.append(run_command(what, command, Path(ws) / run_from))
    return reports, unmeasured


def suite_skill_findings(ws, manifest):
    out = []
    tool_repos = sorted({str((Path(ws) / t.get("repo", ".")).resolve()) for t in manifest.get("tools", [])})
    for slot, rel in manifest.get("suite", {}).get("skills", {}).items():
        folder = Path(ws) / rel
        if not (folder / "SKILL.md").exists():
            out.append(finding(f"suite-skill-missing:{slot}", "verification suite", ".",
                               f"The manifest names `{rel}` as the {slot} skill, but it has no SKILL.md.",
                               f"Create the {slot} skill or point suite.skills.{slot} at the right folder.",
                               f"suite.skills.{slot} in {MANIFEST}"))
            continue
        r = subprocess.run([sys.executable, str(SKILL_REFS), str(folder), str(Path(ws).resolve()), *tool_repos],
                           capture_output=True, text=True)
        for line in r.stdout.splitlines()[1:] if r.returncode == 1 else []:
            where, _, span = line.strip().partition("  ")
            out.append(finding(f"skill-ref:{slot}:{span}", f"{slot} skill", ".",
                               f"The {slot} skill (`{rel}/{where}`) names {span}, which exists in no repository.",
                               "Point the skill at the current path or command, or remove the line.",
                               f"check-skill-refs.py: {where} {span}", sev="Low"))
    return out


def runner_findings(ws, manifest):
    tool = runner(manifest)
    run_skill = manifest.get("suite", {}).get("skills", {}).get("run")
    if not tool or not run_skill:
        return []
    attached = [os.path.normpath(s) for s in tool.get("attached_skills", [])]
    if os.path.normpath(run_skill) in attached:
        return []
    return [finding("runner-missing-run-skill", "agent-test", ".",
                    f"The runner entry `{tool['id']}` in {MANIFEST} does not attach the run skill `{run_skill}`, so a "
                    "tool upkeep pass never checks that the run skill still matches how sessions start.",
                    f"Add `{run_skill}` to the runner's attached_skills.", f"tools[{tool['id']}].attached_skills")]


def agent_test_findings(ws, manifest):
    up = manifest.get("upkeep", {})
    tool = runner(manifest)
    name = up.get("agent_test")
    if not tool or not name:
        return []
    at = Path(ws) / tool.get("repo", "../agent-test")
    profile = at / "skills" / "test-session" / "projects" / f"{name}.md"
    if not profile.exists():
        return [finding(f"agent-test-profile-missing:{name}", "agent-test", "agent-test",
                        f"agent-test has no project profile `skills/test-session/projects/{name}.md`, so a session "
                        "agent has no targets, credential keys or seed profiles for this project.",
                        "Write the profile from agent-test's `projects/_template.md`.", str(profile))]
    profile_time = last_change(profile) or 0
    watched = [t["path"] for t in manifest.get("tools", []) if t.get("kind") == "seed" and t.get("path")]
    watched += [manifest["suite"]["launch"]] if manifest.get("suite", {}).get("launch") else []
    watched += up.get("agent_test_watch", [])
    newer = []
    for rel in watched:
        when = last_change(Path(ws) / rel)
        if when and when > profile_time:
            newer.append(rel)
    if not newer:
        return []
    since = dt.datetime.fromtimestamp(profile_time, dt.timezone.utc).date().isoformat() if profile_time else "never"
    return [finding(f"agent-test-profile-behind:{name}", "agent-test", "agent-test",
                    f"`{', '.join(newer)}` changed after agent-test's `{name}.md` profile was last updated ({since}); "
                    "its seed profiles, roles, targets or services may no longer match.",
                    "Compare the profile with the changed files and update what moved.",
                    f"last change to the profile: {since}")]


def agent_dev_findings(ws, manifest):
    cfg = manifest.get("upkeep", {}).get("agent_dev")
    if not cfg:
        return []
    ad = (Path(ws) / cfg.get("repo", "../agent-dev")).resolve()
    name = cfg["project"]
    path = ad / "projects" / f"{name}.json"
    if not path.exists():
        return [finding(f"agent-dev-profile-missing:{name}", "agent-dev", "agent-dev",
                        f"agent-dev has no project file `projects/{name}.json`, so `dev-run` cannot hand this "
                        "project's work to agent-dev.",
                        "Write the project file from an existing one (repositories, base, workspace skills).", str(path))]
    data = json.loads(path.read_text(encoding="utf-8"))
    out = []
    home = Path.home() / ".claude" / "skills"
    wsk = (ad / data.get("workspace", {}).get("path", str(ws))).resolve() / ".claude" / "skills"
    for skill in data.get("workspace", {}).get("skills", []):
        if not (home / skill).exists() and not (wsk / skill).exists():
            out.append(finding(f"agent-dev-skill-missing:{skill}", "agent-dev", "agent-dev",
                               f"agent-dev's `projects/{name}.json` loads the skill `{skill}`, which is neither a "
                               "global skill nor one of the workspace's.",
                               "Rename it to the skill that replaced it, or remove it from the list.",
                               f"workspace.skills in {path}"))
    for key, repo in data.get("repositories", {}).items():
        checkout = repo.get("checkout")
        if checkout and not (ad / checkout).exists():
            out.append(finding(f"agent-dev-checkout-missing:{key}", "agent-dev", "agent-dev",
                               f"agent-dev's `projects/{name}.json` points repository `{key}` at `{checkout}`, "
                               "which does not exist.", "Point it at the repository's current checkout.",
                               f"repositories.{key}.checkout in {path}"))
    return out


def gaps(ws, allowed):
    manifest = load(ws)
    reports, unmeasured = gap_commands(ws, manifest, allowed)
    findings = {}
    for f in (suite_skill_findings(ws, manifest) + runner_findings(ws, manifest)
              + agent_test_findings(ws, manifest) + agent_dev_findings(ws, manifest)):
        findings.setdefault(f["key"], f)
    findings = list(findings.values())
    return {"workspace": str(Path(ws).resolve()), "findings": findings, "reports": reports, "unmeasured": unmeasured}


COLUMN_FIELDS = {"sev": "sev", "severity": "sev", "area": "area", "repo": "repo", "finding": "finding",
                 "fix wanted": "fix", "fix": "fix"}


def backlogs(folder):
    """Map each backlog's ID prefix to its path, header columns and full text."""
    out = {}
    for p in sorted(Path(folder).glob("*backlog*.md")):
        text = p.read_text(encoding="utf-8")
        header = next((line for line in text.splitlines() if re.match(r"^\|\s*ID\s*\|", line)), None)
        if not header:
            continue
        cols = [c.strip() for c in header.strip().strip("|").split("|")]
        ids = re.findall(r"^\|\s*([A-Z]+)-\d+\s*\|", text, flags=re.M)
        prefix = ids[0] if ids else {"tooling": "TL", "functional": "FN", "ux": "UX", "security": "SEC",
                                     "environment": "ENV", "tech-debt": "TD"}.get(p.name.split("-issues")[0]
                                                                                  .split("-backlog")[0])
        if prefix:
            out[prefix] = {"path": p, "cols": cols, "text": text}
    return out


def cell(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def checked(ws, manifest, repo_label):
    paths = {"workspace": ".", "agent-test": (runner(manifest) or {}).get("repo", "../agent-test"),
             "agent-dev": manifest.get("upkeep", {}).get("agent_dev", {}).get("repo", "../agent-dev")}
    head = git(Path(ws) / paths.get(repo_label, repo_label), "rev-parse", "--short=9", "HEAD") or "unknown"
    return f"{repo_label} `{head}`, {dt.date.today().strftime('%-d %b')}"


def stage(ws, findings_path, out_dir, issues=None):
    manifest = load(ws)
    folder = Path(issues) if issues else Path(ws) / manifest.get("upkeep", {}).get("issues", "docs/issues-info-docs")
    known = backlogs(folder)
    found = json.loads(Path(findings_path).read_text(encoding="utf-8"))["findings"]
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    staged, skipped, missing = {}, [], []
    for f in found:
        source = f"project-upkeep `{f['key']}`"
        target = known.get(f["prefix"])
        if target is None:
            if f["prefix"] not in missing:
                missing.append(f["prefix"])
            continue
        if source in target["text"]:
            skipped.append(f["key"])
            continue
        values = []
        for col in target["cols"]:
            name = col.lower()
            if name == "id":
                values.append("?")
            elif name == "status":
                values.append("Open")
            elif name == "checked":
                values.append(checked(ws, manifest, f["repo"]))
            elif name == "source":
                values.append(f"{source}: {f['evidence']}")
            else:
                values.append(f.get(COLUMN_FIELDS.get(name, ""), ""))
        lower = [c.lower() for c in target["cols"]]
        idx = lower.index("finding")
        if "repo" not in lower and f["repo"] != ".":
            values[idx] = f"({f['repo']}) {values[idx]}"
        if "source" not in lower:
            values[idx] = f"{values[idx]} ({source})"
        staged.setdefault(f["prefix"], []).append("| " + " | ".join(cell(v) for v in values) + " |")
    for prefix, rows in staged.items():
        (out_dir / f"{prefix}.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return {"staged": {p: len(r) for p, r in staged.items()}, "skipped": skipped, "no_backlog": missing,
            "folder": str(folder), "files": sorted(str(out_dir / f"{p}.md") for p in staged)}


def record(ws):
    manifest = load(ws)
    heads = {name: git(Path(ws) / name, "rev-parse", "HEAD") for name in repos(ws, manifest)}
    p = Path(ws) / STATE
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"at": dt.date.today().isoformat(), "repos": heads}, indent=1) + "\n", encoding="utf-8")
    return heads


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("delta")
    s.add_argument("workspace")
    s.add_argument("--days", type=int, default=14)
    s = sub.add_parser("gaps")
    s.add_argument("workspace")
    s.add_argument("--needs", default="none,db")
    s = sub.add_parser("stage")
    s.add_argument("workspace")
    s.add_argument("findings")
    s.add_argument("out")
    s.add_argument("--issues", help="the issue folder to read, when the rows are written in another checkout")
    s = sub.add_parser("record")
    s.add_argument("workspace")
    a = ap.parse_args(argv)
    if a.cmd == "stage":
        print(json.dumps(stage(a.workspace, a.findings, a.out, a.issues), indent=1))
    if a.cmd == "delta":
        print(json.dumps(delta(a.workspace, a.days), indent=1))
    elif a.cmd == "gaps":
        out = gaps(a.workspace, set(a.needs.split(",")))
        print(json.dumps(out, indent=1))
        return 1 if out["findings"] else 0
    elif a.cmd == "record":
        print(json.dumps(record(a.workspace), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

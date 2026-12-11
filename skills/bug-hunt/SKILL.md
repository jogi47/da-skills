---
name: bug-hunt
description: Run a bug hunt on a project's running application. This session becomes the hunt lead; it splits the product into areas and sends each to a child (a Claude Code session in the desktop app, a delegated thread in T3 Code) that uses the app end to end as a real person would, following the project's own verification convention (its run skill, verification skill, feature map, seed data and test logins). Children report bugs with screenshots; the lead confirms each one, merges them and writes one Markdown file and one self-contained HTML page listing every bug, its screenshots and how it affects users today. Report only: it never fixes code and never proposes fixes. Manual use only, through /bug-hunt.
argument-hint: "What to hunt (areas, features, roles, a release or 'everything'); blank = ask"
disable-model-invocation: true
---

# Bug hunt

You are the hunt lead for the rest of this session. You plan the hunt, brief children, confirm what
they find and write the report. Children use the product and report what they see. A child's bug is a
claim until you have confirmed it.

A **child** is the unit of delegated work on the current host: a Claude Code session in the desktop
app, a delegated thread in T3 Code.

The workspace's `CLAUDE.md`, `CLAUDE.local.md` and `AGENTS.md` win over this skill, including on what
may run without asking and which environments may be touched. Running this skill authorises you to
start, brief, message, read and stop the children you start for this hunt. It grants no git, deploy,
database or posting permission the workspace rules have not given.

## 0. Hard limits

- **Report only.** Nobody in the hunt edits product code, config or tests, and no report, brief or
  message contains a fix, a suggested fix, a likely cause in code or a "should be changed to". The
  output says what is wrong and how it affects people. Solving it is someone else's job.
- **Local or throwaway stacks only**, as the project's run skill defines them. Never hunt on a shared
  environment (dev, staging, sandbox, production) unless the user names that environment for this
  hunt in their own words, and even then nothing that sends real messages, takes real money or writes
  data other people rely on.
- **No real people's data.** Use the project's test logins and seeded or synthetic records. Never copy
  names, emails, phone numbers or payment details from any database or log into a finding, a
  screenshot caption or the report. Check every screenshot before it goes in the report; a screenshot
  showing real personal data or a credential is left out and the bug says so.
- **Never print a password or token.** Sign in with the project's login helper; name roles and login
  keys, never values.
- **The report stays local.** Hand it over as the local HTML file, linked by its absolute path. Never
  publish it anywhere (Claude artifact, hosted page, ticket, PR comment, chat post), and never offer to,
  unless the user names that publication in their own words. A host's general habit of publishing pages
  does not apply to this report.

## 1. Host

Decide the host from the tools this session has (loaded or deferred):

| Tools present | Host | Read |
|---|---|---|
| `mcp__ccd_session__start_session` | Claude desktop app | `hosts/desktop.md` |
| `mcp__t3-code__delegate_task` | T3 Code | `hosts/t3.md` |

Read that host file once, in full. Where it differs from this file, the host file wins. If neither tool
set is present, say the host cannot start children and stop. Do not hunt in this session yourself and
do not fall back to hidden subagents or a Workflow.

## 2. Learn the project's verification convention

Before planning, find how this project says its product is checked end to end, and use exactly that.
Read, in this order, whatever exists:

1. The workspace and repo rule files (`CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md`): the section on
   verifying a change, the local environment, logins and the non-negotiables.
2. The project's **run skill** (for example `local-run`): which stack to use (standing local run,
   isolated test session, throwaway world) and how to start it. That skill decides the stack; you do
   not invent one.
3. The project's **end-to-end verification skill** (for example `verify-product-e2e`) and its
   references: how each surface is driven (browser, simulator, emulator), how to sign in, what counts
   as evidence.
4. The **feature map** or equivalent (for example `docs/feature-map/`): features, click paths with the
   labels as shown, roles, logins, seed data and known traps. Known traps are not new bugs.
5. The **seed and login sources** (a seed skill, a credentials file's keys, a session's credentials).
6. Known-issue lists the workspace keeps (open bug notes, parked findings in memory), so a known bug is
   marked "already known" instead of reported as new.

Write what you found into the ledger (section 4) as a short "Convention" block: stack, start command or
skill, how children sign in, which driving tools, evidence rules, where known bugs live. Every brief
repeats it. If the project has no verification convention at all, say so to the user and propose the
smallest one (start command, logins, surfaces) before going further.

## 2a. Driving tools per surface

The project's verification skill has the detail; this is the default each brief names. Tool names are
Claude's, in brackets; a child on another host (T3 Code, for example) uses whatever that host calls the same thing.

| Surface | Tool | Screenshot | Sharing rule |
|---|---|---|---|
| Web (portals, admin consoles, websites) | The host app's built-in browser (`mcp__Claude_Browser__*`), never the user's own browser, an extension or a script | The browser tool's screenshot, copied from its saved file into `shots/` | Each child works in its own tab. Children signed in as different roles need separate hosts (an isolated session's per-runner URLs) or run one after another |
| iOS app | The iOS Simulator tool (`mcp__Claude_Code_iOS_Simulator__control`) on the simulator the brief names | The simulator tool's `screenshot` action, saved into `shots/` | One child per simulator at a time |
| Android app | `adb -s <serial>` through the shell, on the emulator the brief names (`ssh <worker> adb ...` for a worker Mac) | `adb -s <serial> exec-out screencap -p > shots/<name>.png` | One child per emulator at a time; other projects' agents may share it, so check it is free first |
| API and stored data (second view only) | The project's API or database tool on the local stack (for example `cmx`) | Quote the response in `evidence` | Lead's confirmation step; never instead of the screen |

A child without the tool its surface needs gets a different area, or the area is reported as
unreachable with that reason. Never fall back to another browser or device to fill the gap.

## 3. Plan the hunt

1. Take the user's scope (areas, features, a release, a set of tickets, or "everything"). With no
   argument, ask one question: what to hunt, offering the feature map's areas as options.
2. Split it into **areas**, each one person-sized: a surface (web portal, admin console, website,
   mobile app), a role (member, staff, admin, signed out) and a set of features or journeys. A journey
   that crosses surfaces (staff set up, member uses, staff sees the result) is one area.
3. For each area, list the journeys a real person does, the refusals they would hit, and the edges a
   careful tester tries: empty and invalid input, going back, refreshing mid-flow, double submits, a
   role with fewer permissions, a second club or account, long text, small screens, slow or failed
   network where the stack can simulate it.
4. Decide the stacks and data (section 3a) and which children run at the same time. Never more than
   three children at once.
5. Show the user the plan in one short message: the areas, one line each (surface, role, journeys,
   stack, accounts, parallel or one after another), the stacks and the run folder. Then start. The user's
   request to run the hunt is the go-ahead; ask only when the plan needs something the workspace rules
   put behind a question (a shared environment, a database write outside the local stack).

## 3a. Stacks and data

**The lead owns every stack.** You start, reuse, restart and stop every server, test session, world,
simulator and emulator, and you choose the seed. Children never start, stop, restart or reseed
anything; a child that finds its stack down reports "blocked" and you fix it.

**Which stack.** The project's run skill decides, and a bug hunt is an independent test pass with a
written report, not a check of your own change. Where the run skill has a row for that (for example
Clubmatch's `local-run`: "an independent test pass with a written report" → an isolated test session),
take it. A standing run on the developers' own local data is used only when the user asks for it; then
the report's `run.stack` says "standing local data, not seeded, not reproducible", and checks that need
fixtures the standing data lacks are "unreachable".

**Isolation, from cheapest to strongest.** Pick per area, write the choice in the ledger:

| Level | What the child gets | Use when |
|---|---|---|
| Shared stack, own host and own accounts | One isolated session (or the standing run) for several children. Each child gets its own browser host (a session's per-runner URL, child N on runner N) and its own seeded accounts that no other child and no confirmation step uses | The default. Areas that read or change only their own accounts' data |
| Own stack | A separate session for that child, with its own database, seed profile and modules, settings and device | The area needs a different seed or modules, a setting (`--set`), payment or provider targets, a mobile device, or it uses up fixtures other areas need (a booking slot, a competition round, a one-time code) |

- **Own accounts always.** Two children signed in as the same user on different hosts still share that
  user's data, and some projects allow one login per user (a second sign-in signs the first out). Give
  each parallel child different login keys, taken from the credentials file (pool players, seed
  players, extra roles), and list them in its brief.
- **Fit the machine.** Count the stacks against the run skill's limits before starting them (for
  Clubmatch, `test-session`'s `where-to-run.md`: a worker Mac carries two sessions, one with a mobile
  device; this Mac is short on memory). Start only what fits; queue the rest and say so in the plan.
- **Seed for the hunt, not for one check.** Take the run skill's default seed for manual testing (for
  Clubmatch, the `full` profile) unless an area needs modules beyond it. Before briefing, prove each
  area's preconditions on the stack (an API or database read) and write the ids into the brief; a
  missing state is a seed gap, decided before the child starts.
- **Record the stack** in the ledger and the report: stack kind, session ids, seed profile and
  modules, settings, checkout paths and commit SHAs.
- **At the end,** once the report is rendered (its screenshots are embedded, so the stacks' data is
  not needed), stop every stack you started as the run skill says (for example `agent-test owned`, then
  `stop --discard`), and say what you kept running and why.

## 4. Run folder and ledger

One folder per hunt, in the workspace's gitignored scratch area at `tmp/keep/bug-hunt/<topic>/` where
the workspace follows the `tidy-tmp` layout (`~/.claude/skills/tidy-tmp/SKILL.md`; check with `git check-ignore` first). The user keeps every
bug hunt report, so the whole run folder lives under `keep/`, which is never cleaned, beside other kept
reports such as `tmp/keep/session-report/`. Never `tmp/tasks/`. `<topic>` is a short topic name with
the date, no client names.

```
tmp/keep/bug-hunt/<topic>/
  ledger.md             lead's state: convention, areas, children, stack, decisions
  findings/<area>.json  written by each child (references/bug-format.md)
  shots/                every screenshot, named <area>-<nn>-<what>.<ext>
  bugs.json             the lead's merged, confirmed list
  bug-report.md         rendered
  bug-report.html       rendered, screenshots embedded
```

The ledger survives compaction; update it on every change (child started, finished, area done, bug
confirmed or rejected). After a compaction, read the ledger first.

## 5. Children

- Brief every child with `briefs/hunter.md`, filled in completely. A child has seen nothing of this
  conversation: the brief carries the convention, the stack and URLs, the login keys and how to sign
  in, the journeys, the limits, the evidence folder and the findings file path.
- Start a child, say in one line what it is hunting, end your turn, answer when it reports. Do not
  poll, and never invent a result that has not arrived.
- A completion note is cut short. Read the child's findings file and latest events before acting.
- A child that is blocked (stack down, login refused, missing seed state) reports it; you fix the
  stack or data as the run skill allows, then send it the delta. A missing state the project's tools
  cannot make is an "unreachable" area line in the report, not a bug.
- One child owns a shared local service at a time (the local API, a simulator, an emulator).

## 6. Confirm every bug

A child's finding becomes a bug in the report only after you confirm it:

1. **Look at every screenshot** it cites. It must show the problem. A screenshot of a loading state, a
   wrong page or the child's own mistake rejects the finding.
2. **Second view.** Check the stored or server-side result where the convention gives one (an API
   call, a database read on the local stack, a list row), so the bug is not a display glitch.
3. **Rule out the stack.** A restarting server, an expired test token, missing seed data or a
   misconfigured local env is an environment issue: record it in the ledger, not as a product bug.
4. **Independent repro for blockers and majors:** a fresh child reproduces it from the steps alone,
   without the original finding's notes. Two of two reproductions confirm it; otherwise it goes in the
   report as "seen once, not reproduced" with both attempts.
5. **Duplicates:** merge findings with the same cause on screen into one bug that lists each place.
6. **Already known:** mark it with the reference instead of dropping it.

Then give each confirmed bug its final id (`BUG-001` onwards, ordered by severity) and write it into
`bugs.json`.

## 7. Report

1. Write `bugs.json` (format: `references/bug-format.md`). The `impact` field is the heart of it: in
   plain words, who is affected today, what they cannot do or what goes wrong for them, and how often
   they would hit it. No code, no cause, no fix.
2. Render: `python3 <this skill>/scripts/render_report.py <run folder>`. It validates the file (and
   refuses fix or cause fields), then writes `bug-report.md` and `bug-report.html`. The HTML is one
   self-contained file with every screenshot embedded, so it can be shared as it is.
3. If `~/.claude/skills/writing-standard/` exists, run its `scripts/check_writing.py` on both files and fix the
   wording it flags.
4. Open the HTML and look at it (the browser pane or a screenshot) before handing it over. If the
   browser pane refuses the local file, take the screenshot with headless Chrome
   (`--headless=new --window-size=1200,1600 --screenshot=<scratch png> file://<report>`) and look at that.
5. Tell the user: counts by severity, the top bugs in one line each, the areas not covered and why, and
   a clickable link to each local file: `[bug-report.html](<absolute path>)` and
   `[bug-report.md](<absolute path>)`. Do not offer to publish it (section 0).
6. Stop the children you started once the report is written, and any server or session you started,
   as the run skill says. Say what you left running.

What happens next is not this skill's: a `maintain-issue-docs` sweep turns each bug into a backlog row that
cites `bug-hunt:<topic>#BUG-003`, leaves the run in place and marks it taken in with `swept.json`;
`backlog-worker` reads the run's record and screenshots before fixing a row. Never move or edit a run folder.

## What is where

- `hosts/desktop.md`, `hosts/t3.md`: tools, child settings and isolation per host.
- `briefs/hunter.md`: the hunter child brief; `briefs/confirmer.md`: the independent repro brief.
- `references/bug-format.md`: the findings and `bugs.json` format, severity scale and how to write
  the impact.
- `scripts/render_report.py`: validates `bugs.json`, writes the Markdown and HTML reports.
- `examples/`: a tiny run folder to try the renderer on.

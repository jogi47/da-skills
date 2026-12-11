---
name: timesheet-report
disable-model-invocation: true
description: "Write a timesheet entry of what the user worked on for a given date (or several dates), grouped by project, from their Claude Code session history, worded as the user's own work so it can go straight to their employer. Use when the user gives a date and asks for their timesheet, a work report, a standup report, or what they did, for example 'report for 17 Nov', 'timesheet for yesterday', 'what did I do last Friday', 'same report for 5 Nov'."
---

# Timesheet report

The user gives a date. Turn that day's Claude Code history into a timesheet entry they can paste to
their employer: what they worked on, per project, in plain English, as their own work.

The history is the user's messages in `~/.claude/projects/*/*.jsonl`. A script lists them for the
day. The user's messages say what they asked for; the last assistant reply of each session says what
that session ended up doing. Write only what those two show.

## Steps

1. **Resolve the date.** Use today's date from the environment. Accept `17 Nov`, `2026-11-17`,
   `yesterday`, `last Friday` (the most recent past Friday), a range, or several dates. No year means
   the current year. If a weekday and a date disagree ("Thursday 26 Oct" when 26 Oct is a Monday), use
   the date and say so in one line afterwards.
2. **Extract.** Run the script once for all the dates:

   ```
   python3 <this-skill>/scripts/day_activity.py 2026-11-17 [more dates | START..END] [--tz Europe/London]
   ```

   The day is the local calendar day in `--tz` (default `Asia/Kolkata`, the user's working day; use
   another zone only if the user asks for it). It writes a file and prints its path and a one-line summary per
   day. **Read that file with the Read tool**: a busy day is several hundred lines and long command
   output gets cut off. The script reads only the user's own files and needs no network.
3. **Read it for meaning.** Each project has sessions; each session lists timed prompts, then
   `last reply:`.
   - Short prompts ("Yes, apply", "Commit and push") mean nothing alone. Use the nearby long prompts
     and the `last reply:` line. If the meaning is still unclear, describe the work at the level the
     data supports ("Worked on the coach payments page") rather than guess.
   - `[delegated] ...` lines are titles of sub-tasks sent out: they show what the work covered.
     `Background (from the session that started this one) ...` lines are handoff briefs: they hold
     the task description. `[skill] name` shows a routine ran (progress page, handoff, and so on).
   - `[relayed] ...` lines are messages another thread sent into the session, not typed by the user.
     They are context for what the session did. Do not count them as separate work: the thread that
     sent them has its own record.
   - To check one outcome (was a PR merged, was a bug fixed), search that session's file for the
     ticket or PR number: `~/.claude/projects/*/<session id>*.jsonl`. The extract keeps only the
     start of each prompt and reply, so do this for any outcome you would otherwise guess.
   - A session's folder is not always its project. Veridate (Inspection Worx) work opened from the
     ClubMatch folder belongs under Inspection Worx; judge by content. Merge sessions of one project.
     Forked sessions are already collapsed.
   - The `LABELS` table in the script names the projects. A folder it does not know is listed under
     its folder name: give it a proper project name and add a row to `LABELS`.
4. **Write the timesheet** in the format below. Then add the notes for the user (outside the entry).
5. **Several dates:** one entry per date, oldest first. A day with no activity gets one line:
   "No work recorded." Do not pad it.

## Format

```
**Timesheet: Tuesday 17 November 2026**

**ClubMatch**
- Built the family membership partner invite (backend, portal, app) and raised the PRs.
- Fixed the failing CI on backend PR 183 and merged the three review fixes.
- Answered Kevin's question about resending an invite.

**Inspection Worx (Veridate)**
- Fixed tickets 27773 and 27909 for release 1.7.0, merged and deployed to dev.
- Tested the six 1.7.0 tickets on dev as client user and system admin.

**Development tooling and machine upkeep**
- Cleared Docker and Gradle caches to free disk space.
```

- Heading line, then one bold line per project, then bullets. Projects in order of how much work
  they got. Put small or one-off items together under **Other projects**.
- Use `**Development tooling and machine upkeep**` for work on the user's own setup (editor and
  tooling settings, scripts, disk and cache cleanup). Test or build tooling the user maintains for
  the team is named for what it is (**Test tooling**) when it was a large part of the day, and goes
  under Development tooling otherwise. Never title a section "Agent-test" or "agents".
- Length: a busy project gets 3 to 8 bullets; a small one gets 1 or 2. A normal day fits about 40
  lines. One level of sub-bullets at most, only to list parts of one piece of work.

After the entry, outside it, add a short note to the user with only what applies:
- It is today and the day is not over: "Partial day, up to HH:MM."
- A weekday/date mismatch, or an unknown project name that needed a guess.
- The time zone, only when the day's first prompt is before 02:00 or its last after 22:00 on the
  clock used (work near midnight may belong to the next day); otherwise say nothing about it.
- Anything left out because it was not project work (a personal question, a test prompt), in a few words.
- What the history cannot show: calls, meetings, chat and work done in other tools. Offer to add
  those lines if the user tells you what they were.
- That git logs were not cross-checked.

## Wording

The entry is the user's own record of their work, read by their employer. It must read as a person
describing their day, not as a log of a tool.

- **Past tense, verb first, no subject.** "Built...", "Fixed...", "Reviewed...", "Answered...".
  Never "I", "me", "my", "you", "we" or "the user".
- **No AI or tool talk.** Never write Claude, AI, assistant, agent, sub-agent, model, prompt, session,
  thread, skill, orchestrator, coordinator, transcript or token. Work an assistant did for the user is
  the user's work: write "Reviewed the PR", not "Had an agent review the PR". Describe the outcome.
- **Plain English, outcome first.** Say what was delivered, fixed, decided or answered, and where it
  stands. Fold the steps into it: commit, push, "raise the PR" and "update the progress page" are
  parts of one piece of work, not bullets of their own.
- **Claim only what the history shows.** Say "merged", "deployed" or "released" only when a message
  or reply says it happened. Unfinished work is "Started...", "Continued..." or "Planned...". No
  hours or durations unless the user asks; the history does not measure them.
- **Keep the identifiers an employer can follow:** ticket numbers (27932), PR numbers (backend 183),
  release numbers (1.6.0), product and feature names, environment names (dev, staging, prod), first
  names of the colleagues or client contacts the work was with.
- **Leave out:** file paths, branch names, commit hashes, commands and flags, env variable names,
  tool names that only matter to the setup, and anything private: passwords, tokens, keys, emails,
  phone numbers, member or customer details. If a prompt contains a secret, do not repeat it and do
  not mention it. Leave out personal or unrelated chat and throwaway test prompts.
- **Be honest about size.** A day of questions and checks is a day of "Reviewed...", "Investigated...",
  "Answered...". Do not inflate it into building.
- Words to use instead: "test sessions" or "agent runs" become "test runs" or "test environments";
  "subagent review" becomes "review"; "skill" or "prompt" is dropped and the outcome stated.
- UK spelling, no em-dashes, no emoji. If `~/.claude/skills/writing-standard/SKILL.md` exists, read it and
  follow its banned-words list too.

Before and after:

| From the history | Write |
| --- | --- |
| Had a Haiku tester drive the dev portal in the browser pane | Tested the dev portal end to end with the test logins |
| Agent reviewed backend and portal, then re-reviewed after fixes | Reviewed backend and portal changes and re-checked after the fixes |
| Ran the coordinator skill, child sessions built 26993 and 26987 | Built tickets 26993 and 26987 and raised the PRs |
| Trimmed CLAUDE.md, deleted 12 unused skills, synced settings | Cleaned up the development setup: removed unused tooling and tidied project rules |
| Yes, apply. Commit and push. Update the progress page. | (not bullets: part of the piece of work they finish) |

## Limits

- It reads only Claude Code sessions on this machine. Work in other tools, calls, meetings and chat
  is not in the data.
- A prompt is what the user asked for, not proof it worked. The last reply and later prompts
  ("it is merged now") are the evidence; weigh them.
- If the user asks for a cross-check, compare with `git log --since --until --author` in the repos of
  the projects involved, and say what the log adds.

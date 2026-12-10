# Brief for a reading helper

Use when a Build or a large Sweep splits the sources between read-only helpers. Fill the angle brackets, give
each helper its own sources, and keep the rest as written. One helper per group from `scan --group`, merged so
each reads a few megabytes at most.

```markdown
You are reading part of the issue sources for <project> so they can be filed in its known-issues backlogs.
Read only. Never edit a file, run tests, start the app, sign in anywhere, call a network service or write to
a database.

## Your sources
<paths, one per line>

## Code to judge against
Fetched already. Read the base branch, not the checkout, which may sit on a working branch:
<repo>: `git -C <repo> show origin/<base>:<file>`, `git -C <repo> log origin/<base> -S'<snippet>' -- <file>`
<one line per repo, with the commit each base points at>

## For each issue you find
1. Is it already fixed? A merged PR or commit on the base branch that names it, or the cited code now reads
   the way the fix would: drop it, and list it under "Dropped as fixed" with the evidence.
2. Still in the code at the base? Then Status Open, and Checked names the repo and short commit.
3. Cannot be judged from code (a setting, a third-party account, timing, layout only a browser shows)? Status
   Unchecked, and say in Finding what to run or look at.
4. A decision someone owes? Status Blocked, naming who.
Do not check ticket states; list any ticket numbers you see under "Tickets cited".

## Row format
One Markdown table row per issue, ID cell `?`:
| ? | <Sev> | <Area> | <Repo> | <Finding> | <Fix wanted> | <Status> | <Checked> | <Source> |
- Type: put each row under a heading for its type (FN, UX, SEC, ENV, TL, TD). Security wins; otherwise file it
  where the fix lives: what is shown is UX, what is calculated, stored, sent or refused is FN, a setting is ENV,
  our own tools are TL, works-but-should-change is TD.
- Sev: High loses money or work, does what the person did not mean, cannot be undone, or exposes data; Medium
  slows people down or misleads; Low is polish.
- Finding stands alone: role, screen or route, `file:line`, how to see it again. Area in the glossary's words.
- Source never names a `tmp/` path: write the report's kind, topic and date ("bug hunt 1.7.0, 3 Dec").
- Escape a pipe inside a cell as `\|`.
- No member, client or staff names, emails, phone numbers, payment ids, passwords, tokens or keys, even when a
  source holds them.

## Return
1. The rows, under one heading per type.
2. Dropped as fixed: one line each, with the evidence.
3. Tickets cited.
4. Secrets or personal data seen in a source: the path only, never the value.
5. Not read: every source, or part of one, you skipped or only searched, and why.
```

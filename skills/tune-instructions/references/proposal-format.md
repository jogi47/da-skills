# Proposal format

One Markdown file, `proposal.md`, in the working folder. The person reads it once and replies with item numbers.

```markdown
# Instruction tune: <project>, <date>

Root: <path>. History: <n> sessions since <date> (<hosts>; hosts present but not read). Working folder: <path>.
Rule files changed since the last pass: <from --compare, or "first pass">.

Read in full:
- <file>

Skimmed through shared lines and targeted reads:
- <file>

## Budget

| Start folder | Share of sessions | Host | Project lines now | Memory | After the proposal |
| --- | --- | --- | --- | --- | --- |
| . | 98% | Claude Code | 338 | 122 | 255 + 108 |
| tmp/worktrees/*/api (edited, rarely a start folder) | 91 sessions edit here | Claude Code | 0 | 122 | 140 + 108 |
| global file (every project) | | Claude Code | 80 | | 72 |

A folder where agents edit but seldom start gets a row with words in the share column. So does a forbidden start
folder that still has history.

## Decisions for you

- T4: <the question only the person can answer, one line>

## Top three

1. <item id>: <one line on what changes for the agent>

## Items

### T1. <short title> (group <A-H>, see also <groups>, <move | rewrite | delete | add | skill | route>)

- Where: <file and section, as the master path>; <"outside this project" when it touches the global file, memory or
  another repository>
- Evidence: <finding, session ids and dates, counts>
- What goes wrong today: <the agent's mistake or cost, concretely>
- Change: <the exact edit; for a move: the receiving file and whether it is current, the text that moves, the pointer
  line that replaces it>
- Decision: <only when the item waits on the person; otherwise leave the line out>
- Budget: <lines removed from or added to always-loaded text>
- Risk: <what could break, or "none">

Apply order: <item ids in the order they can land, when it differs from the numbering>

## Hand to enforcement

| Id | Rule | Owner skill | Suggested check |
| --- | --- | --- | --- |
| E1 | <rule> | /correct or /tune-permissions | <hook, lint, permission, test> |

## Looked at and left

False findings:
- <finding>: <why it is not a problem>

Already fixed by a later rule:
- <mistake class>: <the rule, the date it landed, no recurrence since>
```

Rules:

- Number items T1, T2 and so on in priority order; enforcement handoffs E1, E2.
- Counts per group use the primary group only; "see also" names groups whose evidence the item also uses, and is left
  out when there are none.
- One item per decision the person might make differently. Group edits that only make sense together.
- Show moved or rewritten text in full when it is under 15 lines; otherwise name the section and its first line.
- "Looked at and left" keeps false findings out of the next pass and shows the audit was complete; keep each entry to
  one line.

Approval replies the skill accepts: "all", "T1 T3 T7", "all except T4", "group A and E". Ask about anything else.

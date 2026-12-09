# ERIK profile

Use this when the ticket, repository or request is ERIK (the Tappable organisation, project ERIK, repository
`erik-platform`). Values and rules here replace the discovery steps in `SKILL.md` for the things they state.
Anything not stated here is still discovered. Checked against the live project on 8 Dec 2026.

## Fixed values

| | |
|---|---|
| Org | `--org https://dev.azure.com/Tappable` (pass it on every command) |
| Project | `--project ERIK` |
| Team | `ERIK Team` |
| Sprints | `ERIK\Sprint 3 (07 Dec-11 Dec)` and so on; one week each. Read the current one, never guess the name. Sprint 4 onwards had no dates in the name on 8 Dec 2026. |
| Ticket link | the sprint taskboard of the item's own sprint: `https://dev.azure.com/Tappable/ERIK/_sprints/taskboard/ERIK%20Team/ERIK/<sprint name, URL-encoded>?workitem=<id>`. Encode the brackets as `%28` and `%29`. An item with no sprint (iteration `ERIK`) gets `https://dev.azure.com/Tappable/ERIK/_workitems/edit/<id>`. `ado.py links` builds both. |
| Repo | Azure DevOps `erik-platform`. Pull requests go through `pnpm pr:create` and `pnpm pr:merge` in the repository, never raw `az repos pr create`: a hook in the repository refuses it. |
| Helper | `scripts/ado.py` (profile `erik`): `sprint`, `show`, `links`, `query`, `state`, `handoff`, `block`, `comment`, `attach`. Its `handoff` applies the rules under "Marking finished work" with Jigar (`jigar@tappable.co.uk`) and Mark Dickens (`mark@tappable.co.uk`), new tasks in the parent's sprint. It plans no tasks for an item that is not in a sprint. |

## How the board is laid out

- One Epic, `V1 - ERIK Launch`, with a Feature per area (`ERIK - Backend`, `ERIK - Web - Audits`, `ERIK - Emails`
  and so on), and Product Backlog Items under the Features.
- Bugs found in reviews are raised as standalone Bugs assigned to Jigar. On 8 Dec 2026, 31 Bugs were in
  Sprint 3 and 38 Bugs and PBIs had no sprint (iteration `ERIK`). Tasks under an item with no sprint never
  reach the taskboard, which is why `handoff` stops there.
- A finished Bug in a sprint carries two child Tasks, as on the Sprint 3 board for Bug 29090: **Fix** (Jigar,
  In Review) and **QA** (Mark Dickens, To Do), with the Bug itself In Review.

## States in this project

Read from the project's own type definitions on 8 Dec 2026.

- Bug: New, Approved, Client reviewed, Committed, In Review, Blocked, Done, Removed, Unable to Replicate.
- Product Backlog Item: New, Approved, Client reviewed, Committed, In Review, Blocked, Done, Removed.
- Story Bug: New, Committed, In Review, Blocked, Done.
- Infrastructure Change: New, Committed, In Progress, Blocked, In Review, Done.
- Client Bug: New, In Progress, Done, Removed. It has no In Review, so `handoff` cannot move one: ask the user.
- Task: To Do, In Progress, Blocked, In Review, Done, Removed.

## Reading

```sh
A=~/.claude/skills/ado-work-items/scripts/ado.py
$A sprint --profile erik --open --tasks          # current sprint, with its Fix and QA tasks
$A show <ids...> --comments                      # type, state, sprint, parent, child tasks, text
$A query "[System.State] = 'In Review'" --profile erik
```

`az` calls reach the network, so they run outside the Claude sandbox. The gotchas in the Clubmatch profile
apply here too (same organisation): comments API version `7.1-preview`, no `az rest`, no WIQL sub-queries,
children from relations. Ticket text and screenshots are client material under NDA: keep downloads in the
session scratchpad or the repository's git-ignored `tmp/`, never in a committed file.

## Marking finished work

Jigar's standing instruction (8 Dec 2026): **every fixed Bug and every built PBI is handed to QA on the
board as part of finishing the work.** An agent that fixes an ERIK ticket does this without being asked
again, once the fix is proved and committed on `jp-dev` (or merged into it from a `claude/*` branch). It
covers only the tickets that task fixed, and only the moves below. A comment, a new Bug or PBI, a sprint
move or any other field change still needs its own yes.

1. **Dry run first.** `$A handoff <ids...>` prints the plan. Read it: if it holds anything beyond the steps
   below, stop and ask.
2. **Check the type.**
   - **Bug** (standalone or under a Feature) and **Infrastructure Change**: parent to In Review, a **Fix**
     task for Jigar set to In Review, a **QA** task for Mark left in To Do.
   - **Product Backlog Item**: the same, with the work task titled **Implement**.
   - **Story Bug**, or any item whose parent is a PBI or Story Bug: the item to In Review and nothing else.
     Tasks under it would make a PBI, Story Bug, Task chain, which the taskboard hides.
   - **Client Bug**: no In Review state; ask the user what to do.
3. **Existing tasks count.** A Fix, Implement, Portal, Mobile, Backend, Frontend or Web task already on the
   ticket is the work task: move it to In Review (and give it to Jigar if unassigned). Any task titled
   "QA ..." is the QA task: never create a second, and never edit, reassign or move Mark's QA task.
4. **New tasks go in the parent's sprint.** An item with no sprint gets its state change but no tasks
   (`handoff` says so): ask the user which sprint it belongs in, move it only on their word, then run `handoff`
   again. When the dry run notes that the item's sprint is not the current one (a PBI left in Sprint 2, say),
   ask whether to move it to the current sprint before applying.
5. **Never set Done.** Done comes after Mark's QA, and Mark moves it.
6. Tasks carry no description, estimate or tags. No "done, what changed" comment goes on the ticket.
7. `$A handoff <ids...> --apply` runs exactly the dry-run plan and reads every touched item back. Report the
   result ticket by ticket, with board links, in the closing message.

"Status only" or "just the state" from the user means `$A state "<state>" <ids...>` and nothing else.

## Where the proof goes

What changed and how it was proved go in the plan's Review section (`docs/implementation-plans/`) and the
pull request, never in a ticket comment. A comment is only for a question that needs Mark's or Jigar's
answer, in the voice `SKILL.md` describes, posted after an explicit yes.

## Creating tickets

Only when the user asks for that specific ticket, with the title, description, type, assignee, sprint and
parent shown first. Review findings have gone in as Bugs assigned to Jigar with no sprint; follow that unless
the user says otherwise.

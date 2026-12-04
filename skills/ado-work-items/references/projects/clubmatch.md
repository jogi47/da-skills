# Clubmatch profile

Use this when the ticket, repository or request is Clubmatch (the Tappable organisation, project
Clubmatch). Values and rules here replace the discovery steps in `SKILL.md` for the things they state.
Anything not stated here is still discovered. Checked against the live project on 19 Nov 2026.

## Fixed values

| | |
|---|---|
| Org | `--org https://dev.azure.com/Tappable` (pass it on every command) |
| Project | `--project Clubmatch` |
| Team | `Clubmatch Team` |
| Current sprint | discover it; V2.3 was `Clubmatch\V2.3` in Nov 2026 |
| Ticket link | the sprint taskboard, see below |
| Helper | `scripts/ado.py` (profile `clubmatch`): `sprint`, `show`, `links`, `state`, `handoff`, `comment`. Its `handoff` applies the rules under "Marking finished work" with Jigar (`jigar@tappable.co.uk`) and Ryan (`ryan@tappable.co.uk`), new tasks in the parent's sprint. |
| Code | GitHub `Clubmatch-LTD/*` repos; PRs are checked with `gh`. ADO repos also exist, so confirm which one a PR is on before using `az repos pr`. |

**Ticket links open the sprint board.** Every ticket number shown to the user is a link to the sprint
taskboard with the item open: `https://dev.azure.com/Tappable/Clubmatch/_sprints/taskboard/Clubmatch%20Team/<iteration path, backslash as slash, URL-encoded>?workitem=<id>`.
Read each item's `System.IterationPath` first; never guess the sprint. An item at the root iteration
`Clubmatch` has no sprint page, so use `https://dev.azure.com/Tappable/Clubmatch/_workitems/edit/<id>`.

## Reading

Run every command below with `--org https://dev.azure.com/Tappable`, outside the Claude sandbox.

Current sprint, then chosen fields of its items (add `AND [System.AssignedTo] = @Me` for your own):

```sh
az boards iteration team list --org https://dev.azure.com/Tappable --project Clubmatch \
  --team "Clubmatch Team" --timeframe current --query '[].{name:name,path:path}' -o json

az boards query --org https://dev.azure.com/Tappable --project Clubmatch --wiql \
  "SELECT [System.Id], [System.Title], [System.State] FROM WorkItems
   WHERE [System.IterationPath] = 'Clubmatch\\V2.3' ORDER BY [System.Id]" \
  --query '[].{id:id, title:fields."System.Title", state:fields."System.State"}' -o json
```

To read type, state, sprint and assignee for a set of ids, select `[System.WorkItemType]`,
`[System.State]`, `[System.IterationPath]` and `[System.AssignedTo]` and filter with
`[System.Id] IN (<ids>)`. One ticket in full, with its parent, children and attachments:

```sh
az boards work-item show --org https://dev.azure.com/Tappable --id <id> --expand relations -o json
# relations: Hierarchy-Reverse = parent, Hierarchy-Forward = children, AttachedFile = attachments
```

Its comments (HTML in `text`; check `totalCount` too):

```sh
az devops invoke --org https://dev.azure.com/Tappable --area wit --resource comments \
  --route-parameters project=Clubmatch workItemId=<id> --api-version 7.1-preview -o json
```

Pull requests are on GitHub: `gh pr view <number> -R Clubmatch-LTD/<repo> --json state,baseRefName,mergedAt`.

## Attachments in a ticket

Screenshots are `AttachedFile` relations (the file name is `attributes.name`, the id is the last part
of the relation `url`), and may also be inline `<img src=".../_apis/wit/attachments/<guid>...">` tags
in a description or comment. Before summarising a ticket, check both. Download each into its own new
folder under the workspace's gitignored `tmp/skills/ado-work-items/` and look at it with the Read tool:

```sh
az devops invoke --org https://dev.azure.com/Tappable --area wit --resource attachments \
  --route-parameters project=Clubmatch id=<guid> --query-parameters download=true \
  --api-version 7.1 --accept-media-type application/octet-stream --out-file tmp/skills/ado-work-items/att-<id>/<guid>.png
```

Download was checked on Clubmatch on 19 Nov 2026. **Upload screenshots with `ado.py attach <id> <files...> --apply`**
(added and checked on 4 Dec 2026: five tickets, 28912 to 28924, read back and byte-identical on download). Never ask the
user to drag files on by hand. `az devops invoke --resource attachments --in-file <png>` does not work ("Unable to decode
file ... with 'utf-8' encoding": `invoke` only sends text), which is why `attach` goes through the extension's SDK instead.
Leave out screenshots of third-party apps or private chats (a WhatsApp group, say) even when the client posted them.
Screenshots may show member data: keep them in `tmp/skills/ado-work-items/`, never in a repo, a plan or a page, and delete
them when done.

## Posting a comment, only when asked

Only for a question, in the voice `SKILL.md` describes ("How ticket text sounds"), after you have shown the exact text for that
ticket and the user has said yes (the workspace rules list posting a comment as ask-every-time).
Write `{"text": "<html>"}` to a scratch file and post it with the same command as Inspection Worx,
`--http-method POST --in-file <file>`, `--route-parameters project=Clubmatch workItemId=<id>` and
`--api-version 7.1-preview`, then read the comments back. This command is checked on Inspection
Worx; it has not been run on Clubmatch yet, so read back every time. The body is HTML: escape `<`
and `>` in the text.

## Gotchas

- `az devops invoke --resource workitems` crashes. Use `az boards query` and `az boards work-item show`.
- A flat WIQL query on `[System.Parent]` fails. Read children from `--expand relations`
  (`System.LinkTypes.Hierarchy-Forward`), and the parent from `Hierarchy-Reverse`.
- The comments API version is `7.1-preview`. `7.1-preview.4` and `7.0-preview.3` fail with "could not
  convert string to float".
- `az rest` and a bearer token from `az account get-access-token` do not work: the Azure CLI login
  is for another tenant. Use `az boards`, `az repos` and `az devops invoke`.
- `az boards query` returns only the fields named in `SELECT`.
- In the Claude sandbox, `az` calls that reach the network must run outside the sandbox.

## States seen in use

These are what existing V2.3 items carry; confirm against the ticket before writing.

- Bug: New, Committed, In Review, Blocked, Done. There is no In Progress; use Committed.
- Story Bug: New, In Review, Done.
- Infrastructure Change: Committed, In Review, Done.
- Product Backlog Item: New, Committed, In Review, Done.
- Task: To Do, In Progress, In Review, Done. There is no "Ready for QA".

## Rules

- **Read-only unless asked**, as in `SKILL.md`. Never create a ticket unless the user asks for that
  specific ticket, and preview title and description first.
- **New tickets from client requests** (decided by Jigar, 4 Dec 2026): the main ticket is assigned to
  Jigar, with two child Tasks in the same sprint, To Do, no description: **Implement** (PBI) or **Fix**
  (Bug) assigned to Jigar, and **QA** assigned to Ryan. A ticket tagged `waiting-client` (open questions
  for the client, not ready to build) is assigned to **Ryan** instead of Jigar; its child tasks stay as
  above. Show the assignee of every item in the preview.
- **No "done, what changed, tested" comments.** A comment is for a question that needs an answer
  (a blocked ticket or an open decision), in the voice `SKILL.md` describes. What changed and how
  it was tested goes on the progress page (`dev-progress-page` skill) and in the pull request.
- **Never touch pipelines** from this skill.

## Where the proof comes from

What was tested, and how, is written on the progress page (`dev-progress-page`) and in the pull request, never in a ticket
comment (see Rules). Its evidence comes from the Clubmatch verification skills: `verify-backend-e2e` for the API and
`verify-product-e2e` for screens, whose per-sub-feature results map to the page's case statuses (`pass`, `partly`, `not`,
`fail`). Ticket states and the Fix, Implement and QA tasks below are bookkeeping: an agent's own verification never replaces
the QA task or a person's QA, and the page says "Not tested" for anything it did not drive.

## Marking finished work, only when asked

"Update the tickets for <ids>" or "mark them for QA" is the ask for that set of tickets. "Status only"
or "just the state" means change the state and nothing else: create no tasks, move no other items.
Never act on a ticket outside the named set.

1. **Read first.** For each ticket read its type, state, parent and child tasks (title, state,
   assignee). A Fix task or a QA task may already exist; never create a second one.
2. **Check the type before anything else.**
   - A **Story Bug gets no Fix or QA task.** Set the Story Bug itself to In Review and stop. It sits
     one level below a PBI, and child tasks under it would make a PBI, Story Bug, Task chain, which the
     sprint taskboard refuses to show. The same goes for any item whose parent is a PBI or Story Bug.
   - **Every other type takes the work and QA tasks below:** Bug, Infrastructure Change, Product
     Backlog Item, and any other type. The work task is titled **Fix** for a Bug or an Infrastructure
     Change, and **Implement** for a PBI. (Decided by Jigar on 19 Nov 2026, replacing an earlier rule
     that gave Infrastructure Changes and PBIs a state change only.)
3. **Parent to In Review.** Done comes only after the merge to dev and QA. A merged ticket stays In
   Review. A step still open outside the code (data to fix on Dev, say) does not stop In Review; it
   goes on the progress page.
4. **Work task.** If a Fix or Implement task already exists (assigned to Jigar), set it to the
   parent's state, In Review and not Done. If none exists, create a child Task titled **Fix** (or
   **Implement** for a PBI), assigned to Jigar, in the parent's sprint, and set it to In Review.
5. **QA task.** Create a child Task titled **QA**, assigned to Ryan, in the parent's sprint, left in
   To Do. Take Ryan's identity from an existing QA task in the sprint; if there is none, ask. Skip it
   when a QA task is already there. **Never edit, reassign or move Ryan's existing QA tasks.**
6. Tasks carry no description, estimate or tags.
7. **Read every touched item back** and report ticket by ticket what changed.

Commands are in `../cli-recipes.md`. A new task starts in To Do; for a Fix or Implement task run the
state update after linking it. Link the parent only for items that may have tasks (never for a Story
Bug).

# Inspection Worx (Veridate) profile

Use this when the ticket, repository or request is Inspection Worx. Values and rules here replace the
discovery steps in `SKILL.md` for the things they state. Anything not stated here is still discovered.
This is the content of the Inspection Worx workspace's own `ado-work-items` skill, kept here so the
same rules serve every workspace.

## Fixed values

| | |
|---|---|
| Org | `--org https://tappable.visualstudio.com` (pass it on every command) |
| Project | `--project "Inspection Worx"` |
| Team | `Inspection Worx Team` |
| Ticket link, in chat | the sprint taskboard with the item open: `https://tappable.visualstudio.com/Inspection%20Worx/_sprints/taskboard/Inspection%20Worx%20Team/Inspection%20Worx/<current sprint name, URL-encoded>?workitem=<id>`. Encode the brackets in the name as `%28` and `%29`, or the link breaks. Never a bare number. Get the name from the current-sprint command under Reading. A ticket outside the sprint still opens; the board behind it is the current one. |
| Ticket link, on a page | `https://tappable.visualstudio.com/Inspection%20Worx/_workitems/edit/<id>`: progress pages and anything readers open outside the board |
| Repos | `inspection-worx-be`, `inspection-worx-fe` (Azure DevOps, so `az repos pr` applies) |
| Helper | `scripts/ado.py` (profile `inspection-worx`): `sprint`, `show`, `links`, `state`, `handoff`, `comment`. Its `handoff` applies the rules under "Marking finished work" with Jigar and Mark, new tasks in the current sprint; existing Fix, Implement, Portal or Mobile tasks count as the dev task, and any task titled "QA ..." counts as the QA task. |

## Gotchas

- `az rest` against Azure DevOps fails ("Identity ... has not been materialized"): the AAD login is the
  Veridate tenant, not the Tappable DevOps identity. Use `az boards`, `az repos` and `az devops invoke`.
- The comments API version is `7.1-preview`; `7.1-preview.4` errors.
- Tickets may be stale: some sprints use a scope document and design images as the work items, with
  tickets only for reporting. Check the sprint's own rules (the workspace doc named below, and the sprint's
  progress page) before planning from one. A ticket's `Custom.ExpectedReleaseVersion` can change between
  versions: read it before putting a ticket in a release section.
- The Veridate workspace keeps its other ticket working agreements (sprint branches, proving a fix, the
  progress page, the deploy update for QA) in `docs/readme-docs/veridate-ticket-workflow.md`. This profile
  holds the ADO side; that doc holds the rest.
- Ticket content is client data. Summarise it; do not paste whole descriptions into repos or plan docs.
  Drafts live in the workspace's gitignored `tmp/`.

## Reading

Current sprint, then its items (add `AND [System.AssignedTo] = @Me` for your own):

```sh
az boards iteration team list --org https://tappable.visualstudio.com --project "Inspection Worx" \
  --team "Inspection Worx Team" --timeframe current --query '[].{name:name,path:path}' -o json

az boards query --org https://tappable.visualstudio.com --project "Inspection Worx" --wiql \
  "SELECT [System.Id], [System.Title], [System.State], [System.AssignedTo] FROM WorkItems
   WHERE [System.IterationPath] = 'Inspection Worx\\<Sprint name>' ORDER BY [System.Id]" \
  --query '[].{id:id, title:fields."System.Title", state:fields."System.State"}' -o json
```

One ticket, everything or chosen fields (`--expand` cannot be combined with `--fields`):

```sh
az boards work-item show --org https://tappable.visualstudio.com --id <id> --expand all -o json
az boards work-item show --org https://tappable.visualstudio.com --id <id> \
  --query '{type:fields."System.WorkItemType", state:fields."System.State", title:fields."System.Title"}'
```

Its comments (HTML in `text` and `renderedText`):

```sh
az devops invoke --org https://tappable.visualstudio.com --area wit --resource comments \
  --route-parameters project="Inspection Worx" workItemId=<id> --api-version 7.1-preview -o json
```

A wiki page by id (drop `includeContent=true` for just the path), and pull requests:

```sh
az devops invoke --org https://tappable.visualstudio.com --area wiki --resource pages \
  --route-parameters project="Inspection Worx" wikiIdentifier=Inspection-Worx.wiki \
  --query-parameters id=<page id> includeContent=true --api-version 7.1 -o json

az repos pr list --org https://tappable.visualstudio.com --project "Inspection Worx" \
  --repository inspection-worx-be --status active \
  --query '[].{id:pullRequestId, title:title, src:sourceRefName, tgt:targetRefName}' -o json
az repos pr show --org https://tappable.visualstudio.com --id <pr id> -o json
```

`az boards work-item show` takes one `--id` per call; run it once per ticket.

Opening a pull request (only when the task's go-ahead covers it). Harness pull request tools that speak
GitHub, such as T3 Code's `pull_request_create`, do not reach Azure DevOps; use `az repos pr create`, with the
description read from a file in `tmp/tasks/<topic>/`. In T3 Code, `link_pull_request` then takes the browser
URL the command's `repository.webUrl` and `pullRequestId` give
(`https://tappable.visualstudio.com/Inspection%20Worx/_git/<repo>/pullrequest/<id>`):

```sh
az repos pr create --org https://tappable.visualstudio.com --project "Inspection Worx" \
  --repository <repo> --source-branch <branch> --target-branch dev --title "<title>" \
  --description "$(cat <body file>)"
```

End the body with `Generated with [Claude Code](https://claude.com/claude-code)`, without the robot emoji:
the writing checker fails on any emoji.

Field names go through `fields."System.X"` in `--query`; custom fields are `fields."Custom.X"`. Run one
`--expand all` first to see what a ticket type actually carries.

## Posting a comment, only when asked, ticket by ticket

1. Check the text against the tone rules, show the final text for that ticket and get a yes.
2. Write `{"text": "<html>"}` to the scratchpad and post it:

   ```sh
   az devops invoke --org https://tappable.visualstudio.com --area wit --resource comments \
     --route-parameters project="Inspection Worx" workItemId=<id> --http-method POST \
     --in-file <scratchpad>/comment-<id>.json --api-version 7.1-preview -o json
   ```

3. Read the comments back to confirm it landed. The body is HTML (`<div>`, `<b>`, `<ol>`, `<ul>`,
   `<code>`, `<a href>`); convert a Markdown draft and escape `<` and `>` in the text.

## Images in a ticket

Screenshots pasted into a description, repro steps or comment are inline
`<img src=".../_apis/wit/attachments/<guid>?fileName=image.png">` tags, not `AttachedFile` relations,
and a description can be nothing but an image. Before summarising a ticket, search every field and
every comment for `_apis/wit/attachments/<guid>`, and check `relations` for `AttachedFile`. Download
each into its own new folder in the scratchpad and look at it with the Read tool:

```sh
az devops invoke --org https://tappable.visualstudio.com --area wit --resource attachments \
  --route-parameters project="Inspection Worx" id=<guid> --query-parameters download=true \
  --api-version 7.1 --accept-media-type application/octet-stream --out-file <scratchpad>/att-<id>/<guid>.png
```

Downloading works; uploading does not (`az devops invoke ... --in-file <image>` fails with "Unable to
decode file ... with 'utf-8' encoding"). If a question needs a screenshot, post the text and tell the
user which file to add by editing the comment. Screenshots are client data: scratchpad only, never a repo.

## Questions on tickets

The reader is Mark or Mike. Write as `SKILL.md` "How ticket text sounds" describes, and also:

- Wording follows `~/.claude/skills/writing-standard/SKILL.md`: UK spelling, no em-dashes, "the mobile app" or "the web
  portal", never "the app" on its own.
- Endpoint paths are fine in a comment; repo file paths, branch names, commit SHAs, secrets and test
  credentials are not.
- Mentions: `<a href="#" data-vss-mention="version:2.0,<identity id>">@<Display Name></a>`, with the
  identity id taken from `System.CreatedBy` or `AssignedTo` on a ticket that person touched. The API
  does not say whether a notification went out, so ask the user to check one ticket after the first post.

## Assigning a new ticket

Decided by Jigar on 4 Dec 2026. A ticket tagged `waiting-client` (open questions for the client, not
ready for development) is assigned to **Mark** (`mark@tappable.co.uk`), not Jigar. Any child tasks keep
the usual owners: Fix or Implement with Jigar, QA with Mark. Show the assignee of every item in the
preview. Clubmatch has the same rule with Ryan in Mark's place.

## Marking finished work, only when asked

When a fix or PBI is built, tested and committed (not yet merged), Jigar hands it to QA like this.
"Update the tickets for <ids>" is the ask for that set; do nothing to a ticket outside it.

1. **Read first.** List each ticket's child tasks (title, state, assignee). The dev task and the QA
   task may already exist; never create a second one.
2. **Check the ticket's type first.** A **Story Bug gets no Fix or QA task**: set the Story Bug itself
   to In Review and stop. Child Tasks under one make a PBI, Story Bug, Task chain, and the sprint
   taskboard hides the ticket. The same goes for any item whose parent is a PBI or Story Bug. Only a
   Bug under a Feature, or with no parent, takes Fix and QA tasks.
3. **Parent (Bug or PBI) to In Review.** Done comes only after the merge to dev and Mark's QA. A ticket
   with a step still open outside the code still goes to In Review; that step goes on the progress page.
4. **Dev task to In Review.** If Mark already made one ("Fix" on a bug, "Implement" on a PBI, "Portal"
   or "Mobile" when the work is split), move it and assign it to Jigar if it has no assignee. If there
   is none, create a child Task titled **Fix**, assigned to Jigar (`jigar@tappable.co.uk`), in the
   current sprint, then set it to In Review.
5. **QA task.** Create a child Task titled **QA**, assigned to Mark Dickens (`mark@tappable.co.uk`), in
   the current sprint, left in **To Do**. Skip it when a QA task is already there (for example Mark's
   "QA - Retest on Dev: ...").
6. Tasks carry no description, estimate or tags. No progress comment goes on the ticket.
7. Read every touched item back and report ticket by ticket.

States in this project: Bug and PBI New, Approved, Client reviewed, Committed, In Review, Blocked, Done,
Removed (Bug also Unable to Replicate); Task To Do, In Progress, Blocked, In Review, Done, Removed.
Commands are in `../cli-recipes.md`.

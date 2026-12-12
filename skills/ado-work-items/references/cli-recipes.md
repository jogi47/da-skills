# Azure DevOps CLI recipes

For Clubmatch, Inspection Worx and ERIK, `scripts/ado.py` already covers sprint lists, reading tickets,
board links, state changes, the QA hand-off and comments. Use the recipes below for what it does not.

## Errors earlier sessions hit, and the fix

Mined from about 4,300 `az` calls in past Clubmatch and Inspection Worx sessions (Dec 2026).

| Error or symptom | Cause | Fix |
|---|---|---|
| `could not convert string to float` | comments API version `7.1-preview.N` or `7.0-preview.N` | `--api-version 7.1-preview` |
| `The requested version ...` on comments | plain `7.1` | `7.1-preview` |
| `Before you can run Azure DevOps commands, you need to run the login command` | no `--org`, and no CLI default | pass `--org https://dev.azure.com/Tappable` on every call |
| `unrecognized arguments: --org https://… --project …` | several flags kept in one string (`O="--org … --project …"`) and passed as `$O`: zsh does not split it, so `az` gets one argument | write the flags out, or use an array: `O=(--org https://dev.azure.com/Tappable --project "Inspection Worx")`, then `az … $O` |
| `The specified iteration path does not exist` | guessed sprint path (`Inspection Worx\Iteration\1.5`) | read it from `az boards iteration team list --timeframe current` |
| `Expecting constant value ... «SELECT»` | WIQL `[System.Parent] IN (SELECT ...)`: no sub-queries | read children from `--expand relations` (or `ado.py show`) |
| `The expand parameter can not be used with the fields parameter` | `--expand` with `--fields` | one or the other; the batch API has the same rule |
| `ERROR: 'type'` traceback | `az devops invoke --resource workitems` | `az boards work-item show`, or `--resource workitemsbatch` (below) |
| `Expecting comparison operator ... «STARTS»` | WIQL has no `STARTS WITH` | `CONTAINS`, then filter |
| `invalid jmespath_type value` | `fields.'System.Title'` with single quotes | `fields."System.Title"` |
| `Unable to decode file ... with 'utf-8' encoding` | uploading an image with `invoke` | `ado.py attach <id> <files...> --apply` (uses the extension's SDK under az's Python) |
| `Identity ... has not been materialized`, or `az rest` 401 | the AAD login is another tenant | use `az boards`, `az repos`, `az devops invoke` only |
| `A description for a pull request must not exceed 4000 characters` | long `az repos pr create --description` | keep the body under 4,000 characters; link the plan or page for the rest |
| Python traceback parsing `show` output (`NoneType`, `KeyError`) | ad-hoc parsers on fields a type does not carry | `ado.py show`, or `.get()` on every field |
| Runs still in progress missing from `az pipelines runs list --top N`, read as "no pipeline started" | the default order puts unfinished runs after finished ones | `--query-order QueueTimeDesc --branch refs/heads/<branch>`, then filter on `sourceVersion` (the commit) |

## Reading a failed CI run on a pull request

```sh
az repos pr policy list --org "<org-url>" --id <pr-id> -o json    # Build policy: context.buildId, error preview
az devops invoke --org "<org-url>" --area build --resource timeline \
  --route-parameters project="<project>" buildId=<build-id> --api-version 7.1 \
  --query "records[?result=='failed'].{name:name,log:log.id,issue:issues[0].message}" -o json
az devops invoke --org "<org-url>" --area build --resource logs \
  --route-parameters project="<project>" buildId=<build-id> logId=<log-id> --api-version 7.1 \
  --accept-media-type text/plain --out-file <scratchpad>/log.txt
grep -nE '\[FAIL\]|Failed!|##\[error\]' <scratchpad>/log.txt
```

A push to the pull request's source branch reruns its CI without a manual queue.

`dev.azure.com/Tappable` and `tappable.visualstudio.com` are the same organisation: either works for
both projects. Ticket links shown to people still follow the profile.

## Many tickets in one call

`az boards work-item show` takes one id per call (about four seconds each). For several, POST the batch
API once (up to 200 ids, across projects):

```sh
az devops invoke --org https://dev.azure.com/Tappable --area wit --resource workitemsbatch \
  --http-method POST --api-version 7.1 --in-file <file.json> --only-show-errors -o json
# file.json: {"ids": [1,2,3], "fields": ["System.Title","System.State"], "errorPolicy": "Omit"}
#        or: {"ids": [1,2,3], "$expand": "Relations", "errorPolicy": "Omit"}   (all fields plus relations)
```

Placeholders below must come from resolved project context. Use installed command help to verify
supported arguments. Do not paste placeholder text as a real identifier. These commands assume an
already authenticated `az` CLI with its Azure DevOps extension.

## Read

```sh
az boards iteration team list --org "<org-url>" --project "<project>" --team "<team>" --timeframe current -o json
az boards work-item show --org "<org-url>" --id <id> --expand all -o json
az boards query --org "<org-url>" --project "<project>" --wiql "<verified-WIQL>" -o json
az repos pr list --org "<org-url>" --project "<project>" --repository "<repository>" --status active -o json
az repos pr show --org "<org-url>" --id <pr-id> -o json
```

Work item fields use `System.*` or project-defined `Custom.*` names. Inspect actual fields before
querying them. Use exact resolved iteration paths, not a hardcoded sprint name. `--expand` and
`--fields` may be mutually exclusive; inspect the installed CLI's help.

Comments via the WIT API:

```sh
az devops invoke --org "<org-url>" --area wit --resource comments --route-parameters project="<project>" workItemId=<id> --api-version 7.1-preview.4 -o json
```

`7.1-preview.4` is the published version, but the Tappable organisation (Clubmatch and Inspection
Worx) rejects it with "could not convert string to float"; use `7.1-preview` there, in the write below
too. Elsewhere inspect an actual version error and supported API metadata rather than assuming. Pass
`--org` and each argument as separate literal arguments (an unquoted shell variable holding several
arguments may not split in zsh). Continue with returned continuation tokens when paged.

Children of an item are read from its relations, not a flat WIQL `[System.Parent]` query:

```sh
az boards work-item show --org "<org-url>" --id <id> --expand relations -o json   # Hierarchy-Forward = children
```

For wiki content, resolve the wiki id and page id/path first, then use the installed wiki commands
or the wiki pages API. Do not assume a wiki's name equals the project name.

## Writes, only for the approved proposal

Write a JSON payload to a private temporary file using a JSON serializer, for example a comment body
with a `text` property. Never interpolate client text into shell source.

```sh
az devops invoke --org "<org-url>" --area wit --resource comments --route-parameters project="<project>" workItemId=<id> --http-method POST --in-file "<comment-json-file>" --api-version "<7.1-preview on Tappable>" -o json
az boards work-item update --org "<org-url>" --id <id> --state "<verified-state>" --assigned-to "<verified-identity>"
az boards work-item create --org "<org-url>" --project "<project>" --type "<verified-type>" --title "<approved-title>" --iteration "<verified-path>" -o json
az boards work-item relation add --org "<org-url>" --id <child-id> --relation-type parent --target-id <parent-id>
```

Undo a wrong parent link (only for a link this session created):

```sh
az boards work-item relation remove --org "<org-url>" --id <child-id> --relation-type parent --target-id <parent-id> --yes
```

Omit unrequested fields. Task creation and parent linking are separate writes; if one fails, report
partial state and inspect before retrying. Confirm attachment support and comment format before
promising inline screenshots; local CLI limitations are not universal service limitations.

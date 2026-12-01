# Manual types and their sections

Every project gets a developer manual and a product manual. For an application, use the "Developer
manual" and "Product manual" lists. For an internal tool, use "Tool developer manual" and "Tool
product manual" instead. Then adapt each list to the project. A section
that would be thin for this project is dropped or merged; a subsystem the list does not name gets a
section of its own. Keep "Start here" first and "Limits and sharp edges" (or "Sharp edges") last in
every type.

Each entry gives the section, what it answers, and where its facts usually come from. The "where"
column is what goes into the section's `manual-sources` list.

## Developer manual (how the code is built)

For engineers about to change the code. Example:
`clubmatch-workspace/docs/manuals/clubmatch-developer-manual.html`.

| Section | Answers | Usual sources |
| --- | --- | --- |
| Start here | The ten facts someone needs before touching anything | entry points, README |
| System map | Which processes, clients and stores exist and how they talk | app bootstrap, docker or deploy config |
| Backend anatomy | Folder layout, request path, how to add a route, auth guards | routes, middleware, plugin registration |
| Data model | Collections or tables by domain, conventions, ids | models or schema folders |
| Money (if any) | Payment rails, invariants, ledger, refund paths | payment services, webhooks |
| State machines | Each entity's states and who moves them | status enums, services that set status |
| Background work | Queues, cron, retries, idempotency | worker and job folders |
| Integrations | Third parties and webhooks | integration clients, webhook handlers |
| Clients | Each front end, what it calls, release cadence | client repos' API layers |
| Environments and delivery | Branches, environments, CI, deploys | CI config, deploy scripts |
| Local development | How to run it, seed it, test it | README, scripts, seed tools |
| Testing | Test layers, what CI runs, how to verify | test config, CI |
| Workflow and safety | How a change is made and the rules that keep it safe | CLAUDE.md, contribution docs |
| Sharp edges | Doc versus code mismatches, known defects, misspellings that matter | everything above |

## Product manual (what the product does)

For support, QA, sales or new staff. Example:
`clubmatch-workspace/docs/manuals/clubmatch-product-manual.html`. Facts come from the UI code and
routes, not from marketing text. Describe what a user sees and does, screen by screen, and name the
role that can do it.

| Section | Answers | Usual sources |
| --- | --- | --- |
| Start here | What the product is, who uses it, the main objects | README, navigation config |
| Roles and access | Who can do what | permission checks, role enums |
| One section per main area | What the user does there, step by step, and the rules that apply | that area's pages and API handlers |
| Notifications | What is sent, when, to whom | notification and email code |
| Settings | What each setting changes | settings pages and the code reading them |
| Limits and sharp edges | What surprises users, known gaps | issues, guards in the code |

## Tool developer manual (how a tool or pipeline is built)

For people who extend or debug an internal tool. Example:
`agent-dev/docs/manuals/agent-dev-developer-manual.html`.

| Section | Answers | Usual sources |
| --- | --- | --- |
| Start here | The ten facts that explain its behaviour | core loop, README |
| System map | Who starts work, who does it, what it touches outside | entry points, orchestration code |
| Words used here | One name per concept, as the code uses it | design doc, types |
| Lifecycle | How a unit of work moves (board, queue, states) | state or queue code |
| One section per step | What each step does, decides and writes | that step's handler |
| Decisions and retries | What is decided by code, limits, what happens at the limit | the state machine |
| After the main output | What happens next and what does not happen automatically | follow-up commands |
| Folders on disk | Where it writes and what each file means | the path layout module |
| Safety | What stops it doing harm | guard, permission or sandbox code |
| Worked example | One real record read end to end | a real run, log or ticket (snapshot: no sources) |
| Everyday commands | The commands people actually use | CLI definitions |
| Limits and sharp edges | Numbers, timeouts, known traps | config defaults, constants |

## Tool product manual (how to use a tool)

For people who run the tool day to day: what to do, what they will see, and what to do when it
stops. Describe behaviour from the outside (commands, dashboard screens, files a person opens), and
link to the developer manual for the why.

| Section | Answers | Usual sources |
| --- | --- | --- |
| Start here | The ten facts a user needs, including the five things you do most | `"summary"` |
| Setup | What to install, log in to and configure before the first use | README, doctor or setup command |
| A first piece of work | One task from start to result, step by step; this is the user guide's worked example | the main commands |
| Screens or views | What each screen or tab shows and each button does | dashboard or UI code |
| Commands | Every command a user runs, with an example and what it prints | CLI definitions |
| Reading the result | What the outputs mean (statuses, reports, pages) and how to act on each | output and status code |
| When something goes wrong | Each attention or failure state and the fix | error and attention code |
| Limits | Numbers and defaults a user notices | config defaults, constants |

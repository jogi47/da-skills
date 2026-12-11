---
name: read-browser-trace
disable-model-invocation: true
description: Read and diagnose a SlideTrace browser recording (session.json, timeline, interactions with locators, console logs, captured Fetch/XHR calls with caller stacks and request ids, screenshots, performance, storage snapshots), whether agent-test's traced browser wrote it (traces/<recording-id>/browser/<component>/) or the Chrome extension did (<session-start>_<session-id>/). Use when such a folder exists and the question is what happened on screen, which click caused a request, why the UI behaved as it did, how to join a request to the backend's log, or whether a fix was live. Picks the project profile (ClubMatch, InspectionWorx, ERIK) from the recording before reading. Not for backend recordings (read-backend-trace) or Flutter app runs (read-mobile-trace).
---

# Read browser trace

Reconstruct the session from timestamps and raw evidence before diagnosing code.

The recorder works on any HTTP(S) page: a local dev server, a staging deployment, a third-party site.
The file shapes below hold for every recording. What a particular app does (structured console rows,
`traceparent`, `X-Request-Id`, test id naming) lives in a project profile, and step 3 checks it
against the recording itself. A convention the site lacks is a property of the site, not a fault in
the recording.

Recorder schema of record: `/Users/jogimac/tappable-repos/agent-test/docs/reference/browser-recording-format.md`.

## 1. Find the project, then load its profile

Read the origin folder names (`<scheme>_<host>_<port>/`) and `session.json`. For an agent-test
recording, the session manifest names the project (`agent-test traces --env <id> --json`).

| Signal in the recording | Profile |
| --- | --- |
| agent-test project `inspectionworx` (component `web`), or `[veridate:…]` console rows | [references/projects/inspection-worx.md](references/projects/inspection-worx.md) |
| agent-test project `clubmatch` (component `portal`) | [references/projects/clubmatch.md](references/projects/clubmatch.md) |
| ERIK web app: `[erik]` console rows, or an origin on a `pnpm ex world web` or dev server port | [references/projects/erik.md](references/projects/erik.md) |

Read only the profile for this recording. A site with no profile is still readable: carry on with
this file, let step 3 decide what the site does, and treat every app-specific absence as unknown.

## 2. Where recordings come from

- **agent-test traced browser.** A session started with `--trace browser` (ClubMatch,
  InspectionWorx and ERIK) records its own Chrome through a CDP bridge into
  `~/.agent-test/environments/env-<id>/traces/<recording-id>/browser/<component>/`. Start with
  `agent-test trace summary --env <id> --json` (failed or error calls with `traceId` and
  `xRequestId`, the slowest calls, console errors), then the root `index.json`, any
  `markers.jsonl` (scenario steps, including each `trace drive` step) and the component's
  `coverage.json` and `index.json`. Only that dedicated Chrome is recorded, not the preview pane or
  other tabs. Evidence is pruned a week after the session ends.
- **The Chrome extension.** A recording made by hand in the person's own Chrome, usually saved under
  `~/Downloads/slidetrace-recordings/<session-start>_<session-id>/`. May hold the person's real
  signed-in state.

## Layout

```
<session>/
  session.json                     session metadata: read first
  timeline/000001_timeline.jsonl   every artifact in one sequence
  interactions/*.jsonl             clicks, typing, navigation, postMessage
  performance/*.jsonl              navigation and resource timing, long tasks, LCP, CLS, heap
  <scheme>_<host>_<port>/          one folder per top-level page origin
    apis/<call>.json               one Fetch/XHR call each
    logs/*_console.jsonl           console output
    logs/objects/                  console objects too large to inline
    screenshots/*.jpg              timer and interaction shots
    images/                        fetched image bodies up to 5 MiB
    storage/initial.json           localStorage and IndexedDB manifest at Start
    storage/indexeddb/             paged, best-effort record chunks
```

agent-test recordings add `coverage.json`, `index.json` and a top-level `screenshots/` folder for
explicit captures.

Grouping is by top-level page origin, not by the API's origin: a call to another host lands in the
page's folder. A navigation to another top-level origin (single sign-on, a payment redirect) makes a
second origin folder in the same session. Read both in timestamp order before concluding a flow was
abandoned.

## Workflow

1. Inventory the folder with `rg --files`. Note every origin folder: the count alone often tells you
   the flow.

2. Read `session.json`. Record start and end times, origin folders and
   `captureConfiguration.redaction.mode`:
   - `dev` (the extension's default): passwords, PINs and secrets read `[REDACTED]`; tokens are
     readable but unusable (`eyJ….eyJ….[SIGNATURE-REDACTED]`, `abcdef…[43 chars]`); URLs and emails
     intact.
   - `strict` (agent-test's default): URLs, codes and tokens are gone too.
   - `off`: only header values are redacted.

   A redacted value is evidence that the value existed, never a bug in the site. Also note
   `counts.screenshotsSkippedUnchanged` (timer shots dropped because the screen did not change),
   `filteredCounts` (hover timings and repeated `postMessage`s dropped at source) and
   `droppedCounts`. Filtered and dropped are different, and neither is a finding about the site.

3. **Profile the recording before interpreting it.** These four commands check what the profile
   says against this recording. Where they disagree, the recording wins; note it so the profile can
   be corrected.

   ```bash
   S=<session>; O=$S/<origin-folder>
   # does the site propagate trace context, and does its backend return a request id?
   jq -s 'map(.correlation) | {records: length,
          withTraceId: map(select(.traceId != null)) | length,
          withRequestId: map(select(.xRequestId != null)) | length}' $O/apis/*.json
   # who calls the API, and can the stacks tell callers apart?
   jq -r '[.initiator.callerFrame.functionName, .initiator.appFrame.functionName,
           .request.method, .request.url] | @tsv' $O/apis/*.json | sort | uniq -c | sort -rn | head
   # does the site write structured console rows, and under which prefix?
   jq -r '.message' $O/logs/*_console.jsonl | grep -oE '^\[[a-z0-9:._-]+\]' | sort | uniq -c | sort -rn
   # how are its controls identified?
   jq -r 'select(.target) | "\(.target.strategy)\t\(.target.brittle)\t\(.target.locator)"' \
     $S/interactions/*.jsonl | sort | uniq -c | sort -rn | head
   ```

   - **`withTraceId` or `withRequestId` at 0** is normal for many apps. Use the join ladder in step 8
     instead of reporting the nulls as a gap.
   - **`callerFrame` is the call site; `appFrame` is usually the shared wrapper.** `callerFrame` skips
     framework plumbing and names such as `apiCall` or a bare `post`. When every request enters
     through one function (`distinctCallerFrames: 1` in the reader tool), the stacks cannot separate
     callers: say so rather than attributing. `asyncStackStatus: "unavailable"` means another
     debugger held the tab and only the synchronous stack exists.
   - **Structured console rows** appear only when the site writes them. No such rows is not evidence
     that nothing happened; some apps write them only from a dev server.
   - **Locators**: `target.locator` is a selector, with `strategy`, `brittle`, `tag`, `role`,
     `accessibleName` and `attributes` beside it. Prefer `strategy: "data-testid"`. A
     `brittle: true` CSS locator (`div > div:nth-of-type(1) > …`) means the control has no test id:
     a testability gap worth reporting, not a defect. When only brittle locators exist, name the
     control by `accessibleName`.

4. Correlate in timestamp order, with `timeline/` as the spine. It carries every artifact with a
   session-wide `sequence`, ISO timestamp, `sessionElapsedMs` and session-relative path.
   - `interactions/*.jsonl`: clicks, typing, drags, forms, focus, scroll, navigation and cross-frame
     `postMessage`. `correlationId` ties pointerdown, click and the interaction screenshot together.
     `valueRedacted: true` with a `valueLength` means typed but not stored (passwords, cards,
     one-time codes, every field inside a payment provider's frame).
   - `postMessage` entries (`eventType: "message"`) are often the only record of a popup, sign-on or
     payment outcome: `origin`, `sameOrigin`, the announced `kind`, top-level key names, booleans and
     numbers. Payload strings are never stored.
   - Screenshots: open the relevant images with the Read tool. Timeline screenshot events carry
     `trigger: "timer"` or `"interaction"` with `interactionType` and the click's `correlationId`.
     The interaction shot is what the click produced about 250 ms later and is never de-duplicated,
     so an unchanged screen after a click is evidence.
   - `apis/*.json`: URL, query, status, timing, selected response fields, `correlation` and
     `initiator`. An omitted body records an `omissionReason` (Chrome discarded it, size limit,
     multipart upload): a capture limit, not an empty response.
   - `logs/*_console.jsonl` and `logs/objects/`: app state and errors, including the structured rows
     step 3 found.
   - `performance/*.jsonl` for slowness, jank or memory. Entries before Start are discarded and
     counted; a rising `droppedCounts.performanceBeforeSessionStart` is a recorder symptom.
   - `storage/` when persistence, undo, sync, offline or stale state matters. A Start-time snapshot,
     paged and best-effort; the manifest reports its own gaps.

5. Use `jq` and targeted `rg`. Inspect keys before values; avoid broad output from large files. The
   reader tool summarises a session and validates schema v2, v1 `.jsonl` and older `.txt`:

   ```bash
   node /Users/jogimac/tappable-repos/agent-test/integrations/tracing/browser/read-recording.mjs <session>
   ```

   It prints `correlation` counts, `distinctCallerFrames`, async-stack availability,
   `redactionMode`, `redactionViolations` (credentials the mode should have hidden: report them),
   dropped and filtered counts, and `--acceptance` gives a pass or fail.

6. Keep facts and inference apart. Tell automatic UI changes from clicks, reloads, navigation and hot
   updates.

7. Check chronology before saying a recording predates code. Compare UTC recording times with
   source, build and runtime times; a source file's modified time does not prove the browser loaded
   that code.

8. **Joining a request to the backend's own record of it.** Take the first rung this recording
   supports and say which one you used. The profile says which rungs the site can reach.
   1. **`correlation.xRequestId`**: the backend's `X-Request-Id`. Exact. Look it up in a backend
      recording (read `~/.claude/skills/read-backend-trace/SKILL.md`) or the backend's own log.
   2. **`correlation.traceId`**: the caller's `traceparent`. Exact against the backend's APM and
      span `traceId`. agent-test's traced browser adds a fresh `traceparent` to every call to the
      session's own services (never to other hosts), so in its recordings this rung is exact on
      every project, even where the backend returns no request id. An extension recording carries
      one only if the site sends it.
   3. **The site's structured console row** carrying a request id, matched to the call by URL,
      method and timestamp first.
   4. **Method, path and time window**, with `initiator.callerFrame` to tell two callers of one
      endpoint apart. Close to unambiguous for one person against a local backend; gets worse with
      concurrent traffic.

   A request id on this side does not prove the backend record exists: check both sides.

9. If code diagnosis is requested, read the implementation only after the recording facts are
   settled. Reproduce the captured data shape in a regression test before changing behaviour.

## Guardrails

- Never expose authorisation headers, tokens, cookies or unrelated personal data. Quote a token's
  prefix or length only; a signature-stripped JWT's claims (role, tenant, expiry) may be cited.
- A recording of a third-party site carries other people's content and possibly the person's own
  signed-in state. Quote only what the diagnosis needs, and never re-post captured content.
- Two calls to the same URL within about 200 ms are a duplicate fetch worth reporting, unless
  `callerFrame` shows two callers with different intent.
- Do not recommend new accounts or data resets without evidence.
- Screenshots with interaction and call timestamps outweigh appearance alone.
- Use video transcription only for real video or audio.
- Stay read-only unless the person asks for a fix. Inspect storage narrowly.
- Recorder limits are documented: omitted bodies, capped chunks, dropped buffer entries, a service
  worker restart losing in-flight correlation. Check the recorder README before reporting an absence
  as an app defect.
- For a broad question (long chronology, several recordings), one subagent may inspect with this
  skill's path, the folder and the exact question; the agent that asked owns the final diagnosis.

## Report

State concisely:

- which app and origins the recording covers, over what window
- what happened and when
- the decisive evidence
- the root cause or narrowest supported hypothesis, naming the control by its locator (test id where
  the site has one) and the request by `xRequestId` or `traceId`, or by method, path and time
- which join rung from step 8 you used
- confidence and any missing evidence
- which expected scenarios the recording did not exercise
- whether code, cached runtime or account data needs action
- the redaction mode, and any `redactionViolations` the reader reported

Use the project's own product words in the report (the profile names them).

## Adding a project

Copy the headings of an existing profile into `references/projects/<project>.md`, fill each from the
app's code and a real recording, add a row to the table in step 1, and keep this file free of
project names.

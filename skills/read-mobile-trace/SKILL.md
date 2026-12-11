---
name: read-mobile-trace
disable-model-invocation: true
description: Read and diagnose a Flutter mobile trace recorded on an Android emulator (per-interaction journey.json, taps with widget attribution, before and after screenshots, dart:io API traffic, Flutter logs, errors, frame timings, lifecycle), written by agent-test's traced mobile component (traces/<recording-id>/mobile/<component>/), or an older runs/<timestamp>/ folder in the same format. Use when such a folder exists and the question is what the person did, why the app behaved that way, which tap caused a request, or how a call joins the backend's log. Picks the project profile (InspectionWorx, ClubMatch; ERIK has no mobile app) from the recording before reading.
---

<!-- writing-ok: journey -->

# Read mobile trace

Reconstruct what the person did, then what the app did in response, before diagnosing code.

The trace is recorded from outside the app, through the Dart VM Service and adb, so the app itself is
not instrumented. Every gap in the recording is named in `coverage.json` rather than left as silence.

The files follow one shared contract whatever the app. What differs per app (its HTTP client, its
logger, whether its backend returns a request id, which platforms the capture can see) lives in a
project profile. Load it before drawing any conclusion.

## 1. Find the project, then load its profile

`session.json` names the app build (target repo, commit, package). For an agent-test recording, the
session manifest names the project (`agent-test traces --env <id> --json`).

| Signal in the recording | Profile |
| --- | --- |
| agent-test project `inspectionworx` (component `mobile`), or the InspectionWorx Flutter app in `session.json` | [references/projects/inspection-worx.md](references/projects/inspection-worx.md) |
| agent-test project `clubmatch` (component `player`) | [references/projects/clubmatch.md](references/projects/clubmatch.md) |
| ERIK (`erik-platform`) | [references/projects/erik.md](references/projects/erik.md): ERIK has no mobile app, so there is nothing to read |

Read only the profile for this recording. An app with no profile is still readable: carry on with
this file, and treat every app-specific absence as unknown.

## 2. Where recordings come from

- **agent-test (current).** A session started with `--trace mobile` (or `backend,mobile`) writes to
  `~/.agent-test/environments/env-<id>/traces/<recording-id>/mobile/<component>/`. Start with
  `agent-test trace summary --env <id> --json` (failed calls with `backendRequestId`, the slowest
  calls, Flutter errors), then the root `index.json`, any `markers.jsonl` (scenario steps, including
  explicit marks around automated taps) and the component folder. Evidence is pruned a week after the
  session ends.
- **A recording from before agent-test** (a `runs/<timestamp>/` folder) follows the same contract
  and is read the same way.

## 3. Read in this order. Do not skip coverage.

1. **`index.json`**: the front door. Says what the run holds, how big, and what to read first.
2. **`coverage.json`**: how much to trust the run. Check in particular:
   - `state`: `complete` or `partial`. This describes the capture, not the app's health. A run
     stopped with Ctrl+C is `complete`; one whose app crashed is `partial`.
   - `interactions.lostContacts`: touch contacts seen but not recorded. Non-zero means the
     interaction list is a lower bound; do not conclude "the person did not tap X".
   - `interactions.geometryAvailable`: false means taps carry coordinates but no widget.
   - `trust.droppedRecords`, `trust.screenshotsSkipped`: buffer and capture losses.
   - `network.omission`: what the network capture cannot see.
   - `navigation.mechanism`: how screen identity was found (a widget-tree snapshot in agent-test).
   - `backendJoin.state`: `exact`, `mixed` or `heuristic`, with `withRequestId` and
     `withoutRequestId` counts. Read it before joining anything (see **Correlating**).
   - `performance.janky` and `jankyRatio`: a judgement about the app, not the capture.
3. **`journey.json`**: the deliverable, one step per interaction. Usually answers the question on its
   own.
4. Only then the raw streams.

## Structure

```
<run>/
  index.json coverage.json journey.json session.json meta.json
  timeline/*.jsonl      every event in one ordered sequence
  apis/*.json           one file per HTTP call, headers and bodies, auth redacted
  screenshots/*.png     named by reason: session-start, before, after, idle, session-end
  logs/ errors/ interactions/ navigation/ performance/ lifecycle/
```

`navigation/` is in agent-test recordings; older runs may not have it.

Each `journey.json` step carries `interactionId`, `at {x,y}`, `screen`, `widget`,
`screenshots.before/after`, `apis[]` (each with `backendRequestId`),
`logs` (`{total, app, system, duplicates}`), `appLogLines`, `systemLogLines`, `errors[]`,
`jankyFrames` and `blindSpot`.

**Read `appLogLines` first.** It is the app's own output, with multi-line events already joined into
one record. `systemLogLines` is Android's own output (`FrameTracker`, `ImeTracker`,
`BufferQueueProducer`), capped at five: useful for device-level problems, rarely for app ones.
Records marked `duplicateOf: "vm-service"` are the same app output arriving a second time through
logcat; they are kept but left out of both lists, and the joined copy is the one to quote.

## Correlating

- **`sequence` is the only total order.** Four transports (VM Service, logcat, getevent, screencap)
  have different latencies, so wall-clock times between streams disagree. Never order events across
  streams by `timestamp`.
- **`interactionId` is the spine.** Every log line, API call and error is attributed to the most
  recent interaction before it. Events before the first interaction are in `journey.startup`.
- **`screen`** is the screen where the interaction happened. A tap that moves to a new screen shows
  the old one; the next interaction shows the new one. That is correct.
- **The backend join.** `journey.steps[].apis[].backendRequestId` holds the backend's own request id
  when the backend returns one in `X-Request-Id` (also in `apis/*.json` as `backendRequestId`, and raw
  in `response.headers["x-request-id"]`). Look it up in a backend recording's `journey.requests[]`
  (`~/.claude/skills/read-backend-trace/SKILL.md`). The profile says whether the backend sends it.
  - `exact`: every call carries it.
  - `mixed`: some do. Say which join each claim rests on; the rest fall back to method, path and time
    window. Reporting a mixed run as exact is the likeliest error here.
  - `heuristic` with calls captured: the backend build did not send the header. `heuristic` with no
    calls: nothing was captured, which says nothing about the backend.
- **`traceId` is always null** and is a different fact from `backendRequestId`: it would mean a
  `traceparent` was injected so the backend's trace carries the mobile step's id. Nothing injects one
  (`backendJoin.traceparentInjected: false`). Never read one field as the other.

## Frame health

`coverage.performance` carries `frames`, `janky` and `jankyRatio`; `journey.frames.worstScreens`
ranks screens. `janky` is the Flutter engine's own verdict on a frame that missed its budget: a fact
about the app.

- Look at `worstScreens`, not the run total. A run is often 15 to 20% janky overall while one screen
  is above 40%, and that screen is the finding.
- Step totals add up to less than `frames.janky`: frames before the first tap belong to no step. The
  difference is start-up jank, not loss.
- `jankyRatio` is null, not 0, when no frames were captured.

## Blind spots

`journey.blindSpots` lists interactions that produced no API call, no log line and no error. This is
usually where the bug is: a tap the app appeared to ignore. Check the before and after screenshots
for those interactions first; if the screen did not change either, the handler never ran. A high
ratio can also mean taps landed on areas that do nothing. Tell the two apart with the screenshots
before claiming a defect.

## Known omissions: absences that are not evidence of absence

`coverage.json` states these per run. Do not diagnose around them without saying so.

- **`adb shell input` taps are invisible.** They go through InputManager and never reach
  `/dev/input`, so a run driven by automation shows no interactions while still showing the API
  calls those taps caused. agent-test runs mark automated steps explicitly; use the markers.
- **Debug and profile builds only.** The VM Service and HTTP profiling do not exist in a release
  build.
- **`dart:io` traffic only.** Traffic from native platform code (native SDKs, a platform HTTP
  client) does not appear. The profile says what the app's HTTP client uses.
- **Widget names are coarse for leaves.** Flutter shortens the render tree's creator chain, so a tap
  often resolves to a framework widget (`Text`, `Padding`, `Material`). `widget.rect` and
  `creatorChain` are the reliable parts; the screen is app code with `file:line`.
- **Android only.** The capture runs on an Android emulator.

## Technique

- Use `jq` and targeted `rg`. Inspect keys before values; `apis/*.json` and the widget fields can be
  large.
- Open screenshots with the Read tool when visible state matters. A before and after pair with the
  API list is stronger evidence than either alone.
- `meta.json.stats` holds counts per collector: use it when a stream looks empty, to tell quiet from
  broken.
- `session.json` says which build this was: target commit, `workingTreeDirty`, environment and
  `--dart-define` values. A dirty working tree means the binary matches no commit.

## Guardrails

- Authorisation headers are redacted at capture as `[redacted N chars]`. Never try to recover a
  token, and do not quote cookies or other credentials.
- Screenshots and response bodies hold real data. Quote only what the diagnosis needs.
- Stay read-only unless a fix is requested.
- Keep fact and inference apart. "No log line" means nothing was captured; check `coverage.json`
  before treating silence as evidence.
- Check chronology before saying a run predates a code change: compare the run's UTC times and
  `session.json` target commit with source and build times.
- For a broad question (many interactions, several runs), one subagent may inspect with this skill's
  path, the run path and the exact question; the agent that asked owns the final diagnosis.

## Report

State concisely:

- what the person did, in order, and what the app did in response
- the decisive evidence, cited by file path
- the root cause, or the narrowest hypothesis the evidence supports
- which backend join each claim rests on (`exact` or heuristic)
- confidence, and which evidence `coverage.json` says is missing or degraded
- which expected paths the run did not exercise
- whether app code, the backend or the trace itself needs action

Use the project's own product words in the report (the profile names them).

## Adding a project

Copy the headings of an existing profile into `references/projects/<project>.md`, fill each from the
app's code and a real recording, add a row to the table in step 1, and keep this file free of project
names.

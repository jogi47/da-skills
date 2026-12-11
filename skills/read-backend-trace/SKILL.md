---
name: read-backend-trace
disable-model-invocation: true
description: Read and diagnose a backend trace recording (per-request journey.json, application.log, OpenTelemetry spans, runtime samples, coverage.json), whether an agent-test session wrote it (traces/<recording-id>/backend/<component>/) or an older standalone tracer run (runs/<timestamp>/). Use when a backend trace folder or an agent-test traced session exists and the question is what the backend did, why a request failed or was slow, or which queries repeat. Picks the project profile (ClubMatch, InspectionWorx, ERIK) from the recording before reading. Not for capturing a trace (test-session), browser recordings (read-browser-trace) or Flutter app runs (read-mobile-trace).
---

<!-- writing-ok: journey -->

# Read backend trace

Reconstruct what each request did, in order, before diagnosing code.

A backend trace is recorded from outside the backend: its stdout plus an OpenTelemetry Collector.
The application logs nothing beyond what it already logs. Every gap in the recording is named in
`coverage.json` rather than left as silence.

The files follow one shared artifact contract whatever the project. What differs per project
(runtime, expected span scopes, whether request ids exist, which keys are always null, how callers
see the request id) lives in a project profile. Load the profile before drawing any conclusion.

## 1. Find the project, then load its profile

The recording says which project it came from. Never assume from the folder name.

```bash
jq '{service, target: .target.key, project: .target.project, command: .target.command,
     repo: .target.repo}' <run>/meta.json
```

For an agent-test recording, the session manifest also names the project
(`agent-test traces --env <id> --json`). `target.command` separates runtimes: `dotnet` is a .NET
target, `node` a Node one. If `meta.json` is missing (it is written near the end, so a hard kill
leaves none), `index.json` `run.target` and `service`, and `coverage.json` `spans.byScope`, answer
the same question.

| Signal in the recording | Profile |
| --- | --- |
| agent-test project `inspectionworx`, or `meta.json` `target.key` `inspectionworx-api` (command `dotnet`) | [references/projects/inspection-worx.md](references/projects/inspection-worx.md) |
| agent-test project `clubmatch`, or `meta.json` `target.key` `clubmatch-api` (command `node`) | [references/projects/clubmatch.md](references/projects/clubmatch.md) |
| ERIK (`erik-platform`, `@erik/api`) | [references/projects/erik.md](references/projects/erik.md): ERIK has no backend tracing yet; the profile says what to read instead |

Read only the profile for this recording. A project with no profile is still readable, because the
contract is the same: carry on with this file, treat every project-specific absence as unknown rather
than a finding, and offer afterwards to add a profile (see **Adding a project**).

## 2. Where recordings come from

- **agent-test (current).** A session started with `--trace backend` writes to
  `~/.agent-test/environments/env-<id>/traces/<recording-id>/`. Start with
  `agent-test trace summary --env <id> --json`: failing and slow requests, slow and repeated
  queries, each with `requestId` and `traceId`. It works while recording and leaves out the
  supervisor's health checks (`healthChecks` says how many). Then open the root `index.json`, any
  `markers.jsonl` (scenario steps marked during the test) and the component folder
  `backend/<component>/`. Final journeys and coverage are written on stop; while recording,
  measurements are pending. Evidence is pruned a week after the session ends.
- **Standalone tracer runs (older).** `<tracer repo>/runs/<ISO-timestamp>/`, written by the tracer
  repos each profile names. Same contract. Their own `diagnose` command is read-only and prints
  coverage, the silence ranking and the repeated-query ranking in one pass.

## 3. Read in this order. Do not skip coverage.

1. **`index.json`**: the front door. `headline` gives the run in one object; `readingOrder` restates
   this list in the run's own words.
2. **`coverage.json`**: how much to trust the run. Read before drawing any conclusion.
   - `state` is `complete` or `partial`, and describes the capture, not the backend's health. A
     backend that aborted on start-up still yields `complete`, because everything it wrote was
     captured; `exitCode` sits beside it so the two are never confused. Ctrl+C, `--duration` and a
     signalled stop are `partial` by design.
   - `logs.partial`: lines that could not be parsed as JSON, kept raw. Some are normal (build output,
     start-up banners). A build failure hides here. On a target that logs unstructured text, most
     records are partial, and that is the contract working.
   - `correlation.traceIdsMissingFromTraces`: logs that name spans the Collector never got. Any
     conclusion that joins the two is incomplete by that much.
   - `correlation.serverTraceIdsMissingFromLogs`: a request served whose log output never arrived.
     Evidence of dropped logs, not dropped spans. On a target whose log lines carry no request id,
     this equals the request count and means only that.
   - `spans.present` against `spans.expected`: "no spans collected" and "spans never attempted" are
     different answers.
   - `spans.byScope`: compare with the profile's expected scopes. A missing scope is an
     instrumentation that did not load.
   - `logging.measured: false` (or `silentRatio: null`) means the silence metric could not be
     computed, not that every request logged.
3. **`journey.json`**: the deliverable, one entry per request. Usually answers the question on its
   own. Carries `summary`, `silenceRanking` and `queryRanking`.
4. Only then `application.log`, `spans.jsonl`, `traces.json`, `runtime.jsonl`.

## Structure

```
<run>/
  index.json coverage.json journey.json meta.json
  capture.json       agent-test only: launch and instrumentation settings
  application.log    JSONL  one record per backend log line
  spans.jsonl        JSONL  one span per line: grep and jq this
  traces.json        JSON   spans as the Collector exported them (authoritative)
  runtime.jsonl      JSONL  periodic process samples
  otel-logs/         the instrumentation's own diagnostics, for a run with no spans
```

`journey.json` and `index.json` are derived from the other files and can be rebuilt (agent-test on
stop; a tracer repo's `finalize` command). If either disagrees with the files it summarises, the
files win.

Each `journey.requests[]` entry: `requestId`, `traceId`, `connectionId`, `method`, `path`,
`statusCode`, `elapsedMs`, `route`, `startedAt`, `endedAt`, `outcome`
(`ok` | `client-error` | `server-error` | `unknown`), `incomplete`, ordered `logs`, `exceptions`,
`spans` as a tree, `spanCount`, `spansExpected`, `queries` and `runtime`.

Each entry also carries `source` (`logs` | `span-only`) and `routed`. A `span-only` entry reached the
server but wrote no log line the tracer could attribute. Two causes, read differently:

- **A few span-only entries among logged ones**: the framework answered before its request logging
  ran, usually a Swagger page or a static file. When no route matched, `routed: false`.
- **Every entry span-only, `requestId: null` throughout**: the target's log lines carry no request
  id, so nothing can be attributed. That is a property of the target (the profile says so), not
  evidence that the requests wrote nothing. Check `coverage.correlation.withRequestId` first.

Unrouted requests are left out of every silence figure; `summary.spanOnly` counts them and
`summary.requests` does not.

## Correlating

- **`requestId` is the spine**, not `traceId`. It is the framework's own per-request id and sits on
  every request-scoped log line, while `traceId` is absent whenever spans were not collected, so
  journeys still work on a logs-only run.
- **`traceId` is the only join** from a log line to its span. Never invent a correlation; every join
  key can be null, and null means the framework gave nothing.
- **Some keys are always null on some targets, by contract.** The profile lists them. A key that is
  always null on that target is never a finding.
- **`runtime.jsonl` has no join keys**: it is sampled externally and joins by `timestamp` only.
  `cpu.percent` is a rate, so it is null on a process's first sample.
- Records with neither key are start-up and shutdown lines; `coverage.correlation.withNeither`
  counts them.
- Where the target logs structurally, `template` and `state` are kept apart from `message`. Group on
  `template` when it is set rather than matching rendered text.

## The silence metric

`journey.summary.silent`, `silentDoingRealWork` and `silentRatio`, ranked in
`journey.silenceRanking`: requests the backend served without writing a log line.

A high ratio is usually not a finding: most business code in these targets logs nothing (the profile
gives the numbers). Use the ranking to spot a request that did a lot of work (high `elapsedMs` or
`spanCount`) and left no account of why.

`silentRatio: null` or `logging.measured: false` means not measured. Report it as unmeasured. Never
round it to 0% or 100%.

## Known omissions: absences that are not evidence of absence

Each capture layer states its limits (the profile names the file). Do not diagnose around these
without saying so.

- **Tracing makes logs easier to read; it does not add log lines.** No outside tool can log a
  decision the code never logged. A sparse `application.log` is an accurate report.
- **Spans need Docker and the instrumentation.** Either missing degrades the run to logs-only rather
  than failing it. `spans.expected` tells you, and `meta.collector.reachable` and
  `meta.instrumentation.usable` say which half was missing. Docker being down also stops the
  target's own database container, so the backend then fails to start for an unrelated reason: two
  failures, one cause.
- **An instrumentation that failed to load looks like silence.** Its spans simply do not appear.
  `spans.byScope` against the profile's list is the only guard.
- **Spans from the end of a run can be lost.** Nothing flushes the span batcher when the target is
  signalled. A run stopped abruptly may be a few spans short at the tail, and nothing says which.
- **Derived files can go stale.** On any disagreement, trust `application.log` and `traces.json`.
- **Queue jobs** do not necessarily carry the originating request's trace context.
- **Local targets only.** The capture refuses anything but a local backend.

## Repeated queries: the N+1 signal

`journey.requests[].queries` is `{ total, distinct, repeated: [{ statement, count }] }`, and
`journey.queryRanking` ranks requests by repetition (`total - distinct`), not by volume.

- Repetition is the defect, volume is not. Twenty distinct queries are twenty things; twenty of the
  same query is usually a lookup inside a loop over rows the caller already had.
- A round trip is counted once. Where two instrumentations both see one call (an ORM over its
  driver), the inner span with the same statement is not counted again. The profile says which pair
  applies and whether that rule has been checked against a real N+1 on that target.
- Statements are grouped byte for byte, literals already stripped. Two that differ only in
  whitespace group apart, on purpose.
- Empty on a logs-only run.

A finding here is a claim about the target backend. Any fix belongs in that backend's repo under its
own plan.

## Runtime per request

`journey.requests[].runtime` is `{samples, cpuPercentPeak, workingSetDeltaBytes}`. `samples: 0` is
the normal answer: sampling every 2 seconds against requests of 1 to 300 ms leaves most requests with
no sample. Nothing is interpolated, so null means not measured, never zero. Re-run with a lower
`--sample-interval` to measure one. Heap, garbage collection and event-loop figures cannot be seen
from outside the process; their absence is never a finding.

## Joining to a caller's recording

Take the first rung the evidence supports and say which one you used:

1. **The backend's own request id, returned to the caller.** The profile says whether the target
   returns one, in which header and in what format, and where each kind of caller keeps it (browser
   recording, mobile run, CLI output). An exact join into `journey.requests[]`.
2. **A `traceId` the caller propagated.** Exact against span `traceId`. None of the current targets
   receive one from their callers; the profile says if that changes.
3. **Method, path and time window.** Close to unambiguous for one developer against a local backend;
   gets worse with concurrent traffic. The only rung where the target returns no request id.

A request id on the caller's side does not prove a matching backend record exists: check both sides.
For any claim about what the backend did, cite this run's own `requestId`.

## Technique

- **Grep `spans.jsonl`, not `traces.json`.** One span per line with `traceId`, `spanId`,
  `parentSpanId`, `scope`, `name`, `startedAt`, `endedAt`, `durationMs`, `dbStatement`,
  `httpMethod`, `httpPath`, `httpRoute` and `httpStatusCode` flat on it. It is absent (not empty) on
  a logs-only run.

  ```bash
  jq -r 'select(.dbStatement) | "\(.durationMs)ms \(.scope) \(.dbStatement)"' <run>/spans.jsonl
  ```

- **`raw` is present only on `partial` records** from `schemaVersion` 2 onwards. Older runs
  (`schemaVersion: 1`) carry `raw` on every record. Check the version first.
- Filter `application.log` by `level` first; `Error` and `Critical` records carry `exception` with a
  stack trace that usually names the failing file and line. On a target with no structured levels,
  read it as a stream: `jq -r '"\(.timestamp) [\(.stream)] \(.message)"' <run>/application.log`.
- `meta.json` records the target path, commit, branch, environment overlay, exit code and
  `endReason`. A dirty working tree (`target.repo.dirty`) means the binary matches no commit: check
  it before saying a run predates or postdates a change. Without `meta.json`, `coverage.endReason`
  and `coverage.exitCode` are both null, which means the run never finished, not that it exited
  cleanly.
- `outcome: "server-error"` with a non-empty `exceptions` array is the fastest path to a 5xx.

## Guardrails

- Recordings hold real data: database statements (literals redacted by default under agent-test,
  real values in older standalone runs) and, on some targets, request and response bodies. Quote only
  what the diagnosis needs. Never paste bodies, statements, tokens or cookies into a doc or chat.
- Never commit a recording. `runs/` is git-ignored in every tracer repo; agent-test keeps its
  evidence outside any repo.
- Stay read-only unless a fix is requested.
- Keep fact and inference apart. "No log line" means nothing was captured, which is usually not the
  same as nothing having happened.
- A 500 may come from seeded or drifted data rather than code. Read the exception before calling it
  a defect.
- For a broad question (many requests, several runs), one subagent may inspect with this skill's
  path, the run path and the exact question; the agent that asked owns the final diagnosis.

## Report

State concisely:

- which project and capture layer the run came from, and the target's commit
- what the backend did, per request, in order
- the decisive evidence, cited by file path and `requestId` (or `traceId` where the run has no
  request ids)
- the root cause, or the narrowest hypothesis the evidence supports
- confidence, and which evidence `coverage.json` says is missing or degraded
- which join rung you used to reach a caller's recording
- which expected paths the run did not exercise
- whether the backend code, the caller, the data or the trace itself needs action

Use the project's own product words in the report (the profile names them).

## Adding a project

Copy the headings of an existing profile into `references/projects/<project>.md`, fill each from the
target's code and a real recording, add a row to the table in step 1, and keep this file free of
project names.

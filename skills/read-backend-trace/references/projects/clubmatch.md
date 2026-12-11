# ClubMatch backend profile

Product words for the report: "admin console" for platform staff, "portal" for club staff and members,
never "admin portal".

## Identify

- agent-test project `clubmatch`; component folder `backend/api/`.
- `meta.json`: `target.key` `clubmatch-api`, `target.command` `node`.

## Runtime and expected span scopes

Node 18 or later, Fastify, MongoDB through Mongoose, Redis through ioredis, BullMQ queues.

Expected scopes in `coverage.spans.byScope`: `@opentelemetry/instrumentation-http`, `-fastify`,
`-mongodb`, `-mongoose`, `-ioredis`, `-redis`, and `-aws-sdk` where the backend touches AWS. The
11 December 2026 recording had all of them except `-redis`.

## Logging

Fastify runs with `logger: false`, and the backend logs through `console.*`. agent-test's preload
replaces `console.*` with a JSON writer that adds the active span's `traceId` and Fastify's request id
(`req-1`, `req-2`, ...) to each line written during a request. On the 11 December 2026 recording:

- 29 of 34 `application.log` records parsed; the 5 `partial` ones were start-up output;
- each request wrote a JSON `request` line (`type`, `dTime`, `sReqId`), kept as the record's `message`;
- every journey entry had `source: logs` and `logging.measured: true`, with `silent: 0`.

Older recordings (before the preload carried the request id) have `requestId: null` on every line,
every journey entry `span-only` and `logging.measured: false`: report silence there as unmeasured.

## Keys that are always null

`connectionId` (Fastify has no connection-scoped id), `eventId` and `template` (ASP.NET ideas with no
Node equivalent). The keys exist because the contract requires them. Never a finding.

## Request ids and joins

The backend does not return `X-Request-Id`.

- **Browser, agent-test recording:** exact. The traced browser sends a fresh `traceparent` on each
  call to the API, which the backend's OpenTelemetry adopts, so the browser record's
  `correlation.traceId` is the journey entry's `traceId` (rung 2). On the 11 December 2026 recording
  all 6 portal calls to the API joined this way.
- **Browser, Chrome extension recording, and mobile:** nothing carries the trace id across, so joins
  are heuristic: method, path and time window. Say so in the report.

## Repeated queries

Mongoose over the MongoDB driver: the inner driver span with the same statement should not be counted
twice, but this has not been checked against a real N+1 on this target. If counts look doubled, check
here first.

Redis commands are round trips too and appear in the counts. Repeated cache `get`s on one request are
worth noting; say which store they hit.

## Queues

BullMQ jobs do not necessarily carry the originating request's trace context.

## Known gaps on this target

- `console.trace`, `console.dir` and `console.table` are not rewritten by the preload, and output
  written straight to `process.stdout` or `process.stderr` (Node's own warnings, some dependencies)
  bypasses it. Both arrive as `partial` records with their raw text.
- `requestId` comes from Fastify's request hook. If it is ever null on request lines, `traceId`
  still carries the join; never guess a request id.
- Much of the unauthenticated surface rejects at schema validation before any handler runs, so a
  run driven only by malformed requests can have no request-scoped lines at all.
- Statements: agent-test records MongoDB statements redacted (the MongoDB instrumentation's `enhancedDatabaseReporting` is off).
  Redis statements arrive masked by the instrumentation itself, for example `get user-login:?.?`.

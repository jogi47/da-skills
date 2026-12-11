<!-- writing-ok: journey, silent -->

# ERIK backend profile

Product words for the report: use the domain terms in the repo's `GLOSSARY.md`.

## Identify

Repo `erik-platform`, API package `@erik/api`. NestJS 12 on Fastify 5, both pure ESM, Node 24. PostgreSQL through
Drizzle over `pg`, files in S3-compatible storage through the AWS SDK, background jobs through pg-boss inside the API
process (`RUN_WORKER_IN_API=1` in sessions).

agent-test project `erik`, backend component `api` (`--trace backend`). `meta.json` has `service` `erik-api` and
`target.key` `erik`.

## Expected span scopes

`coverage.spans.byScope` on a real recording (11 December 2026):

- `@opentelemetry/instrumentation-http`: one server span per request, plus outbound calls.
- `@opentelemetry/instrumentation-pg`: every database round trip, statements redacted. pg-boss polls the database,
  so expect many `pg` spans outside any request.
- `@opentelemetry/instrumentation-aws-sdk`: storage calls (bucket set-up at start, uploads, signed links).

Never expected: `-fastify` and `-nestjs-core`. NestJS 12 is newer than the NestJS instrumentation supports, and the
Fastify instrumentation cannot patch Fastify when it is imported from ESM. Their absence is a property of the target,
not a failed load. Server spans therefore carry no `http.route`, and there are no spans for guards, interceptors or
handlers: a request's span tree is the HTTP span with its `pg` and `aws-sdk` children.

## Logging

The API logs through pino, one JSON line per record. agent-test sets `LOG_FORMAT=json` in a traced session, because
the development default is pino-pretty. The capture reads `msg`, `time`, the level label, `err.stack` (into
`exception`), `requestId` and pino's injected `trace_id` and `span_id`. Everything else on the line (`service`,
`env`, `version`, `userId`, `schoolId`, `auditId`, `role`, `errorCode`, `method`, `route`, `path`, `status`, `ms`)
is in `state`.

- **Every line written during a request** carries `requestId` and `traceId`. Expect `logging.measured: true`.
- **One `request` line per request**, written on response: `method`, `route`, `path` (no query string), `status`,
  `ms`. Level `error` for 5xx, `info` otherwise; the health paths at `debug`. The journey takes the route, status and
  time from this line when no span supplies them, so `journey.requests[].route` is the API route
  (`/api/admin/schools/:schoolId`).
- **`errorCode`** on the `request` line names an expected refusal, such as `audit_locked`. An unexpected error is a
  separate `Unhandled error` line at `error` with its stack, and `errorCode: internal_error` on the `request` line.
- **Start-up**: NestJS's module and route lines are written at `debug`, so most start-up output is the shared
  package's build (`tsup`), kept as `partial` records. That is normal.
- **Silence**: ERIK writes at least the `request` line for every request, so `silent` is 0 on a normal run. A silent
  request means its logging hook did not run: read its span for how it ended.

## Keys that are always null

`connectionId`, `eventId` and `template` (no Node equivalent), and `parentSpanId` on log records. Never a finding.

## Request ids and joins

- The API sets `x-request-id` on every response: the caller's own `X-Request-Id` if it matches
  `^[A-Za-z0-9._-]{8,64}$`, otherwise 12 random hex characters (`apps/api/src/logging/http-logging.ts`). The same id
  is `requestId` on every log line of that request and in `journey.requests[]`.
- agent-test's traced browser sends a fresh `traceparent` on each call to the API, and the API's OpenTelemetry adopts
  it, so a browser record's `correlation.traceId` is the backend's `traceId` too. Both rungs are exact; cite
  `requestId` (rung 1). On the 11 December recording all 20 browser calls joined on both.
- A `pnpm ex` world has no trace recording. `pnpm ex call` prints each call's request id; find its lines with
  `pnpm ex world logs`, filtered with `jq 'select(.requestId == "<id>")'`.
- On the AWS development copy, the CloudWatch saved query `one-request` finds one request's lines
  (`docs/readme-docs/logging.md`, section 10). The web app's production build reports its own failed calls through
  `POST /api/client-logs`, which logs them with the failed call's `requestId`.

## Repeated queries

Drizzle over `pg`: one `pg` span per round trip and no ORM span above it, so nothing is counted twice. A Drizzle
relational query (`db.query.x.findMany({ with })`) is one round trip however many relations it loads. Repetition
inside one request is a real N+1 signal. pg-boss polling happens outside requests and is never in a request's count.

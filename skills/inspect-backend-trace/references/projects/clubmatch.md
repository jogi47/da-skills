# ClubMatch backend profile

Product words for the report: "admin console" for platform staff, "portal" for club staff and members,
never "admin portal".

## Identify

- agent-test project `clubmatch`; component folder `backend/api/`.
- `meta.json`: `target.key` `clubmatch-api`, `target.command` `node`.
- Older standalone runs: `~/playgrounds/clubmatch-tracer/runs/<timestamp>/` (CLI
  `node bin/clubmatch-tracer.mjs`).

## Runtime and expected span scopes

Node 18 or later, Fastify, MongoDB through Mongoose, Redis through ioredis, BullMQ queues.

Expected scopes in `coverage.spans.byScope`: `@opentelemetry/instrumentation-http`, `-fastify`,
`-mongodb`, `-mongoose`, `-ioredis`, `-redis`.

## Logging

Fastify runs with `logger: false`, and the backend logs through unstructured `console.*`. Expect:

- most `application.log` records `partial`; list them in order by `stream` and `message`;
- `requestId: null` on every line, so every journey entry is `span-only` and
  `logging.measured: false`. Report silence as unmeasured.

## Keys that are always null

`connectionId` (Fastify has no connection-scoped id), `eventId` and `template` (ASP.NET ideas with no
Node equivalent). The keys exist because the contract requires them. Never a finding.

## Request ids and joins

The backend does not return `X-Request-Id` and receives no `traceparent`. Joins to a browser or mobile
recording are heuristic only: method, path and time window. Say so in the report.

## Repeated queries

Mongoose over the MongoDB driver: the inner driver span with the same statement should not be counted
twice, but this has not been checked against a real N+1 on this target. If counts look doubled, check
here first.

Redis commands are round trips too and appear in the counts. Repeated cache `get`s on one request are
worth noting; say which store they hit.

## Queues

BullMQ jobs do not necessarily carry the originating request's trace context.

## Limitations file

`~/playgrounds/clubmatch-tracer/docs/*-limitations.md`; the log-coverage limitation is `L1` there. Cite
limitations by name and file path, never by number alone.

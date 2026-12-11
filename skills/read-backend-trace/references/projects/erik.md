# ERIK backend profile

Product words for the report: use the domain terms in the repo's `GLOSSARY.md`.

## Identify

Repo `erik-platform`, API package `@erik/api`. NestJS 12 on Fastify (ESM), PostgreSQL through
Drizzle.

## No backend tracing yet

agent-test does not trace ERIK (its tracing reference, checked 11 December 2026: "Erik has no
tracing"), and there is no standalone ERIK tracer. So there is no `journey.json`, no spans and no
repeated-query ranking for ERIK. Do not start one by hand: adding ERIK to agent-test's Node tracing
is its own piece of work, to propose rather than improvise.

## What to read instead

The API's own log is structured and carries the request id, so most questions this skill answers can
be answered from it.

- **Every line written during a request** carries `requestId`, plus user, school, audit, role and job
  where known (`docs/readme-docs/logging.md`, section 4). pino JSON, one record per line.
- **One `request` line per request**, written on response: `method`, `route`, `path` (query string
  removed), `status`, `ms`. Level `error` for 5xx, `info` otherwise; `/api/health` and
  `/api/health/ready` at `debug`.
- **Where to read it**: `pnpm ex world logs [--lines 100]` for a world; `pnpm ex call` prints each
  call's request id to look up there. On the AWS development copy, the CloudWatch saved query
  `one-request` (logging.md, section 10).
- **Web app problems**: a production build sends warnings and errors to `POST /api/client-logs`
  (at most 20 per page load), which writes them to the server log with the failed call's `requestId`.

Group a request's lines with `jq 'select(.requestId == "<id>")'` on the log. The silence and N+1
signals have no equivalent: count database calls only from code reading or a database test.

## Request ids and joins

- The API sets `x-request-id` on every response. It keeps the caller's own `X-Request-Id` if it
  matches `^[A-Za-z0-9._-]{8,64}$`; otherwise it makes 12 random hex characters
  (`apps/api/src/logging/http-logging.ts`).
- Browser recordings of the ERIK web app carry it as `correlation.xRequestId`, so the join to the API
  log is exact (see `~/.claude/skills/read-browser-trace/references/projects/erik.md`).
- No `traceparent` is sent or read.

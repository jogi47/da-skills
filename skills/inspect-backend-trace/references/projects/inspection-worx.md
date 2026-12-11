# InspectionWorx backend profile

Product words for the report: "the mobile app" and "the web portal", each named in full every time.

## Identify

- agent-test project `inspectionworx`; component folder `backend/api/`.
- `meta.json`: `target.key` `inspectionworx-api`, `target.command` `dotnet`.
- Older standalone runs: `~/playgrounds/iwx-tracer/runs/<timestamp>/` (CLI `node bin/iwx-tracer.mjs`,
  `make finalize` rebuilds derived files).

## Runtime and expected span scopes

.NET, ASP.NET Core, EF Core over Npgsql (PostgreSQL), Hangfire for background jobs.

Expected scopes in `coverage.spans.byScope`: `Microsoft.AspNetCore`,
`OpenTelemetry.Instrumentation.EntityFrameworkCore`, `Npgsql`, `System.Net.Http`.

Spans need the .NET auto-instrumentation profiler: under agent-test at
`~/.agent-test/tools/otel-dotnet-auto` (or `--trace-dotnet-home`); in the standalone tracer under
`vendor/otel-dotnet-auto`.

## Logging

Structured ASP.NET Core logging: `level`, `category`, `eventId`, `template` and `state` are set, so
group by `template`. Coverage is sparse: about 36 log calls across 467 files, with 2 of 145
business-layer files logging at all. A high `silentRatio` is expected.

The request-logging middleware writes one line per request. agent-test's `trace summary` does not
count that line as an application line when it measures silence.

`logs.partial` is mostly MSBuild output from start-up. A build failure shows there.

## Keys that are always null

None listed by the contract for this target. Before reporting a null key, check the limitations file.

## Request ids and joins

- The API returns its request id in the `X-Request-Id` response header, from its request-logging
  middleware. Format: ASP.NET's `<connection id>:<counter>`, for example `0HN…:0001`.
- Browser recordings: `correlation.xRequestId` on the API record, or the `[veridate:api]` console row
  (see `inspect-slidetrace`'s InspectionWorx profile).
- Mobile runs (`inspect-iwx-mobile-trace`, a manual skill: read
  `~/tappable-repos/inspection-worx-space/.claude/skills/inspect-iwx-mobile-trace/SKILL.md`): `journey.steps[].apis[].backendRequestId`.
  Read that run's `coverage.backendJoin.state` first (`exact`, `mixed` or `heuristic`); on a `mixed`
  run only some calls join exactly.
- The `iwx` CLI: `call` and `replay` print it after the status as `[0HN…:0001]`, and `--json` carries
  it as `requestId`. Kept scenario files do not: `export` strips it.
- `traceId` joins to Application Insights for deployed environments (`app-insights-kql` skill in
  inspection-worx-space).

## Repeated queries

EF Core over Npgsql: the inner Npgsql span with the same statement is not counted twice. The rule was
written against this pair. `SAVEPOINT` and `COMMIT` are EF transaction control: real round trips, not an
N+1.

## Bodies and privacy

Request and response bodies are captured on this target. Quote only the field the diagnosis needs.

## Limitations file

`~/playgrounds/iwx-tracer/docs/*-limitations.md`; the log-coverage limitation is `L2` there. Cite
limitations by name and file path, never by number alone: numbers differ between projects.

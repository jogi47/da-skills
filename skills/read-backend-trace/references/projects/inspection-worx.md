# InspectionWorx backend profile

Product words for the report: "the mobile app" and "the web portal", each named in full every time.

## Identify

- agent-test project `inspectionworx`; component folder `backend/api/`.
- `meta.json`: `target.key` `inspectionworx-api`, `target.command` `dotnet`.

## Runtime and expected span scopes

.NET, ASP.NET Core, EF Core over Npgsql (PostgreSQL), Hangfire for background jobs.

Expected scopes in `coverage.spans.byScope`: `Microsoft.AspNetCore`,
`OpenTelemetry.Instrumentation.EntityFrameworkCore`, `Npgsql`, `System.Net.Http`.

Spans need the .NET auto-instrumentation profiler at `~/.agent-test/tools/otel-dotnet-auto` (or
`--trace-dotnet-home`).

Database spans nest: each EF Core query span has an `Npgsql` child for the same statement, and the
gap between the two durations is EF Core's own time (materialisation, change tracking) rather than
wire time. Hangfire's job storage uses raw ADO, so its queries appear as `Npgsql` spans only, mostly
outside any request.

The profiler also attaches to the build tooling started by `dotnet run`. agent-test excludes
`dotnet`, `MSBuild`, `VBCSCompiler` and `vstest.console`, but `otel-logs/` can still hold logs from
build processes beside the application's.

## Logging

Structured ASP.NET Core logging: `level`, `category`, `eventId`, `template` and `state` are set, so
group by `template`. Coverage is sparse: about 36 log calls across 467 files, with 2 of 145
business-layer files logging at all. A high `silentRatio` is expected.

The request-logging middleware writes one line per request. agent-test's `trace summary` does not
count that line as an application line when it measures silence.

`logs.partial` is mostly MSBuild output from start-up. A build failure shows there.

`GET /swagger/...` requests are `span-only`: `UseSwagger()` runs before the request-logging
middleware, so Swagger answers before any line is written. Benign.

## Keys that are always null

None for this target: a null key here is worth a look before it is reported.

## Request ids and joins

- The API returns its request id in the `X-Request-Id` response header, from its request-logging
  middleware. Format: ASP.NET's `<connection id>:<counter>`, for example `0HN…:0001`.
- Browser recordings: `correlation.xRequestId` on the API record, or the `[veridate:api]` console row
  (see `~/.claude/skills/read-browser-trace/references/projects/inspection-worx.md`).
- Mobile runs (`read-mobile-trace`, a manual skill: read
  `~/.claude/skills/read-mobile-trace/SKILL.md`): `journey.steps[].apis[].backendRequestId`.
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

Request and response bodies are captured on this target: the backend's request-logging middleware
logs them in the `Local` environment, which agent-test runs. As of August 2026 that means:

- two lines per request, `Request body:` and the response line, which carries status and time;
- bodies cut at 4096 characters, and multipart, octet-stream, image, video and audio bodies replaced
  with `[binary/file content omitted]`;
- the backend redacts tokens, `inviteToken` and `code`, but not names or email addresses, so bodies
  hold personal data.

Quote only the field the diagnosis needs.

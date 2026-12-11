# InspectionWorx mobile app profile

Product words for the report: "the mobile app" and "the web portal", each named in full every time.

## Identify

- agent-test project `inspectionworx`, mobile component `mobile`.
- Older standalone runs: `~/playgrounds/iwx-emulator-tracer/runs/<timestamp>/`.

## HTTP client and network coverage

The mobile app uses dio over `dart:io`; uploads (FormData, MultipartFile) and Flutter's `NetworkImage`
also go through `dart:io`, so the capture is believed to see all of its traffic. On iOS the mobile
app swaps dio to `cupertino_http`, which bypasses `dart:io`: another reason the capture is Android
only.

## Logging

The mobile app's logger draws box frames around multi-line events. The capture joins them back into
one record in `appLogLines`; quote that copy, never the frame lines.

## Backend join

The InspectionWorx API returns its ASP.NET `TraceIdentifier` in `X-Request-Id`, for example
`0HNO39LTF10MC:00000001`, which is the key the backend recording stores requests under. Expect
`backendJoin.state: exact` on a current build; `mixed` or `heuristic` with calls captured means an
older backend build. The backend side: `~/.claude/skills/read-backend-trace/SKILL.md` with its
`references/projects/inspection-worx.md`.

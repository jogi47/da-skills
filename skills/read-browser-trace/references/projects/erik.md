# ERIK web app profile

Product words for the report: use the domain terms in the repo's `GLOSSARY.md`.

## Identify

- Console rows prefixed `[erik]`.
- Origin on a `pnpm ex world web` port or a dev server from the repo's `.claude/launch.json`.

## How to record

agent-test does not trace ERIK (its tracing reference, checked 11 December 2026), so there is no
`browser/<component>/` folder. Record with the Chrome extension against a world started with
`pnpm ex world web`, so the recording holds only seeded test data.

## Structured console rows

The web app's logger writes `[erik] <message>` with a fields object (`apps/web/src/log.ts`). Level is
`debug` in development and `warn` in a production build. Logged on their own: API calls that fail
with a 5xx (with `requestId`) or never reach the server, a screen that fails while rendering
(`ErrorBoundary`), and uncaught errors. Messages never hold answers, names, emails or tokens.

## Locators

The web app has no `data-testid` attributes (none in `apps/web/src` on 11 December 2026), so expect
`brittle: true` CSS locators. Name controls by `role` and `accessibleName` in the report.

## Joins to the backend

- The API sets `x-request-id` on every response, so rung 1 is exact when `correlation.xRequestId` is
  set. A failed call's `[erik]` console row also carries it (rung 3).
- No `traceparent` is sent.
- Look the id up in the API log: `pnpm ex world logs`, filtered on `requestId`. The backend side has
  no trace recording; `~/.claude/skills/read-backend-trace/references/projects/erik.md` says what to read instead.

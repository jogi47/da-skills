# ERIK web app profile

Product words for the report: use the domain terms in the repo's `GLOSSARY.md`.

## Identify

- agent-test project `erik`, browser component `web` (`--profile web --trace browser`).
- Console rows prefixed `[erik]`.
- Origin on a session's lead host (`http://<id>-lead.localhost:<port>`), a `pnpm ex world web` port or a dev server
  from the workspace's `.claude/launch.json` (`~/tappable-repos/erik-workspace`).

## How to record

Prefer an agent-test traced session: `agent-test start --project erik --profile web --trace backend,browser`, then
drive it with `agent-test trace drive --env <id> --component web goto / sign-in roles.<role> ...`. ERIK has no
passwords: the drive's `sign-in` posts the development sign-in from inside the page, then reloads it. The recording
then holds only seeded data and has a backend recording beside it.

The Chrome extension against `pnpm ex world web` also works, with no backend trace: read the world's API log instead.

## Calls

The web app calls the API on its own origin: Vite proxies `/api` to the session's API, so every API call is in the
web origin's folder. In development React runs each screen's first fetch twice, so a pair of identical calls a few
milliseconds apart on page load is expected there, not a duplicate fetch.

## Structured console rows

The web app's logger writes `[erik] <message>` with a fields object (`apps/web/src/log.ts`). Level is `debug` in
development and `warn` in a production build. Logged on their own: API calls that fail with a 5xx (with
`requestId`) or never reach the server, a screen that fails while rendering (`ErrorBoundary`), and uncaught errors.
Messages never hold answers, names, emails or tokens.

## Locators

The web app has no `data-testid` attributes (none in `apps/web/src` on 11 December 2026), so expect `brittle: true`
CSS locators. Name controls by `role` and `accessibleName` in the report.

## Joins to the backend

- Rung 1 is exact: the API sets `x-request-id` on every response, so `correlation.xRequestId` is set on every API
  call. A failed call's `[erik]` console row carries it too (rung 3).
- Rung 2 is exact in an agent-test recording: the traced browser sends a fresh `traceparent` on each API call and the
  API adopts it. Extension recordings send none.
- Look the id up in the backend recording (`~/.claude/skills/read-backend-trace/SKILL.md` with
  `references/projects/erik.md`) or, for a world, in `pnpm ex world logs` filtered on `requestId`.

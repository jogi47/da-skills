# Inspection Worx (Veridate) profile

- **Root:** `~/tappable-repos/inspection-worx-space`. Folder: `docs/issues-info-docs/` in the workspace repo,
  which has a personal origin: never copy a row into the product repos, because the client has access to them.
- **State on 10 December 2026:** the folder holds loose reports (security reviews, a code review, a unit test
  audit, pipeline failures) and no backlogs, so the first run is a **Build**: their open items become rows and
  the reports move to `archive/`.
- **Types:** functional `FN-`, UX `UX-`, security `SEC-`, environment `ENV-`, tooling `TL-`, tech debt `TD-`.
  Drop a type that has no rows after the Build.
- **Columns:** ID, Sev, Area, Repo, Finding, Fix wanted, Status, Checked, Source.
- **Repos and base branches:** backend `inspection-worx-be` (.NET API) `origin/dev`; frontend
  `inspection-worx-fe` (React portal, Flutter app, Playwright) `origin/dev`, naming the part (portal, app, e2e)
  in Finding; workspace; none. `Inspection%20Worx` is an empty legacy repo: ignore it.
- **Glossary for Area:** `docs/readme-docs/veridate-domain-glossary.md`.
- **Decisions and tickets:** Azure DevOps project `Tappable/Inspection Worx`; a row may cite the ticket number.
- **Extra sources:** tracer run folders the `inspect-backend-trace` and `inspect-iwx-mobile-trace` skills
  produce, only the findings they wrote; `docs/readme-docs/veridate-local-traps.md` lists tooling mistakes,
  which are not issues unless still unfixed.
- **Commits:** the workspace repo's history is the user's: leave changes uncommitted and ask.

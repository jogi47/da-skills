# ERIK profile

- **Root:** `~/tappable-repos/erik-platform`, one pnpm monorepo (`apps/api`, `apps/web`, `packages/`).
  Folder: `docs/issues-info-docs/`, tracked in the product repo itself (Azure DevOps `Tappable/ERIK`). Base
  branch: `origin/dev`.
- **Types today:** UX `UX-`, functional `FN-`. Security and access problems are functional and always High
  (the folder's README says so); keep that rule unless the person asks for a security backlog. Add tooling or
  tech debt files only when a row needs one.
- **Columns:** ID, Severity, Area, Finding, Fix wanted, Status, Source (read the backlog's header before
  writing; the profile follows the file).
- **Repo column:** not used (one repo); name the app (`apps/web`, `apps/api`) inside Finding.
- **Glossary for Area:** `GLOSSARY.md` at the repo root.
- **Decisions:** product decisions in `docs/requirements/decisions.md`; a decision needed from the client
  (Juniper) marks the row Blocked and adds the question to `docs/requirements/open-questions.md`.
- **Extra sources:** `docs/traps/` registers, `jogi-docs/`, plans in `docs/implementation-plans/`
  (bugfix plans list their found-but-not-fixed items).
- **Commits:** follow the repo's `CLAUDE.local.md` and commitlint rules.

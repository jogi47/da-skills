# ERIK profile

```init
title: ERIK
surfaces: the web app, the API, emails or reports
explainers: `erik-platform/docs/readme-docs/`
plans: `docs/implementation-plans/` (in `erik-platform/` and `workspace/`, each with `archive/`)
decisions: `docs/requirements/decisions.md`
types: FN, UX, TL
```

- **Root:** `~/tappable-repos/erik-workspace`, the person's workspace repo, which holds every ERIK doc except the
  code explainers and the glossary (in `erik-platform/docs/readme-docs/` and `erik-platform/GLOSSARY.md`). The
  code is the pnpm monorepo checked out inside it at `erik-platform/` (`apps/api`, `apps/web`, `packages/`;
  Azure DevOps `Tappable/ERIK`), and code paths in rows are relative to that folder. Folder:
  `docs/issues-info-docs/` in the workspace, edited in place and committed on the workspace's `jp-dev`. The code's base branch is
  `origin/jp-dev`, the working branch every fix lands on first (it runs ahead of `dev` until the next pull
  request): fetch it in `erik-platform/`, then from the workspace root run
  `stale docs/issues-info-docs --base origin/jp-dev --repo erik-platform`.
- **Types:** UX `UX-`, functional `FN-`, tooling `TL-` (seed data, kept scenarios, the feature map, agent skills,
  agent-test and agent-dev profiles; `project-upkeep` writes most of these rows). Security and access problems are
  functional and always High (the folder's README says so); keep that rule unless the person asks for a security
  backlog. Add a tech debt file only when a row needs one.
- **Columns:** ID, Severity, Area, Finding, Fix wanted, Status, Source (read the backlog's header before
  writing; the profile follows the file).
- **Repo column:** not used (one repo); name the app (`apps/web`, `apps/api`) inside Finding.
- **Source:** the backlogs have no Source column, so a row's source goes at the end of Finding in brackets,
  for example `(bug-hunt:today-features-2026-12-09#BUG-003)`.
- **Glossary for Area:** `erik-platform/GLOSSARY.md`, in the product repo.
- **Decisions:** product decisions in `docs/requirements/decisions.md`; a decision needed from the client
  (Juniper) marks the row Blocked and adds the question to `docs/requirements/open-questions.md`.
- **Tickets:** Azure DevOps project ERIK; read states with `ado.py show <ids...>` (profile `erik`).
- **Extra sources:** `docs/agents-context/`, plans in `docs/implementation-plans/` (bugfix plans list their
  found-but-not-fixed items), and feature map Traps marked "found broken". `docs/traps/register.json` is not a
  source: traps stay there (see `sources.md`).
- **Known state (10 Dec 2026):** both backlogs lack frontmatter and FN-019 to FN-021 sit after FN-022; the
  first Sweep fixes both.
- **Writing check:** `check_writing.py` with no `--product`.
- **Commits:** on the workspace's `jp-dev`, as its `CLAUDE.md` says; push `origin jp-dev`.

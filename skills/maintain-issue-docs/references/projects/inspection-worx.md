# Inspection Worx (Veridate) profile

```init
title: Veridate
surfaces: the web portal, the mobile app, the API, the pipelines or our own tooling
explainers: `docs/readme-docs/`
plans: `docs/implementation-plans/` (in `inspection-worx-be/`, `inspection-worx-fe/`, `cross-repo/` and `workspace/`, each with `archive/`)
decisions: the plan or Azure DevOps ticket that made it
types: FN, UX, SEC, ENV, TL, TD
```

- **Root:** `~/tappable-repos/inspection-worx-space`. Folder: `docs/issues-info-docs/` in the workspace repo,
  which has a personal origin: never copy a row into the product repos, because the client has access to them.
- **State:** built on 10 December 2026 (211 rows across all six types); later runs are Sweeps.
- **Columns:** ID, Sev, Area, Repo, Finding, Fix wanted, Status, Checked, Source.
- **Repos and base branches:** backend `inspection-worx-be` (.NET API) `origin/dev`; frontend
  `inspection-worx-fe` (React portal, Flutter app, Playwright) `origin/dev`, naming the part (portal, app, e2e)
  in Finding; workspace; none. The checkouts usually sit on `jp-dev` or a task branch: fetch, then read
  `origin/dev`. `Inspection%20Worx` is an empty legacy repo: ignore it.
- **Glossary for Area:** `docs/readme-docs/veridate-domain-glossary.md`.
- **Tickets:** Azure DevOps project Inspection Worx; read states with `ado.py show <ids...>` (profile
  `inspection-worx`). Placement and wording questions often wait on Mark: a row citing one is Blocked until the
  ticket shows his answer.
- **Extra sources:** tracer run folders the manual `read-backend-trace` (`~/.claude/skills/read-backend-trace/SKILL.md`) and `read-mobile-trace` skills
  produce, only the findings they wrote; `docs/readme-docs/veridate-local-traps.md` lists tooling mistakes,
  which are not issues unless still unfixed. Large Vitest and test logs: read the failure summary only. The
  feature map's Traps entries are not issues, except one marked "found broken"; `docs/traps/register.json` is
  not a source (see `sources.md`).
- **Writing check:** `check_writing.py --product veridate`. The Dart and .NET analyzer keep their names: add
  `<!-- writing-ok: analyzer, analyze -->` after the frontmatter of a file that names them.
- **Commits:** on the workspace's `jp-dev`, as its `CLAUDE.md` says: stage only the files this run changed, commit and
  push `origin jp-dev` without asking. The user merges `jp-dev` into `main`.

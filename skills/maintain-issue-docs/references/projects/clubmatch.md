# Clubmatch profile

```init
title: Clubmatch
surfaces: the portal, admin console, club website, mobile app, API, environments or our own tooling
explainers: `docs/readme-docs/` and each repo's `docs/readme-docs/`
plans: `docs/implementation-plans/` (in `<repo>/`, `cross-repo/` and `workspace/`, each with `archive/`)
decisions: the plan or Azure DevOps ticket that made it
types: FN, UX, SEC, ENV, TL, TD
```

- **Root:** `~/tappable-repos/clubmatch-workspace`. Folder: `docs/issues-info-docs/` in the workspace repo,
  which stays on `jp-dev`: commit the rows this run changed there (stage only those files) and push with
  `git push origin jp-dev`, without asking. The user merges `jp-dev` into `master`.
- **Columns:** ID, Sev, Area, Repo, Finding, Fix wanted, Status, Checked, Source.
- **Repos and base branches** (Repo column value, folder, base): backend `clubmatch-backend` `origin/dev`;
  portal `clubmatch-user-frontend` `origin/dev`; admin `clubmatch-admin-frontend` `origin/dev`; website
  `Clubmatch-webiste` `origin/dev`; app `clubmatch-app` `origin/development`; cicd `clubmatch-cicd`; workspace;
  none (a setting). The checkouts usually sit on `jp-dev` or a `claude/` branch, not the base: fetch, then read
  `origin/<base>`. `scripts/helpers/cm-status` shows every repo's branch.
- **Environments for "where seen":** local, Dev, staging, sandbox (shares Dev's database), Live.
- **Glossary for Area:** `docs/readme-docs/clubmatch-domain-glossary.md`.
- **Tickets:** Azure DevOps project Clubmatch. Read the state of tickets rows cite with the `ado-work-items`
  skill's `ado.py show <ids...>` (profile `clubmatch`); never change a ticket.
- **Extra sources:** release pages' build scripts in `tmp/tasks/release-*/build.py` (their check results);
  formal-model findings in `docs/formal-verification/` (rows are Parked with the plan name). The feature map's
  Traps entries are not issues, except one marked "found broken"; `docs/traps/register.json` is not a source
  (see `sources.md`).
- **Session notes:** memory index lines under "Live holds" that say "parked", "follow-ups" or "left".
- **Writing check:** `check_writing.py` with no `--product`.
- **Checks after a change:** `cd scripts/agent-policy && python3 -m unittest tests.test_plan_status tests.test_docs_index`;
  the issues folder must stay listed in `docs/readme-docs/README.md`.
- **Never in a row:** member PII, any value from `.env*` or `.mcp.json`, test-login passwords.

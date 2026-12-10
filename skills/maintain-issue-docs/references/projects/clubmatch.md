# Clubmatch profile

- **Root:** `~/tappable-repos/clubmatch-workspace`. Folder: `docs/issues-info-docs/` in the workspace repo,
  which is the user's own: commits there need his go-ahead each time.
- **Types:** functional `FN-`, UX `UX-`, security `SEC-`, environment `ENV-`, tooling `TL-`, tech debt `TD-`.
- **Columns:** ID, Sev, Area, Repo, Finding, Fix wanted, Status, Checked, Source.
- **Repos and base branches** (Repo column value, folder, base): backend `clubmatch-backend` `origin/dev`;
  portal `clubmatch-user-frontend` `origin/dev`; admin `clubmatch-admin-frontend` `origin/dev`; website
  `Clubmatch-webiste` `origin/dev`; app `clubmatch-app` `origin/development`; cicd `clubmatch-cicd`; workspace;
  none (a setting). Fetch each before judging; `scripts/helpers/cm-status` shows them all.
- **Environments for "where seen":** local, Dev, staging, sandbox (shares Dev's database), Live.
- **Glossary for Area:** `docs/readme-docs/clubmatch-domain-glossary.md`.
- **Decisions:** a product decision goes in the plan or Azure DevOps ticket that made it. Client-reported
  issues live in Azure DevOps (project Clubmatch); a row may cite the ticket number.
- **Extra sources:** release pages' build scripts in `tmp/tasks/release-*/build.py` (their check results);
  formal-model findings in `docs/formal-verification/` (rows are Parked with the plan name); the feature map's
  `traps` entries are not issues.
- **Session notes:** memory index lines under "Live holds" that say "parked", "follow-ups" or "left".
- **Checks after a change:** `cd scripts/agent-policy && python3 -m unittest tests.test_plan_status tests.test_docs_index`;
  the issues folder must stay listed in `docs/readme-docs/README.md`.
- **Never in a row:** member PII, any value from `.env*` or `.mcp.json`, test-login passwords.

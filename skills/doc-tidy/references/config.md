# Config: `docs/doc-tidy/config.json`

Keep it tracked in git so a fresh clone has it; the project's own tests may read it.

JSON so the script runs with the standard library anywhere. Paths are relative to the project root unless they start
with `~` or `/`.

| Key | Type | Meaning |
|---|---|---|
| `areas` | list of `{path, kind}` | The project's own doc folders. `kind` is `plan`, `audit`, `explainer` or `links-only` |
| `stray_root` | string | A folder whose loose `.md` files (other than `README.md`) belong in a subfolder, usually `docs` |
| `repos` | list | Nested git repos: `{path, base, stray_root, areas}`; `base` is the branch PRs target |
| `index_files` | list | Files that must name every explainer (by filename) |
| `link_roots` | list | Folders and files whose links are rewritten when a doc moves, and searched by `links`. May include a memory folder outside the project |
| `link_exclude` | list | Folders owned by another tool (a feature map, a trap register): never scanned, never edited; a move that leaves a reference in them is reported for that tool to fix |
| `repo_link_roots` | list | The same, inside each repo (default `docs`, `README.md`) |
| `memory_index` | string | A memory index file; the docs named in the notes under its hold section are held |
| `hold_section` | string | Heading of that section (default `Live holds`) |
| `holds` | list | Filenames never proposed for change |
| `name_prefix` | string | Prefix stripped from a filename to get its topic for evidence search (`clubmatch-`) |
| `archive_after_days` | int | Quiet days before a finished doc becomes an archive candidate (default 14). Counted from the last content change; a status-only commit does not count |
| `archive_statuses` | list | Statuses that make a quiet doc an archive candidate (default `merged-dev`, `on-stag`, `done`, `superseded`, `dropped`). Only those words are allowed; `["done", "superseded", "dropped"]` keeps merged plans live until production |
| `stale_after_days` | int | Quiet days before an unfinished status is flagged (default 30), counted the same way |
| `status_list` | string | The file whose `<!-- doc-tidy:status-list:start -->` and `<!-- doc-tidy:status-list:end -->` lines `status-list` writes between, usually the plans README. Empty turns the command off |
| `ignore_path_prefixes` | list | Backticked paths never checked (default `tmp/`) |
| `out_dir` | string | Where scans and triages are written (default `tmp/skills/doc-tidy`, keep it gitignored) |
| `enforce_status` | bool | Whether `check` (and any project test reading this key) fails on status problems |
| `vague_name_words` | list | Words that make a plan or audit name vague when they are its first or second word (`sweep`, `bugfix`, `fixes`). With the list set, a name ending in a bare letter or number (`-a`, `-2`) is vague too. Empty or missing turns the name check off; `init` writes a starter list. A doc whose name is already used in its folder's `archive/` is flagged either way. The list itself is decided in the `plan-work` skill's `references/naming.md` (rule 4); `init`'s starter list is a copy, and a test fails when the two differ. A project test that checks names should read this key rather than keep its own list |
## Decisions: `docs/doc-tidy/decisions.json`

Written by `apply`, beside the config, and tracked in git the same way. It records each row a person declined (`n`)
with the doc's content date at the time; `scan` stops proposing that row until the doc's content changes. Delete an
entry to see the row again. Files in `docs/doc-tidy/` and `out_dir` never count as naming a doc.

## Kinds

- `plan`, `audit`: need a frontmatter `status` from the set (see `statuses.md`); checked for archive and staleness; not held to today's tree.
- `explainer`: checked for broken links and paths, code newer than the doc, index membership, duplicates and drift.
- `links-only`: checked for broken links and paths; content is owned by another tool.
- `stray`: assigned by `stray_root`; proposed for a move into `readme-docs/`.

`archive/` folders are skipped by every check but are still link roots, so links inside archived docs stay correct.

---
name: release-pack
description: Produce a client release pack as two independent Tappable-branded PDFs, release notes (what changed for the people who use the product, and what to set up first) and a checklist (how to try every change on the test environment, what can't be tried yet and why, and open questions for the client). Reads every change between the live and release branches of each repo, checks each label against the code, writes both documents, checks that neither mentions the other, and builds both through tappable-doc. Use when asked for release notes and a checklist, a release pack, or customer-facing notes for a version.
disable-model-invocation: true
---

# Release pack

Two PDFs for one release: **release notes** and a **checklist**. They go to the client separately,
so each must stand on its own: neither mentions, links to or numbers against the other. The person
asking decides what to send.

This skill decides what goes in each document. `tappable-doc` decides how it looks and builds the
PDF; `writing-standard` decides the wording. Read both before writing:

- `~/.claude/skills/tappable-doc/SKILL.md` (front matter, Markdown it supports, build, visual check).
- `~/.claude/skills/writing-standard/SKILL.md`, client register.

## Who does the work

If your host can start subagents, use them for the reading. The main agent keeps its context for
judgment and writing, and never reads commits or diffs itself.

| Who | Does | Gets back |
|---|---|---|
| Main agent | Pins down (section 1), starts the ledgers, briefs the agents, runs `check`, reads a sample of each agent's skips, decides what goes where, writes both documents, builds and looks at every page | |
| One sweeper per repo, in parallel (split a repo of over about 200 commits into date ranges) | Reads every commit's diff in its range, fills only its own ledger file, extracts each feature's details | Per feature: the details from `references/gathering-changes.md`, with SHAs and file paths |
| One claim checker, after the drafts exist | Checks a numbered list of claims against the code at the release ref | Each claim confirmed, corrected (with the exact label) or unsupported, with file and line |
| One fresh reviewer, last | Gets the feature list from `check` and both drafts, never your conclusions | Features missing or wrong in either document |

Sweepers and checkers only read: no edits outside their ledger file, no checkout, no fetch of other
branches. A cheaper model is fine for sweepers; use a stronger one for the claim checker if the
release touches payments or permissions. Give each one the paths, ranges and feature names already in
use, because it sees nothing of this conversation. `references/gathering-changes.md` has the brief.

Without subagents, do the same steps yourself, one repo at a time, and note what you read in the
ledger as you go.

## 1. Pin down

Ask about anything you can't tell. Don't guess.

- Product, version, and the base file names: "<Product> <version> Release Notes" and "<Product>
  <version> Checklist".
- Each repo, its **release ref** (what is going out, for example `origin/stag`) and its **live ref**
  (what clients run now, for example `origin/main`). Check the branch-to-environment mapping in the
  project's pipeline files, never from memory.
- Where the client will test (staging, a test environment) and what that environment can't do
  (emails only to some domains, test payment cards, third-party sandboxes).
- Where to save: the project's keep folder, for example `tmp/keep/<product>-release-<version>/`.
  Draft the Markdown in the project's task folder.

## 2. Gather every change

This is the main part of the work. The documents are only as good as this step, and writing from
memory of the big features misses dozens of changes. `references/gathering-changes.md` has the
method. In short:

1. **Every commit is accounted for.** Start one ledger file per repo, so sweepers never write to
   the same file:

   ```bash
   python3 ~/.claude/skills/release-pack/scripts/commit_ledger.py init \
     --repo backend=<path>:<live>..<release> --out <draft folder>/ledger-backend.md
   ```

   Each commit (its diff, not only its subject) gets the feature it belongs to, or
   `skip: <reason>`. `commit_ledger.py check <draft folder>/ledger-*.md` fails while any row is
   empty and prints the features with their commit counts: that list is what the documents must
   cover.
2. **Read the plans and feature map** for the release as well: a feature can span repos, and data
   conversions and decisions sit in plans, not commits.
3. **Extract each feature's details** from its commits and the code at the release ref, using the
   list in `references/gathering-changes.md`: what the user sees and does, who and where, the exact
   labels and messages, the rules and numbers, the set-up, what changes for existing data, what it
   removes, and whether it is switched on.
4. **Check every claim in the code at the release ref** before it goes in a document. Commit
   messages and agent summaries are often wrong about the screen. One read-only subagent can check
   a numbered list of claims.

Before writing, every feature in the ledger is in a document, moved to the team's release page, or
named in your report as left out and why.

Sort each change into one of these buckets:

| Bucket | Goes in |
|---|---|
| What a user sees or does differently | Release notes, and a checklist step |
| Something to set up before it works (a connection, a setting, a role) | "Before you start" in the notes; "Set up first" in the checklist |
| Can't be tried on the test environment yet, and why | Checklist only, in its own section |
| A decision or a value we inferred and the client hasn't confirmed | Checklist "Open questions for you" |
| Deploy order, webhooks, settings, data scripts: our team's work | Neither. The team's release page or runbook |

## 3. Write the release notes

Start from `assets/release-notes-template.md`; `references/release-notes.md` has the rules. The
essentials:

- An overview, then a "What to set up first" table (feature, who, what's needed), then sections by
  area of the product, a smaller-fixes list, platform staff changes, and anything shipped but
  switched off.
- Each feature: what it does for the reader, in their words and the product's labels, then a
  **Before you start:** line if it needs set-up.
- No questions, no test steps, no "staging", no internal names (branches, settings keys, tickets).
- Only claims the code supports. A feature switched off on Live is described as coming, not as live.

## 4. Write the checklist

Start from `assets/checklist-template.md`; `references/checklist.md` has the rules. The essentials:

- "Before you start": sign-ins, the app build, test payment details, email limits.
- One section per area, each opening with **Set up first:**, then a table
  `No. | Try this | You should see | Done`. Steps are numbered `<section>.<n>`.
- A section for what can only be tried later, saying what's missing and who provides it.
- "Open questions for you", numbered, each stating what we did or assumed and the choice we need.
- Front matter `numbers: no`, because the step numbers already carry the sections.

## 5. Build and check

```bash
python3 ~/.claude/skills/release-pack/scripts/build_pack.py \
  --notes <draft>/release-notes.md --checklist <draft>/checklist.md \
  --out <keep folder> --name "<Product> <version>"
```

The script first checks that neither document refers to the other (exit 2 if one does), then builds
each through `tappable-doc`, which runs the writing check. It never overwrites: each build is the
next `-vN`. Add `--only notes` or `--only checklist` to rebuild one.

Then open both PDFs and look at every page, as `tappable-doc` section 5 says. Send both files, give
their paths and versions, and list:

- claims you couldn't check against the code or the live settings (for example a value read only on
  the test environment);
- anything you left out on purpose, and why;
- items you moved to the team's release page instead.

## Revisions

Edit the drafts and build again with the same `--out` and `--name`. When new commits land on the
release branch, rerun section 2 for the new range only and fold the results in.

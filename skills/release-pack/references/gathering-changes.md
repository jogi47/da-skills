# Gathering the changes in a release

The documents are only as complete as this step. The Clubmatch 2.4 pack missed about 30 changes in
its first version because it was written from memory of the big features; a commit sweep found them.

## Per repo

```bash
git -C <repo> fetch -q origin
git -C <repo> rev-list --count --no-merges <live>..<release>
git -C <repo> log --no-merges --format='%h %ad %s' --date=short <live>..<release>
```

Read code at the release ref without checking it out: `git -C <repo> show <release>:<path>` and
`git -C <repo> grep -n <pattern> <release> -- <paths>`. Working trees may be on other branches.

## The ledger

`scripts/commit_ledger.py init` writes one table per repo with every commit and an empty Feature
column. For each commit, read the diff (`git -C <repo> show --stat <sha>`, then the files that
matter) and write either a feature name or `skip: <reason>`. Use one name for every commit of a
feature, across repos, so the counts add up: "Family plans" in the backend, portal and app rows
alike. A fix inside the release goes under the feature it fixes. `check` lists the features with
their counts and fails while any row is empty or a skip has no reason.

When new commits land on the release branch, run `init` again with `--add`: it appends only the
commits not yet in the ledger.

## Details to extract for each feature

For every feature in the ledger, find these in its commits and in the code at the release ref:

- What the user sees or does differently, in one sentence.
- Who: which role (member, parent, junior, staff, super admin, coach, platform staff) and who can't.
- Where: web portal, admin console, website, mobile app, email, and the page or screen.
- The exact labels, buttons, tabs and messages, from the message or translation files.
- The rules: limits, minimums, durations, defaults, what is refused and what the screen says then.
- The set-up it needs: connections, settings, roles or data, and who does it.
- What changes for existing accounts and records, and any one-off conversion that comes with it.
- What it removes or hides (a page, a column, a filter, an option).
- Whether it is switched on for the client's live environment, and what it waits on if not.
- How old app versions behave against the new backend.
- How to try it on the test environment, and what result proves it works.

The first eight go in the release notes, the last three mostly in the checklist. A detail you can't
find in the code is a question for the person asking, or an open question for the client: never a
guess.

## Splitting the sweep

Over about 50 commits, send the reading to read-only subagents (a cheaper model is fine), one per
group of repos, for example backend and admin in one, user-facing clients in another. Give each:

- the exact commands for its range and its tables in the ledger, to fill row by row;
- the feature names already in use, so the same feature gets the same name;
- the paths of the current drafts, if any, so it reports what is missing, contradicted or incomplete;
- the exclusions below;
- the return shape: per feature, the details in the list above with the SHAs behind each, and
  "missing", "contradicts doc" or "doc incomplete" when drafts exist.

Then run `check` yourself and read a sample of the skips: a skip that hides a visible change is
the most common miss.

## Exclude

- Tests, test tooling, seed data, CI and pipeline files, version bumps, dependency bumps.
- Plans, docs and readme changes.
- Refactors and internal renames with no visible effect.
- Translation and copy-extraction passes (cover the language feature once).
- Fixes to bugs introduced inside the release and never seen live.
- Anything whose commit is already an ancestor of the live ref.

## Don't miss

- Data changes that ride with the release (conversions, backfills): they change what existing
  users see, and they usually need a client decision.
- Behaviour behind a setting or flag: say whether it is on for the client's environment.
- Things the change removes (a page, a column, a filter), not only what it adds.
- Old app versions still in the stores: what they can't do against the new backend.

## Check before writing

Turn each candidate into a numbered claim and check it at the release ref: label text from the
message files, who can see it (roles, guards), the numbers in the rule (limits, durations,
minimums). Keep what is confirmed; rewrite what is corrected; drop what the code doesn't support.
In the 2.4 pack this step removed one claim outright (a booking choice that the screens had
switched off) and corrected six labels.

Team-only items found on the way (webhook events to subscribe, deploy order, new settings, data
scripts) go to the team's release page or runbook, not to either client document.

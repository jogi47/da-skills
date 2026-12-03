# Confirmer brief template

For blockers and majors: a fresh child reproduces one or a few bugs from their steps alone. It gets
the steps and the expected result, never the hunter's notes, screenshots or opinion.

```
## Goal
Follow the steps below exactly, on the stack below, and say for each whether the described result
happens. You are checking, not hunting: do not explore, and do not fix or explain anything.

## Rules to read first
<same list as the hunter brief>

## Stack and sign in
<same sections as the hunter brief, with this child's own URL, tab and login key>

## Checks
For each check: preconditions, numbered steps, and the result to look for.
CHECK-1 (for <BUG id>):
  Preconditions: <state, ids>
  Steps: 1. ... 2. ...
  Look for: <the actual result the hunter saw, stated neutrally as something to check>

## Evidence
Screenshots in <run folder>/shots/, named confirm-<BUG id>-<nn> plus the real extension.

## Report back
Per check: reproduced | not reproduced | blocked, the exact text you saw (quoted), the screenshot
names, and for "blocked" the exact reason.
```

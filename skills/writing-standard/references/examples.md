# Rewrites that keep the meaning

Each pair shows a sentence that breaks the standard and a rewrite that says the same thing. Check
every rewrite against rule zero: the facts, numbers, conditions, caveats and level of certainty in
the "before" are all still in the "after".

## Banned words replaced by what they stood for

**Before:** The new import is robust and seamlessly handles large files.
**After:** The new import retries a failed row up to three times and handles files of 50,000 rows.

The "after" needs facts the "before" only hinted at. If you don't have them, write the claim you can
support ("The new import handles large files") rather than inventing a number.

**Before:** This release unlocks direct debit for Danish clubs.
**After:** From this release, Danish clubs can take payments by direct debit.

**Before:** It's crucial that staff check the plan dates before publishing.
**After:** Staff must check the plan dates before publishing: a wrong start date charges members early.

"Crucial" carried a reason. The rewrite states the reason instead of an adjective.

## Frames removed, claim kept

**Before:** It is worth noting that the export only includes active members.
**After:** The export only includes active members.

**Before:** That said, the fix does not cover bookings made before 1 December.
**After:** The fix does not cover bookings made before 1 December.

**Before:** To be clear, we have not tested this on iOS.
**After:** We have not tested this on iOS.

## Sentence shapes

**Before:** It isn't a bug, it's a design decision.
**After:** It's a design decision.

**Before:** It's not just a booking screen, but a full court planner.
**After:** The screen plans courts for the whole week as well as taking bookings.

**Before:** Why does this matter? Because a failed payment cancels the membership.
**After:** A failed payment cancels the membership.

**Before:** Fast. Simple. Reliable.
**After:** It loads in under a second and has not failed in the last 30 days.

Again, only write the numbers if you have them. Otherwise: "It loads quickly."

**Before:** It won't catch every duplicate, and we won't pretend it will.
**After:** It won't catch every duplicate. The ones it misses still show in the weekly report.

## Certainty stays where it was

**Before:** This may cause a short outage during the deploy.
**Wrong:** This causes a short outage during the deploy.
**Wrong:** The deploy could be a little disruptive.
**After:** The deploy may take the portal offline for a few minutes.

The first wrong version raises certainty; the second hides the risk. A client rewrite softens the
tone, never the risk.

## Client register

**Before (team):** The club's CSV is broken: half the rows have no email, so the import fails.
**After (client):** About half the rows in the member list have no email address, and the import
needs one for each member. Could you add the missing ones, or tell us which members to leave out?

The fact (half the rows lack email; the import needs it) is unchanged. The stance moves from a
verdict to a shared next step.

## Substitution trap

**Before:** We will utilise the existing endpoint to facilitate a comprehensive sync.
**After:** We will use the existing endpoint to sync members, plans and bookings.

Swapping "leverage" for "utilise" keeps the habit. Say the plain verb and name what is covered.

## Stacked connectives

**Before:** The fix is on dev. Furthermore, it is on staging. Moreover, QA has passed it.
**After:** The fix is on dev and staging, and QA has passed it.

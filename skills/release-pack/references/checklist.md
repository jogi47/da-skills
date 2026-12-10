# Checklist: rules

The reader is the person at the client who will try the release on the test environment before it
goes live. They want to know what to prepare, what to do, what they should see, and what we need
from them.

## Shape

1. **Before you start.** Label bullets: sign-ins (which roles, "We can give you test accounts"), the
   mobile app build and how to get it, test payment details (the payment provider's published test
   card and bank details only), email limits on the test environment.
2. **One section per area**, in the same order as the product's areas. Each opens with
   **Set up first:** (connections, settings, data the steps need; say when the test environment has
   none yet and how to create it), then the table.
3. **Can only be tried later.** What's switched off or waiting on someone else, what exactly is
   missing (accounts, IDs, approval) and who provides it, and which steps can be tried meanwhile.
4. **Open questions for you.** Numbered. Each says what we did or assumed, why it matters, and the
   choice we need. Include every value we inferred rather than were given.

## The table

`| No. | Try this | You should see | Done |` with an empty Done cell.

- **Try this**: who to sign in as, where to go, what to do, using the screen's labels.
- **You should see**: the observable result, quoting a message exactly when one appears. A refusal
  is a valid result ("The change is refused, because the plan has members.").
- One action per step. A step a person can't do in one sitting (a 7-day expiry, a monthly charge)
  becomes a sentence under the table, not a step.
- Twelve steps or fewer per table, so it stays on one page; split a long area into two sections.

## Front matter

`numbers: no`, because step numbers carry the section numbers.

## Never in the checklist

- Words that point at the release notes.
- Real people's details or real passwords. Test accounts are offered, never printed.
- Internal steps for our own team (deploys, settings, scripts).

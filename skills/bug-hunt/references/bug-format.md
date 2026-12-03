# Bug format

Two files use this format: each child's `findings/<area>.json`, and the lead's merged `bugs.json`,
which the renderer reads. Both are UTF-8 JSON. Never include a fix, a suggested fix or a cause in
code: the renderer refuses any key named `fix`, `solution`, `suggestion`, `suggested_fix`,
`root_cause`, `cause` or `recommendation`.

## Findings file (written by a hunter child)

```json
{
  "area": "member-bookings",
  "child": "<session or thread id>",
  "surface": "portal",
  "role": "member",
  "covered": ["Book a court", "Cancel a booking"],
  "not_covered": [{"journey": "Pay by card", "reason": "payment target not running"}],
  "environment_issues": ["API restarted once at 10:42; step repeated"],
  "findings": [ { "...one finding, fields as below without id and status..." } ]
}
```

## bugs.json (written by the lead, read by the renderer)

```json
{
  "title": "Bug hunt: member journeys",
  "run": {
    "date": "2026-12-03",
    "stack": "standing local run (launch.json), local database",
    "commits": {"backend": "<full sha>", "portal": "<full sha>"},
    "lead": "<session id>",
    "scope": "Member bookings and payments in the portal and app"
  },
  "areas": [
    {"name": "member-bookings", "surface": "portal", "role": "member",
     "status": "covered", "notes": "All journeys driven"},
    {"name": "card-payments", "surface": "portal", "role": "member",
     "status": "unreachable", "notes": "Payment target not running on this stack"}
  ],
  "bugs": [
    {
      "id": "BUG-001",
      "title": "Cancelled booking still shows as booked in My bookings",
      "severity": "major",
      "status": "confirmed",
      "area": "member-bookings",
      "surface": "portal",
      "role": "member",
      "where": "My bookings (/bookings)",
      "impact": "A member who cancels a court sees it still booked, so they think the cancel failed and either try again or turn up for a court they gave away. Every member who cancels hits this.",
      "preconditions": "Signed in as the member test login; one future court booking exists.",
      "steps": ["Open My bookings", "Press Cancel on the booking", "Confirm with Yes, cancel"],
      "expected": "The booking leaves the list or shows Cancelled.",
      "expected_source": "Feature map entry bookings, step 4",
      "actual": "Toast says \"Booking cancelled\" but the row still shows \"Booked\" until the page is reloaded.",
      "frequency": "2 of 2 tries",
      "screenshots": [
        {"file": "shots/member-bookings-03-after-cancel.jpg", "caption": "Row still says Booked after the toast"}
      ],
      "evidence": ["GET /api/user/bookings after cancel returns the booking with status cancelled"],
      "known_ref": "",
      "found_by": "<child id>"
    }
  ]
}
```

Field rules:

- `severity`: one of
  - `blocker`: a person cannot finish a core task (sign in, pay, book, join), loses data or money, or
    sees someone else's data;
  - `major`: a core task goes wrong or misleads, with a workaround or for some people only;
  - `minor`: a side task goes wrong, or a core task works but is confusing;
  - `cosmetic`: wording, layout or visual polish with no effect on what people can do.
- `status`: `confirmed` (lead checked it; blockers and majors reproduced independently),
  `not-reproduced` (seen once, the confirmer could not repeat it) or `known` (already reported; give
  `known_ref`).
- `area` must match a name in `areas`. `areas[].status` is `covered`, `partly` or `unreachable`.
- `screenshots[].file` is relative to the run folder and must exist. At least one screenshot per bug,
  unless the bug is about something not visible; then say why in `evidence`.
- `impact`: two or three plain sentences for a non-technical reader: who is affected, what goes wrong
  for them today, how often or how many. No code, endpoints, causes or fixes.
- `actual`: what happened, with on-screen text quoted exactly. `expected`: what should have happened,
  and `expected_source` says where that comes from (feature map, ticket, the app's own wording
  elsewhere, plain sense). Never invent a requirement; if unsure, say "plain sense" and keep it modest.
- No passwords, tokens, member names, emails, phone numbers or payment details anywhere. Name roles and
  login keys.

# report.json format

`report.json` sits next to `evidence.json` in the report folder. You write it; `scripts/render.py`
validates it and turns it into `index.html`. Screenshot ids are the 12-character ids in
`evidence.json` (`shots`) and in `digest.md`.

```json
{
  "title": "Product page tabs and production run filters",
  "summary": "Two or three sentences a person can read in ten seconds: what changed for users across the whole chain, and what is not finished.",
  "changes": [
    {
      "title": "Products open on a tabbed page instead of one long form",
      "surface": "Web portal",
      "kind": "change",
      "status": "done",
      "before": "Opening a product showed every setting on one long page. Alerts were three screens away.\n\n- Line managers scrolled past check schemes to reach alerts",
      "after": "A product opens on Overview, with tabs for Check schemes, Alerts and Reference images.",
      "impact": "Admins and line managers editing products.",
      "verified": "Clicked through every tab as an admin on the local portal; screenshots below.",
      "left": "Mobile app unchanged; not needed.",
      "shots_before": ["a1b2c3d4e5f6"],
      "shots_after": ["0f1e2d3c4b5a", "99aa88bb77cc"],
      "refs": [
        {"label": "PBI 27772", "url": "https://dev.azure.com/..."},
        {"label": "inspection-worx-fe 3f2a1bc, not pushed"}
      ]
    }
  ],
  "open": [
    {"title": "Alerts tab hides the empty state", "detail": "Found while checking; parked, not fixed."}
  ],
  "other": [
    {"title": "Feature map entries for products and alerts updated", "detail": "No user-visible effect."}
  ],
  "captions": {"0f1e2d3c4b5a": "Product page, Overview tab, signed in as admin"},
  "hide_shots": ["deadbeef0123"]
}
```

## Fields

| Field | Required | Meaning |
|---|---|---|
| `title` | yes | The work, in the product's words. Not the session title unless that already says it. |
| `summary` | yes | Plain text. Blank line = new paragraph; lines starting `- ` = a list. |
| `changes[]` | yes (may be empty) | One per user-visible behaviour change. Most important first. |
| `changes[].status` | yes | `done` (built and seen working in the history), `not-verified` (built, no check in the history), `partly` (some of it built or checked), `not-done` (asked for or started, not built). |
| `changes[].kind` | no | `feature`, `bugfix`, `change`, `removal`. |
| `changes[].surface` | no | Where a person meets it: "Web portal", "Mobile app", "API", "Email", "PDF report". |
| `changes[].before` / `after` | yes | What a person saw or could do, before the work and now. Behaviour, not code. For a new feature, `before` says what people had to do without it. |
| `changes[].impact`, `verified`, `left` | no | Who it affects; how the history shows it was checked; what remains. |
| `changes[].shots_before` / `shots_after` | no | Screenshot ids, in viewing order. Leave empty rather than use a shot that does not show the point. |
| `changes[].refs` | no | Tickets, PRs, commits, plan docs, artifacts. `url` optional. |
| `open[]`, `other[]` | no | `{title, detail}`. `open`: not done, parked, failing, waiting on someone. `other`: work with no user-visible effect (tooling, docs, refactors, tests). |
| `captions` | no | Better captions for any screenshot id; otherwise the page uses what Claude said right after taking it. |
| `hide_shots` | no | Ids left out of the page entirely (credentials, personal data, blank or broken captures, duplicates). |

Every screenshot not used in a change and not hidden appears under "All other screenshots", grouped by
session. Every screenshot on the page opens in the slideshow (arrow keys, swipe, Play, Esc).

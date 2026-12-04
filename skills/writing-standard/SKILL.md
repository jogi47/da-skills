---
name: writing-standard
description: The writing standard for every piece of text a person other than the user will read - HTML pages, Claude artifacts, client pages on Cloudflare, PDFs, Word and Google documents, docs and READMEs, progress pages, release notes, ticket and PR text, Slack and email drafts. Removes the marks of machine-written prose (banned words, openers and sentence shapes, em-dashes, emoji, American spelling, decorative layout) without changing what the text says. Includes a checker script for the mechanical rules and examples of rewrites that keep the meaning. Use whenever writing, editing, rewriting or reviewing such text, before every publish or export, and when asked to check or de-slop a page's wording. Not for chat replies to the user.
---

# Writing standard

Every piece of text that someone else will read follows these rules: new pages, every edit to an
existing page, captions, chips, table cells, case lists, footers, PDF and Word documents, ticket
comments, PR descriptions, release notes and message drafts. Chat replies to the user are out of
scope; their style comes from the user's own instructions.

The rules cover wording only. Design and structure come from the skill that builds the page or
document (`dev-progress-page`, `client-page`, `tappable-doc` and so on). Those skills point here
for wording and add only rules of their own (for example, `tappable-doc` allows no negative point
the facts don't support); they never restate these.

## Rule zero: the meaning does not change

The standard changes how something is said, never what is said. When you write fresh text or
rewrite a flagged sentence:

- Every fact, number, date, name, amount, condition, caveat and risk stays. If a rewrite drops one,
  the rewrite is wrong, however clean it sounds.
- Keep the level of certainty. "May fail" does not become "fails", and "will fail" does not become
  "could be a challenge".
- A banned word is replaced by what it was standing in for, said plainly. "A robust import" becomes
  "an import that retries a failed row three times", not "a strong import". If you don't know what
  it stood for, ask, or keep only the plain claim you can support.
- Cutting a frame ("It is worth noting that X") keeps X intact.
- When editing someone else's text, change only the sentences that break a rule.

The recipe for any flagged sentence: find the claim, write the claim, drop whatever was dressing it.
`references/examples.md` has before and after pairs.

## Hard rules

Break one of these and the text isn't ready.

- **No em-dashes** (U+2014, `&mdash;`, `&#8212;`). Not for emphasis, not in examples. Use a colon,
  a comma, a semicolon, brackets or two sentences. The shorter en-dash is fine in number ranges only
  (2025–2026, pages 4–6).
- **UK spelling throughout:** organise, colour, labelled, behaviour, programme, analyse, centre,
  recognise, authorisation, enrolment, catalogue, grey. American spelling is out even when the topic
  is American. Code identifiers and quoted UI text keep their own spelling (`[Authorize]`, a button
  that says "Color").
- **No emoji.**
- **None of these words:** leverage, elevate, unlock, unleash, empower, robust, seamless,
  cutting-edge, world-class, rocket fuel, synergy, crucial, vital, pivotal, delve, dive into, deep
  dive, foster, harness, streamline, holistic, game-changer, game-changing, move the needle, double
  down, tapestry, testament, ever-evolving. Nor navigate, ecosystem, journey, realm or landscape as
  metaphors (a train journey is fine, and so is navigating away from a page in a product). A literal
  use (unlock a door, a test harness) can be marked as allowed: see **The checker**.
- **None of these openers, transitions or stock phrases:** "In today's fast-paced world", "In the
  modern era", "Ultimately", "Fundamentally", "At the end of the day", "It is worth noting", "It is
  important to note", "That said", "Here's the thing", "Let's dive in", "We're excited (thrilled,
  delighted) to share", "a whole new level", "Look no further", "I hope this helps", "Food for
  thought", "What am I missing?".

## Sentence shapes to avoid

Each of these sounds machine-written. The fix is nearly always to make the plain statement and stop.

| Shape | Looks like | Write instead |
| --- | --- | --- |
| Contrastive triad | "It's not X. It's not Y. It's Z." | "It's Z." |
| Elevation formula | "Not just X, but Y", "More than X, it's Y" | Say Y. |
| Rhetorical question as a link | "So what does this mean?", "Why does this matter?", "The result?" | The answer, as a statement. |
| Negation then correction | "It isn't a bug, it's a design decision." | "It's a design decision." |
| Fragments stuck together | "Fast. Simple." "No fluff. Just answers." | One proper sentence. |
| Paired metaphor | "Less a hammer, more a scalpel." | The instruction itself. |
| Applauding your own line | "And that matters." "Which is exactly the point." | Delete it. |
| Significance claim | "What matters more is...", "the thing everyone misses", "plays a key role" | Delete the clause. If it matters, say what it costs in money, risk or time. |
| Validation filler | "Somebody has thought about this properly." | Delete it, or say what follows from it. |
| Announcing the sentence | "Worth flagging:", "To be clear,", "Let me be explicit" | Start with the statement. |
| Candour pat on the back | "It won't catch everything, and we won't pretend it will." | "It won't catch everything." Then say what happens to the ones it misses. |
| Corporate honesty label | "honest trade-off", "being transparent", "let me be straight with you" | State the trade-off. |
| Stacked connectives | "Furthermore,", "Moreover,", "Additionally," opening sentence after sentence | Join the sentences or start with the subject. |

## Words to cut on sight

- **Quietly and silently**, unless you mean actual noise.
- **Deliberately.** If a choice needs a reason, give the reason.
- **"Earns its place"** and the family around it. If something belongs, include it and say nothing.
- **"Read" as interpretation:** "reads as", "reads like", "my read is". Use it only when someone is
  literally reading something.
- **Intensifiers that add nothing:** genuinely, truly, honestly, incredibly. Keep "honestly" only in
  a quote of how someone talks.

## The substitution trap

Removing a banned word must not bring in its cousin. These are not banned, but each usually signals
the same habit: utilise (use), facilitate (help, let), comprehensive (say what it covers), ensure
(check, make sure, or say what happens), "a key feature", various, a range of. The checker lists
them as `LOOK`.

## Write it this way instead

Rules that only say "don't" produce a different kind of filler. Aim for these:

- Concrete beats abstract: name the screen, the field, the amount, the number of clubs.
- Numbers and worked examples instead of adjectives: "£6k over six months", not "a big win".
- Dates written out, UK order: 4 December 2026. Not "yesterday" or "next week" in a document that
  will outlive the week.
- Money and times nobody has to decode: "£80 an hour" (not "£80/ph"), VAT stated once, currency
  with its symbol or code (£, DKK, €), and times with their zone ("9am to 6pm UK time"). If the
  reader is in another time zone, say what that means for them.
- One term per thing. Pick the product's own word and keep it (see **Product wording**).
- Active voice when the actor matters: "The portal sends the email", not "The email is sent".

## Openings, closings and layout

- Start with the point. No scene-setting, and no restating the question before answering it.
- Stop when the point is made. No "Thoughts?" or "Something to consider" at the end. When a meeting
  is needed, propose it directly: "Can we get 30 minutes on this? I'll send an invite."
- No house rule on length: the content sets it. Don't pad to look thorough or compress to look sharp.
- Prose by default. Bullets only for genuinely separate items: steps, options, named things.
- Bold and italics are for real emphasis, and that is rare.
- Headers once a document is long enough that people will scan it. Not on short notes.

## Register

Pick one per piece and keep it:

- **Team:** smart, dry and direct, like a senior peer talking. Internal pages, Slack, tickets, PRs.
- **Client:** warm and human. Contractions, plain words, some personality. The stance is a partner
  on their side of the problem, not an auditor. Soften the stance, never the substance: if a risk
  gets vaguer, the rewrite has failed. "We need to agree X", not "you must do X". No line that scores
  a point after the argument is won.
- **Analysis:** clipped and numbers-forward, like a good investment memo. Commercial analysis, board
  material.

`references/client-voice.md` has the softer guidance for client-facing documents.

## Product wording

Each product has words that must be used one way. `references/products.json` holds them, and the
checker applies a product's rules to any file that mentions the product (or to every file with
`--product <name>`). Today:

- **Veridate:** never "the app" on its own. It is "the mobile app" or "the web portal" every time.
- **Clubmatch:** "admin console" for platform staff and "portal" for club staff and members, never
  "admin portal". The words for clubs, plans, programmes and the rest are in the workspace's domain
  glossary when there is one.

Add a product by adding an entry to the JSON file.

## Before it goes anywhere

1. Rule zero: does it say exactly what the source facts say, with every number and risk intact?
2. Checker run, every `HARD` fixed, every `CUT` and `LOOK` decided?
3. Any of the sentence shapes in the table (the script finds only some)?
4. Does it open on the point and stop when the point is made?
5. Bullets where a paragraph would do? Bold or italics used as decoration?
6. One register throughout, and the right one for the reader?
7. If a client will see it: does it sound like a partner on their side, with every risk still stated
   as plainly as before?

## The checker

Resolve commands relative to this skill directory, wherever installed.

```bash
python3 scripts/check_writing.py <file.html|file.md|file.txt|file.pdf|file.docx> [more files]
python3 scripts/check_writing.py - < draft.txt                # text from stdin (Slack, ticket, email drafts)
python3 scripts/check_writing.py --format html - < page.html  # stdin read as HTML
python3 scripts/check_writing.py --product veridate page.html # force a product's rules
```

It ignores `<script>`, `<style>`, `<code>`, `<pre>`, Markdown code spans and fences, and reads `alt`,
`title`, `aria-label` and `data-caption` text. PDF and Word files are converted to text first (macOS
`textutil` for Word; PDF needs `pdftotext` or the `pypdf` package, and the checker says so when
neither is there). Each finding comes with its line number:

| Level | What it catches | Exit code |
| --- | --- | --- |
| `HARD` | em-dashes, en-dashes outside a number range, emoji, banned words, openers and stock phrases, American spellings, a product's hard wording rules | 1 if any |
| `CUT` | quietly, silently, deliberately, "earns its place", "reads as", "my read", empty intensifiers | 0 |
| `LOOK` | phrases that often start a banned shape, rhetorical questions, stacked connectives, substitution words, metaphor words, spellings that depend on meaning, a spaced hyphen used as a dash, and layout warnings (bold density, bullet share, headings on a short page) | 0 |

Fix every `HARD`. Rewrite every `CUT` unless the word is literal. Look at each `LOOK` and decide.
The script cannot judge meaning, register or whether a list should have been a paragraph, so the
checklist above still needs a read by eye.

**Literal uses.** When a banned word is meant literally (unlock a door, a test harness, a quoted
button label), mark it instead of rewriting around it:

- for the whole file, an HTML or Markdown comment: `<!-- writing-ok: unlock, harness -->`;
- for one element in HTML, `data-writing-ok` on it: `<span data-writing-ok>Unlock door</span>`.

Mention any allowance when reporting the check.

**Publish guard.** `scripts/publish_hook.py` is a Claude Code `PreToolUse` hook. It runs the checker
on a page before it is published as a Claude artifact (`publish_version`, `edit_version`,
`publish_files`) or as a client page (`client-page.sh publish` or `d1-publish`), and blocks the
publish while any `HARD` finding is left. It fails open: if the hook itself breaks, the publish goes
ahead. It is registered in `~/.claude/settings.json`:

```json
{
  "matcher": "mcp__claude-artifacts__publish_version|mcp__claude-artifacts__edit_version|mcp__claude-artifacts__publish_files|Bash",
  "hooks": [{ "type": "command", "command": "python3 ~/.claude/skills/writing-standard/scripts/publish_hook.py" }]
}
```

**Tests.** After changing the checker or the hook, run `python3 -m unittest discover -s tests` from
this skill's folder.

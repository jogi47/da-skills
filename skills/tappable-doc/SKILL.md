---
name: tappable-doc
description: Produce a document as a Tappable-branded PDF in the house format (dark cover with pink glow, numbered pink section headings, Inter type, tappable.co.uk footer), taken from the Clubmatch Club Onboarding overview v6. Use whenever someone asks for a document, write-up, overview, explainer, proposal, handover, release note, triage pack or summary that will go to a client or the Tappable team as a file, or says "Tappable style", "make it a Tappable doc", "house format", "branded PDF", "like the Clubmatch overview". Prefer this over the generic docs, docx and pdf skills for any Tappable or client document, unless they ask for an editable Word or Google file. Not for Statements of Work (Andy's Gilroy template; write-sow handles their text), PBIs, Slack posts or emails.
disable-model-invocation: true
---

# Tappable documents

Every Tappable document looks the same: the format of the Clubmatch Club Onboarding overview
v6 (`references/v6-original.html` is the original page, for reference only). Content is
written as Markdown, and `scripts/build_doc.py` turns it into the styled PDF through headless
Edge. Don't hand-build HTML or restyle anything per document. If the format needs to change,
change `assets/tappable-doc.css` so every future document gets the change.

This is Ryan's Tappable document pack (`references/pack-README.txt` is his original note),
installed from da-skills. Two changes from his copy: the wording rules and their checker come
from the `writing-standard` skill (his `_shared` folder is not kept), and the build finds Chrome
or Edge on macOS as well as Windows. If Ryan sends a new pack, copy its `tappable-doc` folder
over this one, fold anything new in his `_shared/Writing-Standard.md` into `writing-standard`,
and keep those two changes.

This skill owns how a document looks and the few wording rules that apply only to documents.
Everything else about wording lives in `writing-standard`, and this skill does not repeat it.

## 1. Read these first, every time

1. The writing standard, `~/.claude/skills/writing-standard/SKILL.md` (a manual skill: read the
   file; the Skill tool cannot load it). Every word in the document follows it, and its checker runs in
   the build. Client documents use its client register; internal ones its team register.
2. **Document-only wording rules,** on top of the standard:
   - **No negative point the facts don't support.** Every problem, risk, delay or criticism in
     the document (about the client, their data, a third party or our own work) must come from
     the source material or something we checked. Don't infer one, inflate one or add one for
     balance. When unsure, leave it out of the document and raise it with the person asking.
   - This never removes a true risk: a real risk stays, stated as plainly as the standard
     requires.

## 2. Pin down before writing

Ask about anything you can't tell from the request. Don't guess.

- **Audience:** a client or internal. This sets the register and the footer.
- **Where it's saved:** inside the project you are working in, in its scratch or task folder
  (for example `tmp/tasks/<topic>/` in a workspace that has one), so the person can open it.
  On Ryan's Windows machine it is `Documents\Claude\Tappable Projects\<Client>\`. If the
  project isn't clear, ask. Never substitute a project that seems close.
- **Base file name:** "<Client> <Subject>", for example "Clubmatch Club Onboarding Overview".
  Use "Tappable <Subject>" for Tappable's own documents. If the client isn't named, ask. The
  script adds `-vN`.
- **Date and markings:** the date is when this version goes out, so leave it to default
  rather than copying a date from a source document. Use `confidential: yes` for proposals,
  pricing and anything else a client shouldn't forward.
- **Cover or not:** use a cover for anything a client receives or that runs past about two
  pages. Use `cover: no` for short internal notes.

## 3. Write the Markdown

Draft in the scratchpad. The front matter sets the cover. Don't repeat the title as a heading
in the body.

```markdown
---
title: Club Onboarding, Club Info & Club Billing
label: Feature overview for Clubmatch
summary: How clubs will apply to join Clubmatch, set themselves up and pay for their subscription.
audience: client
---

# Overview

Opening paragraph that says what this document covers and why it exists.

## Applying to join

Prose first. Lists only for genuinely separate items.

- Club contact details: name, address and contact email
- Club admin details: the admin's name, email and phone number
```

| Front matter | Meaning |
|---|---|
| `title` | Required. Wrap one or two words in `*asterisks*` to highlight them in yellow on the cover. Keep it to three lines on the cover (about 45 characters). |
| `label` | Small capitals line above the title, such as "Feature overview for Clubmatch" or "Proposal for HudMac". |
| `summary` | One or two sentences under the title, saying what the reader will get from the document. |
| `date` | Defaults to the current month ("October 2026"). |
| `audience` | `client` (default) or `internal`. Internal documents say "Internal only" in the footer. |
| `confidential` | `no` (default) or `yes`, which adds "Confidential" to a client document's footer. |
| `cover` | `yes` (default) or `no`, which gives a compact title block instead of the dark page. |
| `numbers` | `yes` (default) numbers sections 01, 02 and subsections 2.1, 2.2. Use `no` for short notes. |

What the body supports, and how each part renders:

- `# Section` becomes a numbered section with a rule under it. `## Subsection` gets a pink
  "2.1"-style number. `### Minor heading` is plain and unnumbered.
- `- Label: text` bullets show the label in dark ink, so readers can scan them. Use this
  when every item in a list starts with a short name. Don't use it for sentences.
- `1.` lists become numbered steps in black circles. Use them only when the order matters.
- Tables get a black header row and shaded alternate rows. Tables of 12 rows or fewer stay
  on one page. Longer tables split across pages and repeat the header row.
- `{good:Live}`, `{warn:Next sprint}`, `{bad:Rejected}`, `{info:Accepted}`,
  `{neutral:Pending}` and `{dark:Inactive}` become coloured status pills. Choose the colour by
  what the status means, and give the same status the same colour throughout the document.
- `**bold**`, `[links](https://...)`, `inline code` and fenced code blocks all work.
- Raw HTML is shown as plain text, never rendered, so pasted emails or tickets are safe.
- A paragraph holding nothing but an image becomes a numbered figure, with the alt text as
  the caption: `![The jobs dashboard as an admin lands on it](shots/dashboard.png)`. Paths
  are relative to the Markdown file, and a missing file stops the build rather than leaving
  a blank box in the PDF. Web addresses are refused, so save the image locally first. An
  image with text beside it stays an ordinary inline image.
- Add callout markers to point at one spot on a screenshot, as `{number:x,y}` where x and y
  are percentages across and down the image, then write "marker 1" in the prose:
  `![Assign user screen](shots/assign.png){1:72,18}{2:50,64}`. Keep them to a handful per
  image, and check the finished PDF: a marker in the wrong place is worse than none.
- Images are scaled to fit the page. Add `{full}` after one that needs most of a page to be
  readable: `![The whole booking flow](shots/flow.png){full}`.

## 4. Build

The script needs the Python `markdown` package. On a Mac with `uv`, run it through `uv`, which
supplies the package without installing anything globally:

```bash
uv run --with markdown python ~/.claude/skills/tappable-doc/scripts/build_doc.py draft.md --out "<your folder>/Clubmatch <Subject>"
```

On Windows, or anywhere `markdown` is already installed (`pip install markdown`), plain
`python .../build_doc.py ...` works the same.

The script never overwrites anything. It writes the next `<base>-vN.pdf`, and a matching
`<base>-vN.md` holding the source. The cover's version number is the same N.

It first runs the `writing-standard` checker on the Markdown:

- Any **HARD finding stops the build** (exit code 2). Rewrite without changing the meaning and
  run again. A literal use can be allowed with `<!-- writing-ok: word -->` in the Markdown.
- **`check:` lines** are the CUT and LOOK findings. Decide each one as the standard says.
- If `writing-standard` is not installed beside this skill (for example a claude.ai upload of
  this skill alone), the build carries on with a warning and nothing gets checked. Upload both
  skills together.

Inter is bundled in `assets/fonts` (InterVariable.woff2 from the rsms/inter v4.1 tag, under
the SIL Open Font Licence in `Inter-LICENSE.txt`), so builds work offline.
**"Inter is not embedded"** means something has gone wrong and the PDF used Arial instead:
check that the font file is still there. Never send an Arial copy as finished.

The build needs Edge or Chrome. It finds them in the usual install folders on Windows and
macOS (`/Applications/Google Chrome.app` and so on) by itself, otherwise it looks for a
Chromium on the PATH, and if none is installed it stops and says so. Pass `--browser <path>`
for one elsewhere. If there is no browser at all, say the PDF has to be built on a machine
with Edge or Chrome, and hand over the finished Markdown instead.

After changing `build_doc.py` or `assets/tappable-doc.css`, run the tests:

```bash
uv run --with markdown python ~/.claude/skills/tappable-doc/tests/test_images.py
```

They cover figures, callout markers, path resolution and the failure cases, and the last
one builds a real PDF through Edge. Pass `--fast` to skip that one while iterating.

## 5. Check the PDF before sending

Open the PDF with the Read tool and look at every page. Check for:

- A cover title running past three lines. Shorten the title, or move words into the summary.
- A heading stranded at the bottom of a page, or a short table pushed to the next page with a
  big gap above it. Usually a sentence of rewording fixes this. Don't fight the layout with
  extra blank lines.
- Pills with the wrong meaning, a status coloured two ways, or label bullets that should be prose.
- Every callout marker sitting on the thing it names, and every figure caption matching the
  screenshot above it. Coordinates are estimated by eye, so this is the check that catches them.
- A screenshot shrunk too far to read. Give it `{full}`, or crop the source image tighter.
- The writing standard's "Before it goes anywhere" list, read by eye, and the document-only
  rule: every negative point traces back to a fact.

If the Read tool can't render PDF pages on this machine, build again with `--keep-html` and
screenshot the HTML with headless Edge (`--screenshot=out.png --window-size=1000,1500`),
then read that. Don't skip the visual check.

Then send the PDF with SendUserFile if that tool is available, and always give its full path
and version number. Also list any gaps in the content you noticed but didn't change (a
promise with no exclusions, a time-zone problem, a price that doesn't add up). The person asking wants
those raised, not smoothed over.

## Revisions

Edit the latest `-vN.md` (or a copy of it) and build again with the same `--out`. That makes
vN+1 and leaves earlier versions alone.

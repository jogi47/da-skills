"""Build a Tappable-styled PDF from a Markdown file.

The style is the Clubmatch Club Onboarding overview v6 (dark cover with pink glow,
numbered pink section headings, Inter type). Content goes in as Markdown with a short
front-matter block; the script renders HTML and prints it to PDF with headless Edge
(or Chrome), then saves the PDF and a copy of the Markdown as the next -vN pair.

Usage:
    python build_doc.py SOURCE.md --out "C:/path/Client Feature Overview"
    python build_doc.py SOURCE.md --out "..." --keep-html      # also save the HTML, for debugging

Front matter (between --- lines at the top of SOURCE.md):
    title:     required. Wrap a word in *asterisks* to highlight it on the cover.
    label:     small caps line above the title, e.g. "Feature overview for Clubmatch"
    summary:   one or two sentences under the title
    date:      defaults to the current month, e.g. "October 2026"
    audience:  client (default) or internal; internal marks the footer "Internal only"
    confidential: no (default) or yes; adds "Confidential" to a client document's footer
    cover:     yes (default) or no; no gives a compact title block for short notes
    numbers:   yes (default) or no; numbers sections 01, 02 and subsections 2.1, 2.2

Images (screenshots in a review or a walkthrough):
    ![What the reader is looking at](shots/dashboard.png)

    A paragraph holding nothing but an image becomes a numbered figure, with the alt text
    as its caption. Paths are relative to the Markdown file. Add callout markers to point
    at one spot on the screen, as {number:x,y} where x and y are percentages across and
    down the image:

    ![Assign user screen](shots/assign.png){1:72,18}{2:50,64}

    Then write "marker 1" in the text. Add {full} for a screenshot that needs a whole page
    rather than being scaled to fit beside the text.

Exit codes: 0 built, 1 bad input or render failure, 2 writing-standard errors (em-dashes).
"""
import argparse
import datetime
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import markdown
from markdown.treeprocessors import Treeprocessor
import xml.etree.ElementTree as etree

SKILL_DIR = Path(__file__).resolve().parent.parent
ASSETS = SKILL_DIR / "assets"
# style_check.py and Writing-Standard.md: inside this skill (shared/) in the da-skills copy,
# or beside it in skills/_shared as Ryan's original pack lays them out
SHARED = next((p for p in (SKILL_DIR / "shared", SKILL_DIR.parent / "_shared") if p.is_dir()),
              SKILL_DIR / "shared")
BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
]
PILL_KINDS = ("good", "warn", "bad", "info", "neutral", "dark")
KEEP_TABLE_MAX_ROWS = 12  # longer tables may split across pages rather than leave a big gap
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
# {1:72,18} places marker 1 at 72% across and 18% down the image
CALLOUT_RE = re.compile(r"\{(\d{1,2}):\s*(\d{1,3}(?:\.\d+)?)\s*,\s*(\d{1,3}(?:\.\d+)?)\s*\}")
SIZE_RE = re.compile(r"\{(full)\}")


def parse_front_matter(text):
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        sys.exit("Source must start with a front-matter block (--- ... ---) containing at least title:")
    meta, end = {}, None
    for i, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            end = i
            break
        if line.strip() and ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip().lower()] = v.strip().strip('"')
    if end is None:
        sys.exit("Front matter has no closing --- line.")
    if not meta.get("title"):
        sys.exit("Front matter needs a title:")
    return meta, "\n".join(lines[end + 1:])


def lint(source):
    """Runs skills/_shared/style_check.py (the one mechanical checker for Writing-Standard.md).
    Em-dashes are a hard error, as they are banned outright. Everything else is a warning,
    because some words are allowed in a literal sense (navigate a menu, read a document)."""
    sys.path.insert(0, str(SHARED))
    sys.dont_write_bytecode = True  # no __pycache__ litter beside the shared scripts
    try:
        import style_check
    except ImportError:
        return [], [f"style_check.py not found in {SHARED}, so the text was not checked"]
    finally:
        sys.path.pop(0)
    errors, warnings = [], []
    for n, kind, snippet in style_check.check(str(source)):
        (errors if kind == "em-dash" else warnings).append(f"line {n}: {kind} | {snippet}")
    return errors, warnings


def normalise_list_indents(body):
    """Python-Markdown only nests a list indented by 4 spaces, but people (and Claude)
    usually indent sub-bullets by 2, which silently flattens them. Re-indent every list
    item to 4 spaces per level, judged by its indent relative to the items above it."""
    out, stack, fenced = [], [], False
    for line in body.splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
        m = None if fenced else re.match(r"^( *)([-*+]|\d+[.)]) +", line)
        if m:
            ind = len(m.group(1))
            while stack and stack[-1] > ind:
                stack.pop()
            if not stack or stack[-1] < ind:
                stack.append(ind)
            out.append(" " * (4 * (len(stack) - 1)) + line[ind:])
            continue
        if line.strip() and not line.startswith(" "):
            stack = []  # a normal paragraph ends the list
        out.append(line)
    return "\n".join(out)


class NumberedSteps(Treeprocessor):
    """Numbered steps get a real number element before the text, as in v6. A CSS-drawn
    number lands after the text in the PDF's text layer, so copy-paste and screen readers
    got the steps jumbled."""

    def run(self, root):
        for ol in root.iter("ol"):
            n = int(ol.get("start", 1))
            for li in [c for c in ol if c.tag == "li"]:
                body = etree.Element("div")
                body.text, li.text = li.text, None
                for child in list(li):
                    li.remove(child)
                    body.append(child)
                num = etree.SubElement(li, "span", {"class": "olnum"})
                num.text = str(n)
                li.append(body)
                n += 1


class Figures(Treeprocessor):
    """A paragraph holding nothing but an image becomes a numbered <figure>, with the alt
    text as the caption, so a finding ranked anywhere in a document can point at "Figure 3".

    Two jobs beyond that. The src is resolved against the Markdown file's own folder and
    rewritten to an absolute file: URI, because the HTML is rendered from a temp directory
    where a relative path silently resolves to nothing: a blank box in the PDF and no error.
    And trailing {n:x,y} groups become numbered markers positioned over the screenshot, so
    the text can say "marker 2" instead of describing where to look.
    """

    def __init__(self, md, base_dir):
        super().__init__(md)
        self.base = base_dir
        self.n = 0
        self.errors = []

    def _resolve(self, src):
        if re.match(r"^(https?|data|file):", src, re.I):
            if src.lower().startswith(("http:", "https:")):
                self.errors.append(f"{src}: images must be local files, not web addresses. "
                                   "Save it beside the Markdown and point at it.")
            return src
        path = (self.base / src.replace("\\", "/")).resolve()
        if not path.is_file():
            self.errors.append(f"{src}: no such file (looked in {path.parent})")
            return src
        if path.suffix.lower() not in IMAGE_EXT:
            self.errors.append(f"{src}: not an image file type")
        return path.as_uri()

    def _callouts(self, tail):
        """Returns (marker list, full-page flag, leftover text). Leftover means the author
        wrote something after the image that isn't a marker, so it isn't a figure at all."""
        marks, rest = [], tail
        full = bool(SIZE_RE.search(rest))
        rest = SIZE_RE.sub("", rest)
        for m in CALLOUT_RE.finditer(rest):
            num, x, y = m.group(1), float(m.group(2)), float(m.group(3))
            if not (0 <= x <= 100 and 0 <= y <= 100):
                self.errors.append(f"callout {num} at {x},{y}: coordinates are percentages, so 0 to 100")
            marks.append((num, x, y))
        return marks, full, CALLOUT_RE.sub("", rest).strip()

    def run(self, root):
        for parent in root.iter():
            for i, child in enumerate(list(parent)):
                if child.tag != "p" or (child.text or "").strip():
                    continue
                kids = list(child)
                if len(kids) != 1 or kids[0].tag != "img":
                    continue
                img = kids[0]
                marks, full, leftover = self._callouts(img.tail or "")
                if leftover:
                    continue  # text alongside the image: leave it as an ordinary paragraph
                img.tail = None
                img.set("src", self._resolve(img.get("src", "")))
                self.n += 1

                fig = etree.Element("figure", {"class": "full"} if full else {})
                shot = etree.SubElement(fig, "div", {"class": "shot"})
                shot.append(img)
                for num, x, y in marks:
                    mark = etree.SubElement(
                        shot, "span", {"class": "cal", "style": f"left:{x:g}%; top:{y:g}%"})
                    mark.text = num
                cap = etree.SubElement(fig, "figcaption")
                num_el = etree.SubElement(cap, "span", {"class": "fignum"})
                num_el.text = f"Figure {self.n}."
                num_el.tail = " " + (img.get("alt") or "").strip()
                parent[i] = fig


def make_md(base_dir=None):
    md = markdown.Markdown(
        extensions=["tables", "sane_lists", "smarty", "fenced_code"],
        extension_configs={"smarty": {"smart_dashes": False, "smart_ellipses": False}},
    )
    # Raw HTML in the source is shown as text, never rendered: content can include pasted
    # client emails or notes, and nothing in a document needs hand-written HTML.
    md.preprocessors.deregister("html_block")
    md.inlinePatterns.deregister("html")
    md.treeprocessors.register(NumberedSteps(md), "numbered_steps", 15)  # after inline (20)
    # Front-matter values are converted with their own Markdown instance, which passes no
    # base_dir, so figure numbering is never advanced by a title or a summary line.
    md.figures = None
    if base_dir is not None:
        md.figures = Figures(md, base_dir)
        md.treeprocessors.register(md.figures, "figures", 16)  # before numbered_steps (15)
    return md


def inline(md, text):
    """Front-matter values get the same quotes, escaping and *highlight* as the body."""
    md.reset()
    out = md.convert(text).strip()
    return re.sub(r"^<p>(.*)</p>$", r"\1", out, flags=re.S)


def number_headings(body_html, numbered):
    h1n, h2n = 0, 0

    # One pass in document order, so each 2.1 belongs to the section above it
    def heading(m):
        nonlocal h1n, h2n
        level, text = m.group(1), m.group(2)
        if level == "1":
            h1n, h2n = h1n + 1, 0
            num = f'<div class="num">{h1n:02d}</div>' if numbered else ""
            return f'<section class="h1">{num}<h1>{text}</h1></section>'
        h2n += 1
        # An h2 before any h1 has nothing to hang a number on, so it goes unnumbered
        num = f'<span class="n">{h1n}.{h2n}</span>' if numbered and h1n else ""
        return f"<h2>{num}{text}</h2>"

    return re.sub(r"<h([12])>(.*?)</h\1>", heading, body_html, flags=re.S)


def decorate(body_html):
    # {good:Active} style status pills, coloured by meaning rather than by word
    body_html = re.sub(
        r"\{(" + "|".join(PILL_KINDS) + r"):([^{}<]+)\}",
        lambda m: f'<span class="pill p-{m.group(1)}">{m.group(2).strip()}</span>',
        body_html,
    )
    # "Label: rest" list items get the label in ink colour for scanning, as in v6.
    # Short labels only, and not "9:30", so ordinary sentences with a colon are left alone.
    # The colon must have text after it on the same line: a lead-in to sub-bullets isn't a label.
    body_html = re.sub(
        r"<li>(\s*<p>)?([^<:]{1,60}?[^\d<:]):(?=[ \t]+\S)",
        lambda m: (f'<li>{m.group(1) or ""}<span class="lbl">{m.group(2)}</span>:'
                   if len(m.group(2).split()) <= 6 else m.group(0)),
        body_html,
    )

    def table(m):
        rows = m.group(0).count("<tr>") - 1
        cls = ' class="keep"' if rows <= KEEP_TABLE_MAX_ROWS else ""
        return f"<table{cls}>" + m.group(0)[len("<table>"):]

    return re.sub(r"<table>.*?</table>", table, body_html, flags=re.S)


def font_css():
    """Bundled Inter if present (works offline, no surprises), else Google Fonts like v6."""
    weights = {"regular": 400, "medium": 500, "semibold": 600, "bold": 700}
    faces = []
    for f in sorted((ASSETS / "fonts").glob("Inter*")):
        if f.suffix.lower() not in (".woff2", ".ttf", ".otf"):
            continue
        fmt = {"woff2": "woff2", "ttf": "truetype", "otf": "opentype"}[f.suffix.lower()[1:]]
        name = f.stem.lower()
        if "italic" in name:
            continue
        weight = "100 900" if ("variable" in name or "[" in name) else weights.get(name.split("-")[-1], None)
        if weight is None:
            continue
        faces.append(f'@font-face {{ font-family:Inter; src:url("{f.as_uri()}") format("{fmt}"); font-weight:{weight}; }}')
    if faces:
        return "<style>" + "\n".join(faces) + "</style>", True
    return ('<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" '
            'rel="stylesheet">'), False


def css_string(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def build_html(meta, body, version, base_dir):
    md = make_md(base_dir)
    fm = make_md()  # front matter: no figures, so a title can't advance the figure count
    numbered = meta.get("numbers", "yes").lower() not in ("no", "false")
    cover = meta.get("cover", "yes").lower() not in ("no", "false")
    internal = meta.get("audience", "client").lower() == "internal"

    md.reset()
    body_html = decorate(number_headings(md.convert(normalise_list_indents(body)), numbered))
    if md.figures.errors:
        for e in md.figures.errors:
            print(f"ERROR: image: {e}")
        sys.exit("Fix the images and run again. A missing image renders as a blank box, "
                 "so the build stops rather than producing one.")
    title_html = inline(fm, meta["title"])
    plain_title = html.unescape(re.sub(r"<[^>]+>", "", title_html))
    date = meta.get("date") or datetime.date.today().strftime("%B %Y")
    meta_line = f"Prepared by Tappable  |  {date}  |  Version {version}" + ("  |  Internal" if internal else "")
    confidential = meta.get("confidential", "no").lower() in ("yes", "true")
    footer = ("Tappable  |  Internal only" if internal
              else "Tappable  |  Confidential  |  tappable.co.uk" if confidential
              else "Tappable  |  tappable.co.uk")

    head_block = (
        f'<div class="eyebrow">{inline(fm, meta["label"])}</div>' if meta.get("label") else ""
    ) + f'<h1 class="title">{title_html}</h1>' + (
        f'<p class="sub">{inline(fm, meta["summary"])}</p>' if meta.get("summary") else ""
    ) + f'<div class="meta">{html.escape(meta_line)}</div>'
    mark = (ASSETS / "tappable-mark.svg").read_text(encoding="utf-8")
    brand = f'<div class="brand">{mark}<span>tappable</span></div>'
    if cover:
        top = f'<div class="cover">{brand}{head_block}</div>'
        first_page = "@page :first { margin:0; @bottom-left { content:none } @bottom-right { content:none } @top-left { content:none } }"
    else:
        top = f'<div class="titleblock">{brand}{head_block}</div>'
        first_page = "@page :first { @top-left { content:none } }"

    margin_font = "font:500 8.5pt Inter, Arial, sans-serif; color:#64676A;"
    page_css = f"""@page {{ size:A4; margin:22mm 20mm 20mm 20mm;
  @bottom-left {{ content:{css_string(footer)}; {margin_font} }}
  @bottom-right {{ content:counter(page); {margin_font} font-weight:600; }}
  @top-left {{ content:{css_string(plain_title)}; {margin_font} }}
}}
{first_page}"""
    fonts, bundled = font_css()
    # CSP: no scripts at all, and only local files or Google Fonts may load
    csp = ("default-src 'none'; script-src 'none'; img-src file: data:; "
           "style-src 'unsafe-inline' https://fonts.googleapis.com; font-src file: https://fonts.gstatic.com")
    doc = f"""<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{csp}">
<title>{html.escape(plain_title)}</title>
{fonts}
<style>{(ASSETS / "tappable-doc.css").read_text(encoding="utf-8")}
{page_css}</style></head><body>
{top}
<main>
{body_html}
</main>
</body></html>"""
    return doc, bundled


def next_version(out_dir, base):
    pat = re.compile(r"^" + re.escape(base) + r"[ -]v(\d+)\.(pdf|md)$", re.IGNORECASE)
    found = [int(m.group(1)) for f in out_dir.iterdir() if (m := pat.match(f.name))]
    return max(found, default=0) + 1


def find_browser(explicit):
    for b in ([explicit] if explicit else []) + BROWSERS:
        if b and Path(b).exists():
            return b
    # Off this PC (the claude.ai copy of the skill), look for a Chromium on the PATH
    for name in ("msedge", "google-chrome", "chromium", "chromium-browser", "chrome"):
        if found := shutil.which(name):
            return found
    sys.exit("No Edge or Chrome found. Pass --browser with the path to msedge.exe or chrome.exe.")


def render_pdf(browser, html_path, pdf_path, work):
    cmd = [
        browser, "--headless", "--disable-gpu", "--no-first-run", "--disable-extensions",
        "--no-pdf-header-footer", f"--user-data-dir={work / 'profile'}",
        # Scripts are blocked by the page's CSP tag instead of --blink-settings=scriptEnabled=false,
        # which stops Edge printing at all. Gives web fonts time to load before printing:
        "--virtual-time-budget=15000",
        f"--print-to-pdf={pdf_path}", html_path.as_uri(),
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    # Edge hands back straight away and writes the PDF a few seconds later, so wait until
    # the file exists and has stopped growing
    last = -1
    for _ in range(120):
        size = pdf_path.stat().st_size if pdf_path.exists() else 0
        if size > 0 and size == last:
            return
        last = size
        time.sleep(0.5)
    sys.exit("The browser did not produce a PDF. Try again with --keep-html and open the HTML to check it.")


def check_pdf(pdf_path):
    notes = []
    try:
        from pypdf import PdfReader
        notes.append(f"{len(PdfReader(str(pdf_path)).pages)} pages")
    except Exception:
        pass
    # Skia names embedded fonts in plain text, so a missing Inter shows up as no match
    if b"Inter" not in pdf_path.read_bytes():
        notes.append("WARNING: Inter is not embedded, so the PDF fell back to Arial. "
                     "Check the internet connection or bundle Inter in assets/fonts.")
    return notes


def main():
    ap = argparse.ArgumentParser(description="Build a Tappable-styled PDF from Markdown.")
    ap.add_argument("source", type=Path, help="Markdown file with front matter")
    ap.add_argument("--out", required=True, help='Output path without version or extension, e.g. "C:/x/Clubmatch Billing Overview"')
    ap.add_argument("--browser", help="Path to msedge.exe or chrome.exe (auto-detected if omitted)")
    ap.add_argument("--keep-html", action="store_true", help="Also save the rendered HTML next to the PDF")
    ap.add_argument("--no-lint", action="store_true", help="Skip the writing-standard check (not recommended)")
    a = ap.parse_args()
    # The Windows console can't show every character in a quoted snippet; never crash on one
    sys.stdout.reconfigure(errors="replace")

    text = a.source.read_text(encoding="utf-8")
    meta, body = parse_front_matter(text)

    if not a.no_lint:
        errors, warnings = lint(a.source)
        for w in warnings:
            print(f"check: {w}")
        if errors:
            for e in errors:
                print(f"ERROR: {e}")
            print("Fix the em-dashes (Writing-Standard.md bans them) and run again.")
            sys.exit(2)

    out_base = Path(a.out)
    out_dir = out_base.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    version = next_version(out_dir, out_base.name)
    stem = f"{out_base.name}-v{version}"
    pdf_path, md_path = out_dir / f"{stem}.pdf", out_dir / f"{stem}.md"

    doc, bundled = build_html(meta, body, version, a.source.resolve().parent)
    if not bundled:
        print("note: Inter is not bundled, loading it from Google Fonts (needs internet)")

    work = Path(tempfile.mkdtemp(prefix="tappable-doc-"))
    try:
        html_path = work / "doc.html"
        html_path.write_text(doc, encoding="utf-8")
        tmp_pdf = work / "doc.pdf"
        render_pdf(find_browser(a.browser), html_path, tmp_pdf, work)
        shutil.copyfile(tmp_pdf, pdf_path)
        if a.keep_html:
            shutil.copyfile(html_path, out_dir / f"{stem}.html")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if a.source.resolve() != md_path.resolve():
        shutil.copyfile(a.source, md_path)

    print(f"built: {pdf_path}")
    print(f"source: {md_path}")
    for n in check_pdf(pdf_path):
        print(n)


if __name__ == "__main__":
    main()

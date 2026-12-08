#!/usr/bin/env python3
"""Check text against the writing standard (the mechanical rules).

Usage:
  check_writing.py [--product NAME] [--format html|md|text] <file|-> [more files]

Files: .html/.htm, .md, .txt, .pdf (needs pdftotext or pypdf), .docx/.doc/.rtf/.odt (needs macOS
textutil). "-" reads stdin; its format is guessed from the text unless --format is given.

Product rules live in ../references/products.json. A product's rules apply to a file that mentions
the product, or to every file when --product NAME is given (--veridate is kept as an alias).

Reads the visible prose only: <script>, <style>, <code> and <pre> blocks, HTML tags, Markdown code
fences and code spans are skipped, and HTML entities are decoded first (so &mdash; is caught).
Literal uses can be allowed with <!-- writing-ok: word, phrase --> (whole file) or a data-writing-ok
attribute on an HTML element (that element's text is skipped).

Reports a count per file, then each finding as  L<line>  LEVEL  rule: "match"  -- context

  HARD  must be fixed; exit code 1 if any
  CUT   rewrite unless the word is literal
  LOOK  a second look: often a banned shape, a metaphor or a layout habit, sometimes fine

Exit code 2 when a file cannot be read. The script cannot judge meaning, register or layout fully;
the SKILL.md checklist still needs a read by eye.
"""
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
PRODUCTS_FILE = SKILL_DIR / "references" / "products.json"

# ----------------------------------------------------------------------------- rule tables

BANNED_WORDS = [
    r"leverag(?:e|es|ed|ing)", r"elevat(?:e|es|ed|ing)", r"unlock(?:s|ed|ing)?", r"unleash(?:es|ed|ing)?",
    r"empower(?:s|ed|ing|ment)?", r"robust(?:ly|ness)?", r"seamless(?:ly)?", r"cutting-edge", r"world-class",
    r"rocket fuel", r"synerg(?:y|ies|istic)", r"crucial(?:ly)?", r"vital(?:ly)?", r"pivotal",
    r"delv(?:e|es|ed|ing)", r"div(?:e|es|ing) into", r"deep[- ]dives?", r"foster(?:s|ed|ing)?",
    r"harness(?:es|ed|ing)?", r"streamlin(?:e|es|ed|ing)", r"holistic(?:ally)?", r"game[- ]changers?",
    r"game[- ]changing", r"mov(?:e|es|ed|ing) the needle", r"doubl(?:e|es|ed|ing) down",
    r"tapestr(?:y|ies)", r"testament", r"ever-evolving", r"vibrant",
]

# Banned at the start of a sentence, clause or list item.
BANNED_OPENERS = [
    r"in today's fast-paced world", r"in the modern era", r"ultimately", r"fundamentally",
    r"at the end of the day", r"it is worth noting", r"it's worth noting", r"it is important to note",
    r"it's important to note", r"that said",
]

# Banned anywhere.
BANNED_PHRASES = [
    r"here's the thing", r"here is the thing", r"let's dive in", r"dive in",
    r"(?:we're|we are|i'm|i am) (?:so |really )?(?:excited|thrilled|delighted) to (?:share|announce|introduce|unveil|present)",
    r"a whole new level", r"look no further", r"i hope this helps", r"food for thought",
    r"what am i missing\?", r"in the spirit of transparency", r"let me be straight with you",
    r"great question", r"good question", r"(?:you're|you are) (?:absolutely|completely|totally) right",
]

# American spelling -> UK, matched as whole words. Kept to forms whose UK spelling is not in doubt.
US_SPELLINGS = {
    r"(organi|recogni|analy|priori|minimi|maximi|optimi|summari|customi|initiali|normali|authori|finali|"
    r"standardi|utili|categori|emphasi|reali|apologi|synchroni|visuali|locali|memori|characteri|speciali|"
    r"critici|stabili|saniti|capitali|digiti|itemi|personali)z(e|es|ed|ing|ation|ations|er|ers)":
        "use -ise / -isation",
    r"analyz(e|es|ed|ing|er|ers)": "analyse",
    r"(behavior|favor|honor|labor|neighbor|flavor|humor|rumor|harbor|vapor|endeavor|savior)(s|ed|ing|al|ally|able|ite|ites)?":
        "-our",
    r"color(s|ed|ing|ful|less)?": "colour",
    r"(center|theater|fiber|liter|caliber)(s|ed|ing)?": "-re",
    r"(label|cancel|travel|model|level|signal|total|channel|fuel|marvel|tunnel)(ed|ing|er|ers)":
        "double the l (labelled, cancelled)",
    r"(defense|offense|pretense)s?": "-ence",
    r"catalog(s|ed|ing)?": "catalogue",
    r"gray(s|ed|ish)?": "grey",
    r"enrollments?": "enrolment",
    r"fulfill(s|ment)?": "fulfil / fulfilment",
    r"aluminum": "aluminium",
    r"mold(s|ed|ing)?": "mould",
    r"plow(s|ed|ing)?": "plough",
    r"pajamas": "pyjamas",
}

# Spellings that depend on meaning: flag for a look, never as hard.
US_SPELLINGS_LOOK = {
    r"programs?": "UK: programme, except a computer program",
    r"licenses?": "UK noun: licence (verb: license)",
    r"practices?": "UK verb: practise (noun: practice)",
    r"dialogs?": "UK: dialogue, except a dialog box in software",
    r"toward": "UK: towards",
    r"meters?": "UK: metre for length (meter is a measuring device)",
}

# Any other -ize word the table above does not list. Words that end in -size or -prize are UK too.
GENERIC_IZE = re.compile(r"\b[a-z]{3,}iz(?:e|es|ed|ing|ation|ations)\b", re.I)
IZE_OK = re.compile(r"(?:size|sized|sizes|sizing|prize|prizes|prized|seize|seized|seizes|seizing)$", re.I)

CUT_WORDS = [
    (r"quietly", "quietly: cut unless it means actual noise"),
    (r"silent(?:ly)?", "silently: cut unless it means actual noise"),
    (r"deliberate(?:ly)?", "deliberately: give the reason instead"),
    (r"earns? (?:its|their|a) place|earned (?:its|their|a) place", "\"earns its place\": include it and say nothing"),
    (r"reads (?:as|like)|read (?:as|like)", "\"read\" as interpretation: say what it is or how it appears"),
    (r"my read(?: is)?|our (?:current )?read", "\"my read\": say what you think plainly"),
    (r"genuinely|truly|incredibly|honestly", "empty intensifier: cut it, or keep it only in a quote"),
]

LOOK_PHRASES = [
    (r"\bnot just\b", "elevation formula (\"not just X, but Y\"): say Y"),
    (r"\bmore than (?:just )?an? \w+[^.?!]{0,40}, (?:it's|it is)\b", "elevation formula (\"more than X, it's Y\"): say Y"),
    (r"\b(?:isn't|is not|wasn't|was not|aren't|are not)\b[^.?!]{1,60}, (?:it's|it is|they're|they are)\b",
     "negation then correction: state the positive"),
    (r"\bit's not\b[^.?!]{0,40}[.!] it's not\b", "contrastive triad"),
    (r"\bso what\b[^.?!]*\?", "rhetorical question as a link: state the answer"),
    (r"\b(?:why|what|how) (?:does|do|did|is|would) (?:this|that|it|all this|all of this) (?:matter|mean)\b[^?.!]*\?",
     "rhetorical question as a link: state the answer"),
    (r"(?:^|[.!?:]\s+)the (?:result|answer|catch|upshot|kicker|twist|outcome|fix|good news|bad news)\?",
     "rhetorical question as a link: state the answer"),
    (r"(?:^|[.!?]\s+)(?:furthermore|moreover|additionally|in addition),", "stacked connective: join the sentences or start with the subject"),
    (r"\b(?:less|more) an? \w+, (?:less|more) an? \w+", "paired metaphor"),
    (r"\band that matters\b|\bwhich is exactly the point\b|\bthat's the point\b", "applauding your own line"),
    (r"\bwhat matters (?:more|most)\b|\bthe thing everyone misses\b", "significance claim"),
    (r"\bplays? an? (?:key|central|important|major|critical|significant) role\b", "significance claim: say what it does"),
    (r"\bworth flagging\b|\bto be clear\b|\blet me be explicit\b|\bworth mentioning\b", "announcing the sentence"),
    (r"\bwon't pretend\b|\bwe won't pretend\b", "candour pat on the back"),
    (r"\bhonest trade-?off\b|\bbeing transparent\b", "corporate honesty label: state the trade-off"),
    (r"\bthoughts\?|\bsomething to consider\b|\bwhat do you think\?", "closing filler: stop when the point is made"),
    (r"\bthought about this properly\b", "validation filler"),
    (r"\b[A-Z][a-z]+\. [A-Z][a-z]+\.(?=\s|$)", "fragments stuck together? (\"Fast. Simple.\")"),
    (r"\bnavigat(?:e|es|ed|ing|ion)\b", "navigate: fine for leaving a page, not as a metaphor"),
    (r"\becosystems?\b|\bjourneys?\b|\brealms?\b|\blandscapes?\b", "metaphor word? fine only when literal"),
    (r"\butili[sz](?:e|es|ed|ing|ation)\b", "substitution word: use"),
    (r"\bfacilitat(?:e|es|ed|ing|ion)\b", "substitution word: help, let, run"),
    (r"\bcomprehensive\b", "substitution word: say what it covers"),
    (r"\bensur(?:e|es|ed|ing)\b", "substitution word: check, make sure, or say what happens"),
    (r"\ba key (?:feature|part|benefit|driver|factor|step)\b", "substitution word: say why it matters"),
    (r"\bvarious\b|\ba range of\b|\bmyriad\b|\bplethora\b", "vague quantity: name them or count them"),
    (r"\bessential\b|\bunderscor(?:e|es|ed|ing)\b|\bshowcas(?:e|es|ed|ing)\b|\bboasts?\b", "puffed-up word: say it plainly"),
    (r"\bat its core\b|\bwhen it comes to\b|\bwhether you're\b|\bfeel free to\b|\bdon't hesitate to\b",
     "stock phrase: start with the statement"),
    (r"\b(?:serv(?:e|es|ed|ing)|stand(?:s|ing)?|stood) as\b|\bacts as an?\b", "copula dodge: say \"is\""),
    (r", (?:highlighting|underscoring|reflecting|showcasing|emphasi[sz]ing|demonstrating|signall?ing|ensuring)\b",
     "trailing -ing phrase: cut it, or make it a sentence that says who does what"),
    (r"\bexperts (?:say|believe|agree|suggest)\b|\b(?:studies|research) (?:shows?|suggests?)\b|\bmany (?:believe|argue)\b",
     "vague attribution: name the source or drop the claim"),
    (r"\benhanc(?:e|es|ed|ing|ement)\b", "substitution word: say what gets better and by how much"),
    (r"\bin order to\b", "\"in order to\": use \"to\""),
    (r"\b(?:may|might|could) (?:potentially|possibly|perhaps)\b", "stacked hedge: keep one"),
    (r"(?:^|[.!?]\s+)(?:in conclusion|in summary|to summari[sz]e|all in all|overall),",
     "generic conclusion: stop when the point is made"),
    (r"\blet me know if\b|\bhappy to help\b", "chatbot phrase: cut it"),
    (r"\b(?:substrate|wedge|vector|nexus|primitives?|scaffolding|paradigm|ratchet|north star|flywheel)s?\b",
     "abstract metaphor noun: say the concrete thing, unless it is literal"),
    (r"→|(?<=\S) -> (?=\S)", "arrow in prose: write the sentence (\"then\", \"leads to\")"),
    (r"[“”‘’]", "curly quote: use straight quotes"),
    (r"(?<=\S) -{2,3} (?=\S)", "double hyphen used as a dash: use a colon, comma or two sentences"),
    (r"(?<=[A-Za-z,]) - (?=[A-Za-z])", "spaced hyphen used as a dash? use a colon, comma or two sentences"),
]

EMOJI = re.compile(
    "[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0001F900-\U0001F9FF\U00002B00-\U00002BFF️]"
)

# ----------------------------------------------------------------------------- products


def load_products():
    try:
        return json.loads(PRODUCTS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


# ----------------------------------------------------------------------------- reading files


def read_source(path, fmt=None):
    """Return (text, kind) where kind is html, md or text. Raises ValueError when unreadable."""
    if path == "-":
        raw = sys.stdin.read()
        return raw, fmt or guess_kind(raw, "")
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix == ".pdf":
        return pdf_text(p), "text"
    if suffix in (".docx", ".doc", ".rtf", ".odt"):
        return office_text(p), "text"
    raw = p.read_text(encoding="utf-8")
    return raw, fmt or guess_kind(raw, suffix)


def guess_kind(raw, suffix):
    if suffix in (".html", ".htm") or raw.lstrip().lower().startswith(("<!doctype", "<html")):
        return "html"
    if suffix in (".md", ".markdown") or (not suffix and re.search(r"</?(?:p|div|span|h[1-6]|li|table)\b", raw) is None):
        return "md"
    if re.search(r"</?(?:p|div|span|h[1-6]|li|table)\b", raw):
        return "html"
    return "text"


def pdf_text(p):
    if shutil.which("pdftotext"):
        return subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, text=True, check=True).stdout
    try:
        import pypdf  # type: ignore
    except ImportError:
        raise ValueError("cannot read PDF: install poppler (pdftotext) or the pypdf package, "
                         "or check the Markdown or HTML source instead")
    reader = pypdf.PdfReader(str(p))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def office_text(p):
    if not shutil.which("textutil"):
        raise ValueError("cannot read Word files without macOS textutil; export the text and check that")
    return subprocess.run(["textutil", "-convert", "txt", "-stdout", str(p)],
                          capture_output=True, text=True, check=True).stdout


# ----------------------------------------------------------------------------- text extraction


def _blank(match):
    """Replace a skipped region with as many newlines as it held, so line numbers stay right."""
    return "\n" * match.group(0).count("\n")


def allowances(raw):
    """Words and phrases a <!-- writing-ok: a, b --> comment allows in this file."""
    found = []
    for m in re.finditer(r"<!--\s*writing-ok:\s*(.*?)-->", raw, re.S | re.I):
        found += [t.strip().lower() for t in m.group(1).split(",") if t.strip()]
    return found


def visible_lines(raw, kind):
    text = raw
    if kind == "html":
        text = re.sub(r"<!--.*?-->", _blank, text, flags=re.S)
        for tag in ("script", "style", "code", "pre"):
            text = re.sub(rf"<{tag}\b.*?</{tag}>", _blank, text, flags=re.S | re.I)
        text = re.sub(r"<(\w+)\b[^>]*\bdata-writing-ok\b[^>]*>.*?</\1\s*>", _blank, text, flags=re.S | re.I)
        # Keep the text of title, alt, caption and label attributes: they are prose people read.
        text = re.sub(
            r"<[^>]*>",
            lambda m: " ".join(re.findall(r'(?:alt|title|data-caption|aria-label)="([^"]*)"', m.group(0)))
            + "\n" * m.group(0).count("\n"),
            text,
            flags=re.S,
        )
        text = html.unescape(text)
    elif kind == "md":
        text = re.sub(r"<!--.*?-->", _blank, text, flags=re.S)
        text = re.sub(r"```.*?```", _blank, text, flags=re.S)
        text = re.sub(r"~~~.*?~~~", _blank, text, flags=re.S)
        text = re.sub(r"`[^`\n]*`", " ", text)
        text = re.sub(r"\]\([^)]*\)", "]", text)  # Markdown link targets
        text = re.sub(r"^[ \t]*\|?(?:[ \t]*:?-{3,}:?[ \t]*\|)+(?:[ \t]*:?-{3,}:?[ \t]*)?$", "", text, flags=re.M)
        text = html.unescape(text)
    return text.split("\n")


# ----------------------------------------------------------------------------- checks


def check_line(line, product_rules=()):
    found = []

    def add(level, rule, match):
        found.append((level, rule, match))

    for _ in re.finditer("—", line):
        add("HARD", "em-dash: use a colon, comma, semicolon, brackets or two sentences", "—")
    for m in re.finditer("–", line):
        before, after = line[: m.start()].rstrip(), line[m.end():].lstrip()
        if not (before[-1:].isdigit() and after[:1].isdigit()):
            add("HARD", "en-dash outside a number range", "–")
    for m in EMOJI.finditer(line):
        add("HARD", "emoji", m.group(0))
    for pattern in BANNED_WORDS:
        for m in re.finditer(rf"\b{pattern}\b", line, re.I):
            add("HARD", "banned word", m.group(0))
    for pattern in BANNED_OPENERS:
        for m in re.finditer(rf"(?:^|[.!?:;]\s+|^\s*[-*]\s+|\(\s*)({pattern})\b", line, re.I):
            add("HARD", "banned opener or transition", m.group(1))
    for pattern in BANNED_PHRASES:
        for m in re.finditer(rf"\b{pattern}", line, re.I):
            add("HARD", "banned stock phrase", m.group(0))
    hard_spellings = set()
    for pattern, uk in US_SPELLINGS.items():
        for m in re.finditer(rf"\b{pattern}\b", line, re.I):
            add("HARD", f"American spelling ({uk})", m.group(0))
            hard_spellings.add(m.group(0).lower())
    for rule in product_rules:
        for m in re.finditer(rule["pattern"], line, re.I):
            add(rule["level"], rule["rule"], m.group(0))

    for pattern, rule in CUT_WORDS:
        for m in re.finditer(rf"\b(?:{pattern})\b", line, re.I):
            add("CUT", rule, m.group(0))

    for pattern, rule in LOOK_PHRASES:
        flags = 0 if "[A-Z]" in pattern else re.I
        for m in re.finditer(pattern, line, flags):
            add("LOOK", rule, m.group(0).strip())
    for pattern, note in US_SPELLINGS_LOOK.items():
        for m in re.finditer(rf"\b{pattern}\b", line, re.I):
            add("LOOK", f"spelling depends on meaning ({note})", m.group(0))
    for m in GENERIC_IZE.finditer(line):
        word = m.group(0)
        if word.lower() not in hard_spellings and not IZE_OK.search(word):
            add("LOOK", "-ize spelling? UK uses -ise, except a few words such as size and prize", word)
    return found


def layout_findings(raw, kind, lines):
    """File-level habits: bold used as decoration, bullets instead of prose, headings on a short note."""
    words = sum(len(re.findall(r"[A-Za-z]+(?:'[a-z]+)?", line)) for line in lines)
    if kind == "html":
        bold = len(re.findall(r"<(?:b|strong)\b", raw, re.I))
        items = len(re.findall(r"<li\b", raw, re.I))
        paras = len(re.findall(r"<p\b", raw, re.I))
        heads = len(re.findall(r"<h[1-6]\b", raw, re.I))
    elif kind == "md":
        bold = len(re.findall(r"\*\*[^*\n]+\*\*|__[^_\n]+__", raw))
        items = len(re.findall(r"^\s*(?:[-*+]|\d+[.)])\s+", raw, re.M))
        blocks = [b for b in re.split(r"\n\s*\n", raw) if b.strip()]
        paras = sum(1 for b in blocks if not re.match(r"\s*(?:[-*+]|\d+[.)]|#|\||```|<)", b))
        heads = len(re.findall(r"^#{1,6}\s", raw, re.M))
    else:
        return []
    found = []
    if bold >= 4 and words and bold * 100 / words > 1.5:
        found.append(("LOOK", f"layout: {bold} bold spans in {words} words; keep bold for real emphasis", "bold"))
    if items >= 8 and items > 2 * max(paras, 1):
        found.append(("LOOK", f"layout: {items} list items against {paras} paragraphs; use prose unless the items are separate", "bullets"))
    if heads >= 3 and words < 300:
        found.append(("LOOK", f"layout: {heads} headings in {words} words; a short piece needs none", "headings"))
    return found


def title_case_heading(line, proper_nouns):
    """True for a Markdown heading that capitalises every longer word after the first."""
    m = re.match(r"\s*#{1,6}\s+(.*)", line)
    if not m:
        return False
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", m.group(1))[1:]
    longer = [w for w in words if len(w) >= 4 and w.lower() not in proper_nouns and not w.isupper()]
    return len(longer) >= 2 and all(w[0].isupper() for w in longer)


def _allowed(match, allowed):
    m = match.lower()
    return any(t in m or m in t for t in allowed)


def check_text(raw, kind, products=(), product_table=None):
    """Return findings as (line, level, rule, match, context). Line 0 is a file-level finding."""
    table = load_products() if product_table is None else product_table
    rules = []
    for name, spec in table.items():
        if name in products or re.search(spec.get("detect", name), raw, re.I):
            rules += spec.get("rules", [])
    allowed = allowances(raw)
    lines = visible_lines(raw, kind)
    findings = []
    for number, line in enumerate(lines, start=1):
        for level, rule, match in check_line(line, rules):
            if allowed and _allowed(match, allowed):
                continue
            context = re.sub(r"\s+", " ", line).strip()
            findings.append((number, level, rule, match, context[:110]))
        if kind == "md" and title_case_heading(line, {name.lower() for name in table}):
            findings.append((number, "LOOK", "title case heading: use sentence case", line.strip(),
                             line.strip()[:110]))
    for level, rule, match in layout_findings(raw, kind, lines):
        findings.append((0, level, rule, match, ""))
    return findings


def check_file(path, products=(), fmt=None):
    raw, kind = read_source(path, fmt)
    return check_text(raw, kind, products)


# ----------------------------------------------------------------------------- command line

ORDER = {"HARD": 0, "CUT": 1, "LOOK": 2}


def report(path, findings, out=sys.stdout):
    findings = sorted(findings, key=lambda f: (ORDER[f[1]], f[0]))
    counts = {level: sum(1 for f in findings if f[1] == level) for level in ORDER}
    print(f"{path}: {counts['HARD']} HARD, {counts['CUT']} CUT, {counts['LOOK']} LOOK", file=out)
    for number, level, rule, match, context in findings:
        where = f"L{number}" if number else "file"
        print(f"  {where:<6} {level:<4}  {rule}: \"{match}\"  -- {context}", file=out)
    return counts["HARD"]


def main(args):
    products, fmt, paths = [], None, []
    it = iter(args)
    for a in it:
        if a == "--veridate":
            products.append("veridate")
        elif a == "--product":
            products.append(next(it, "").lower())
        elif a == "--format" or a.startswith("--format="):
            value = a.split("=", 1)[1] if "=" in a else next(it, "")
            fmt = {"markdown": "md", "txt": "text"}.get(value, value)
        elif a.startswith("--product="):
            products.append(a.split("=", 1)[1].lower())
        elif a in ("-h", "--help"):
            print(__doc__)
            return 0
        else:
            paths.append(a)
    if fmt and fmt not in ("html", "md", "text"):
        print(f"--format must be html, md or text, not {fmt}", file=sys.stderr)
        return 2
    if not paths:
        print(__doc__)
        return 2
    hard, unreadable = 0, False
    for path in paths:
        try:
            findings = check_file(path, products, fmt)
        except (OSError, ValueError, subprocess.CalledProcessError) as e:
            print(f"{path}: not checked: {e}", file=sys.stderr)
            unreadable = True
            continue
        hard += report("stdin" if path == "-" else path, findings)
    if unreadable:
        return 2
    return 1 if hard else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

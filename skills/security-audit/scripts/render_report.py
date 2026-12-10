#!/usr/bin/env python3
"""Render a security audit's report.md into a self-contained report.html beside it.

    render_report.py <report.md>

Handles the subset of Markdown the report format uses: headings, paragraphs, bullet and numbered
lists, tables, fenced code, quotes, bold, italics, inline code and links. Standard library only.
"""

import html
import re
import sys
from pathlib import Path

SEVERITIES = ("Critical", "High", "Medium", "Low", "Info")


def inline(text: str) -> str:
    out = html.escape(text, quote=False)
    parts = re.split(r"(`[^`]+`)", out)
    rendered = []
    for part in parts:
        if part.startswith("`") and part.endswith("`") and len(part) > 1:
            rendered.append(f"<code>{part[1:-1]}</code>")
            continue
        part = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', part)
        part = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", part)
        part = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", part)
        rendered.append(part)
    return "".join(rendered)


def severity_of(heading: str) -> str:
    for sev in SEVERITIES:
        if re.search(rf"\b{sev}\b", heading):
            return sev.lower()
    return ""


def render(md: str) -> str:
    lines = md.splitlines()
    body = []
    i = 0
    in_list = None
    table_rows = []

    def close_list():
        nonlocal in_list
        if in_list:
            body.append(f"</{in_list}>")
            in_list = None

    def flush_table():
        nonlocal table_rows
        if not table_rows:
            return
        rows = table_rows
        table_rows = []
        head = rows[0]
        rest = [r for r in rows[1:] if not re.match(r"^\s*\|?[\s:|-]+\|?\s*$", r)]
        cells = [c.strip() for c in head.strip().strip("|").split("|")]
        out = ["<table><thead><tr>"] + [f"<th>{inline(c)}</th>" for c in cells] + ["</tr></thead><tbody>"]
        for r in rest:
            cs = [c.strip() for c in r.strip().strip("|").split("|")]
            out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in cs) + "</tr>")
        out.append("</tbody></table>")
        body.append("".join(out))

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("```"):
            close_list()
            flush_table()
            lang = stripped[3:].strip()
            i += 1
            code = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            cls = f' class="lang-{html.escape(lang)}"' if lang else ""
            body.append(f"<pre><code{cls}>{html.escape(chr(10).join(code))}</code></pre>")
            continue

        if stripped.startswith("|") and stripped.endswith("|"):
            close_list()
            table_rows.append(stripped)
            i += 1
            continue
        flush_table()

        if not stripped:
            close_list()
            i += 1
            continue

        m = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if m:
            close_list()
            level = len(m.group(1))
            text = m.group(2)
            sev = severity_of(text) if level == 3 else ""
            attr = f' data-severity="{sev}"' if sev else ""
            body.append(f"<h{level}{attr}>{inline(text)}</h{level}>")
            i += 1
            continue

        if re.match(r"^\s*[-*]\s+", line):
            if in_list != "ul":
                close_list()
                body.append("<ul>")
                in_list = "ul"
            body.append(f"<li>{inline(re.sub(r'^\s*[-*]\s+', '', line))}</li>")
            i += 1
            continue

        if re.match(r"^\s*\d+\.\s+", line):
            if in_list != "ol":
                close_list()
                body.append("<ol>")
                in_list = "ol"
            body.append(f"<li>{inline(re.sub(r'^\s*\d+\.\s+', '', line))}</li>")
            i += 1
            continue

        if stripped.startswith(">"):
            close_list()
            body.append(f"<blockquote>{inline(stripped.lstrip('> '))}</blockquote>")
            i += 1
            continue

        close_list()
        para = [stripped]
        i += 1
        while i < len(lines):
            nxt = lines[i].strip()
            if not nxt or nxt.startswith(("#", "|", ">", "```")) or re.match(r"^\s*([-*]|\d+\.)\s+", lines[i]):
                break
            para.append(nxt)
            i += 1
        body.append(f"<p>{inline(' '.join(para))}</p>")

    close_list()
    flush_table()

    css = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
body { margin: 0; background: #f7f7f5; color: #1c1c1c; font: 16px/1.6 -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }
main { max-width: 920px; margin: 0 auto; padding: 48px 28px 96px; background: #fff; }
h1 { font-size: 32px; line-height: 1.2; margin: 0 0 8px; }
h2 { font-size: 22px; margin: 44px 0 12px; padding-top: 16px; border-top: 1px solid #e6e6e2; }
h3 { font-size: 18px; margin: 30px 0 10px; padding: 10px 14px; background: #faf9f6; border-left: 4px solid #cfcfc8; border-radius: 4px; }
h3[data-severity="critical"] { border-left-color: #8b1a1a; background: #fbf1f1; }
h3[data-severity="high"] { border-left-color: #c2410c; background: #fdf3ec; }
h3[data-severity="medium"] { border-left-color: #b58900; background: #fdf9ec; }
h3[data-severity="low"] { border-left-color: #2f6f8f; background: #eef5f8; }
h3[data-severity="info"] { border-left-color: #6b7280; background: #f4f4f4; }
h4 { font-size: 16px; margin: 22px 0 8px; }
p { margin: 10px 0; }
ul, ol { margin: 10px 0 10px 22px; padding: 0; }
li { margin: 4px 0; }
table { width: 100%; border-collapse: collapse; margin: 16px 0; font-size: 14.5px; }
th, td { text-align: left; vertical-align: top; padding: 8px 10px; border-bottom: 1px solid #e6e6e2; }
td:first-child, th:first-child { white-space: nowrap; }
th { background: #f4f4f1; font-weight: 600; }
code { background: #f1f1ee; padding: 1px 5px; border-radius: 3px; font-size: 13.5px; }
pre { background: #f4f4f1; padding: 14px 16px; border-radius: 6px; overflow-x: auto; }
pre code { background: none; padding: 0; font-size: 13px; line-height: 1.5; }
blockquote { margin: 14px 0; padding: 8px 14px; border-left: 3px solid #cfcfc8; color: #444; }
a { color: #1a4fd6; }
strong { font-weight: 650; }
"""

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Security audit report</title>
<style>{css}</style></head>
<body><main>
{chr(10).join(body)}
</main></body></html>
"""


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("usage: render_report.py <report.md>")
    src = Path(sys.argv[1]).expanduser()
    if not src.is_file():
        sys.exit(f"not found: {src}")
    out = src.with_suffix(".html")
    out.write_text(render(src.read_text(encoding="utf-8")), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()

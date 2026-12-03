"""Mechanical check of a prose file against Writing-Standard.md.

Usage: python style_check.py <file> [<file> ...]

Reports em-dashes (U+2014), banned words and phrases, banned openers, and a few
American spellings. It cannot judge tone or structure; read the draft too.
Exit code 1 if anything is found, 0 if clean.
"""
import re
import sys
import io

EM_DASH = chr(0x2014)

BANNED_WORDS = [
    "leverage", "leveraging", "leveraged", "elevate", "unlock", "unleash", "empower",
    "robust", "seamless", "cutting-edge", "world-class", "rocket fuel", "synergy",
    "crucial", "vital", "pivotal", "ecosystem", "journey", "realm", "landscape",
    "delve", "dive into", "deep dive", "foster", "harness", "streamline", "holistic",
    "game-changer", "game-changing", "move the needle", "double down",
    "in today's fast-paced world", "in the modern era", "ultimately", "fundamentally",
    "at the end of the day", "it is worth noting", "it is important to note", "that said",
    "honest trade-off", "being transparent", "in the spirit of transparency",
    "let me be straight with you", "deliberately", "quietly", "silently",
    "our current read", "my read on", "reads as", "reads like", "how does that read",
]

AMERICAN = [
    "organize", "organized", "organization", "color", "labeled", "behavior", "program ",
    "realized", "analyze", "favorable", "center", "recognize", "optimize", "prioritize",
    "customize", "finalize", "utilize", "license " ,
]

WORD_RE = {w: re.compile(r"(?<![A-Za-z-])" + re.escape(w) + r"(?![A-Za-z-])", re.I) for w in BANNED_WORDS}


def check(path):
    text = io.open(path, encoding="utf-8").read()
    findings = []
    for n, line in enumerate(text.splitlines(), 1):
        if EM_DASH in line:
            findings.append((n, "em-dash", line.strip()[:100]))
        low = line.lower()
        for w, rx in WORD_RE.items():
            if rx.search(line):
                findings.append((n, "banned: " + w, line.strip()[:100]))
        for a in AMERICAN:
            if a in low and (a.strip() + "d" not in low or a.endswith(" ")):
                findings.append((n, "US spelling?: " + a.strip(), line.strip()[:100]))
    return findings


def main(argv):
    bad = 0
    for path in argv[1:]:
        findings = check(path)
        print("%s: %d finding(s)" % (path, len(findings)))
        for n, kind, snippet in findings:
            print("  line %d  %s  | %s" % (n, kind, snippet))
        bad += len(findings)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

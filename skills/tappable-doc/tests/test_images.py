"""Tests for image support in build_doc.py (figures, callout markers, path resolution).

Run it directly, no test framework needed:

    uv run --with markdown python tests/test_images.py    (from the skill folder)

Most tests go through the Markdown pipeline only, so they take milliseconds. The last one
renders a real PDF through headless Edge and is slower; pass --fast to skip it.
"""
import importlib.util
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

BUILD_DOC = Path(__file__).resolve().parent.parent / "scripts" / "build_doc.py"


def load():
    spec = importlib.util.spec_from_file_location("build_doc", BUILD_DOC)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def write_png(path, w=8, h=8, rgb=(236, 24, 94)):
    """A valid PNG without pulling in Pillow, so the tests have no dependencies."""
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def render(bd, body, base, meta=None):
    """Returns the <main> block only. The full document inlines the stylesheet, whose
    comments mention the image syntax, so searching the whole thing gives false hits."""
    doc, _ = bd.build_html({"title": "T", **(meta or {})}, body, 1, base)
    start = doc.index("<main>") + len("<main>")
    return doc[start:doc.index("</main>", start)]


TESTS = []


def test(fn):
    TESTS.append(fn)
    return fn


@test
def lone_image_becomes_a_numbered_figure(bd, tmp):
    write_png(tmp / "shot.png")
    out = render(bd, "![The dashboard](shot.png)", tmp)
    assert "<figure" in out, "image paragraph did not become a figure"
    assert 'class="shot"' in out
    assert "Figure 1." in out, "caption is not numbered"
    assert "The dashboard" in out, "alt text did not become the caption"
    assert 'alt="The dashboard"' in out, "alt text was dropped, which screen readers need"


@test
def relative_paths_resolve_against_the_markdown_file(bd, tmp):
    (tmp / "shots").mkdir()
    write_png(tmp / "shots" / "a.png")
    out = render(bd, "![A](shots/a.png)", tmp)
    assert "file:///" in out, "src was left relative, so it would render as a blank box"
    assert "shots/a.png" in out.replace("%20", " ")


@test
def figures_are_numbered_in_order(bd, tmp):
    write_png(tmp / "a.png")
    write_png(tmp / "b.png")
    out = render(bd, "![A](a.png)\n\n![B](b.png)", tmp)
    assert "Figure 1." in out and "Figure 2." in out


@test
def front_matter_does_not_advance_the_figure_count(bd, tmp):
    write_png(tmp / "a.png")
    out = render(bd, "![A](a.png)", tmp, meta={"label": "L", "summary": "S"})
    assert "Figure 1." in out and "Figure 2." not in out


@test
def callouts_become_positioned_markers(bd, tmp):
    write_png(tmp / "a.png")
    out = render(bd, "![A](a.png){1:72,18}{2:50,64}", tmp)
    assert 'class="cal"' in out, "no callout markers were produced"
    assert "left:72%" in out and "top:18%" in out
    assert "left:50%" in out and "top:64%" in out
    assert "{1:72,18}" not in out, "the callout source text leaked into the document"


@test
def full_modifier_sets_the_full_page_class(bd, tmp):
    write_png(tmp / "a.png")
    out = render(bd, "![A](a.png){full}", tmp)
    assert 'class="full"' in out
    assert "{full}" not in out


@test
def an_image_with_text_beside_it_stays_a_paragraph(bd, tmp):
    write_png(tmp / "a.png")
    out = render(bd, "![A](a.png) and some words after it.", tmp)
    assert "<figure" not in out, "an inline image was wrongly promoted to a figure"
    assert "and some words after it." in out


@test
def a_missing_image_stops_the_build(bd, tmp):
    try:
        render(bd, "![Gone](nope.png)", tmp)
    except SystemExit:
        return
    raise AssertionError("a missing image did not stop the build, so it would be a blank box")


@test
def a_web_address_stops_the_build(bd, tmp):
    try:
        render(bd, "![A](https://example.com/a.png)", tmp)
    except SystemExit:
        return
    raise AssertionError("a web image did not stop the build, but the CSP blocks it")


@test
def out_of_range_callout_coordinates_stop_the_build(bd, tmp):
    write_png(tmp / "a.png")
    try:
        render(bd, "![A](a.png){1:150,20}", tmp)
    except SystemExit:
        return
    raise AssertionError("a coordinate outside 0 to 100 was accepted")


@test
def documents_without_images_are_unchanged(bd, tmp):
    out = render(bd, "# Section\n\nA paragraph.\n\n- One\n- Two\n", tmp)
    assert "<figure" not in out
    assert "A paragraph." in out and "<table" not in out


def end_to_end_builds_a_pdf_with_the_image_in_it(bd, tmp):
    write_png(tmp / "shot.png", 64, 48)
    src = tmp / "doc.md"
    src.write_text(
        "---\ntitle: Image test\naudience: internal\ncover: no\n---\n\n"
        "# Test\n\nText above.\n\n![A screenshot](shot.png){1:50,50}\n\nText below.\n",
        encoding="utf-8",
    )
    out_base = tmp / "out" / "Image Test"
    r = subprocess.run([sys.executable, str(BUILD_DOC), str(src), "--out", str(out_base)],
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, f"build failed: {r.stdout}\n{r.stderr}"
    pdf = out_base.parent / "Image Test-v1.pdf"
    assert pdf.is_file(), "no PDF was written"
    data = pdf.read_bytes()
    assert b"/Image" in data, "the PDF has no embedded image, so the screenshot did not load"


def main():
    bd = load()
    fast = "--fast" in sys.argv
    tests = list(TESTS) + ([] if fast else [end_to_end_builds_a_pdf_with_the_image_in_it])
    failed = 0
    for fn in tests:
        with tempfile.TemporaryDirectory() as d:
            try:
                fn(bd, Path(d))
                print(f"pass  {fn.__name__}")
            except Exception as e:
                failed += 1
                print(f"FAIL  {fn.__name__}: {e}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

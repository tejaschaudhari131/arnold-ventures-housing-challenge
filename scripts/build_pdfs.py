#!/usr/bin/env python3
# Copyright 2026 Tejas Chaudhari, Yoon Yik Ng, and Christopher Severns
# SPDX-License-Identifier: Apache-2.0
"""Render the two committed submission PDFs.

docs/POLICY_SCENARIO_COMPARISON.pdf: the Markdown write-up on US Letter with
1-inch margins in 12 pt serif type (challenge cap: four pages).
docs/MODEL_AND_ASSUMPTIONS.pdf: the Model & Assumptions Overview in the same
layout (challenge cap: 25 pages), with LaTeX rendered as MathML.
docs/STATEFRAME_DECK.pdf: the 16-slide /deck, one landscape page per slide.

Needs the browser-test dependency (tests/browser/requirements.txt) and a
Chromium: `python -m playwright install chromium`, or an installed Chrome.
Check the page counts with `pdfinfo docs/POLICY_SCENARIO_COMPARISON.pdf` and
`pdfinfo docs/MODEL_AND_ASSUMPTIONS.pdf`, and `pdfinfo docs/STATEFRAME_DECK.pdf`.
Math needs latex2mathml (MIT), pinned in tests/browser/requirements.txt.
"""

from __future__ import annotations

import argparse
import html
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

POLICY_MD = ROOT / "docs" / "POLICY_SCENARIO_COMPARISON.md"
POLICY_PDF = ROOT / "docs" / "POLICY_SCENARIO_COMPARISON.pdf"
MODEL_MD = ROOT / "docs" / "MODEL_AND_ASSUMPTIONS.md"
MODEL_PDF = ROOT / "docs" / "MODEL_AND_ASSUMPTIONS.pdf"
DECK_PDF = ROOT / "docs" / "STATEFRAME_DECK.pdf"

POLICY_CSS = """
@page { size: Letter; margin: 1in; }
html { font-family: "Times New Roman", Times, "Liberation Serif", serif; font-size: 12pt; line-height: 1.2; color: #000; }
body { margin: 0; }
h1 { font-size: 15pt; margin: 0 0 6pt; }
h2 { font-size: 13pt; margin: 10pt 0 4pt; break-after: avoid; }
p { margin: 0 0 6pt; text-align: left; }
code, pre { font-family: "Courier New", Courier, monospace; font-size: 10.5pt; }
pre { margin: 0 0 6pt; white-space: pre-wrap; }
table { border-collapse: collapse; width: 100%; margin: 0 0 6pt; font-size: 11pt; break-inside: avoid; }
th, td { border-bottom: 0.5pt solid #777; padding: 1pt 4pt; text-align: left; vertical-align: top; }
th.num, td.num { text-align: right; }
ul, ol { margin: 0 0 6pt; padding-left: 18pt; }
h3 { font-size: 12pt; margin: 8pt 0 4pt; break-after: avoid; }
.math { margin: 4pt 0 8pt; text-align: center; }
math { font-size: 12pt; }
a { color: #000; text-decoration: none; }
"""


def _math(latex: str, display: bool) -> str:
    """LaTeX to MathML, which Chromium renders natively. Build-time only."""
    from latex2mathml.converter import convert

    return convert(latex.strip(), display="block" if display else "inline")


def _inline(text: str) -> str:
    """Escape, then apply the few inline Markdown forms the write-ups use, plus \\( \\) math."""
    pieces = re.split(r"\\\((.+?)\\\)", text)
    out_parts = []
    for index, piece in enumerate(pieces):
        if index % 2:
            out_parts.append(_math(piece, False))
            continue
        out = html.escape(piece, quote=False)
        out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
        out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)
        out = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', out)
        out_parts.append(out)
    return "".join(out_parts)


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def markdown_to_html(text: str) -> str:
    """A small, dependency-free converter for headings, paragraphs, tables, lists, and code."""
    lines = text.splitlines()
    parts: list[str] = []
    paragraph: list[str] = []
    i = 0

    def flush() -> None:
        if paragraph:
            parts.append("<p>" + _inline(" ".join(paragraph)) + "</p>")
            paragraph.clear()

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if stripped.startswith("```"):
            flush()
            block = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                block.append(lines[i])
                i += 1
            parts.append("<pre>" + html.escape("\n".join(block)) + "</pre>")
        elif stripped.startswith("\\["):
            flush()
            block = [stripped[2:]]
            while not block[-1].rstrip().endswith("\\]") and i + 1 < len(lines):
                i += 1
                block.append(lines[i].strip())
            latex = "\n".join(block).rstrip()
            parts.append('<div class="math">' + _math(latex[:-2] if latex.endswith("\\]") else latex, True) + "</div>")
        elif re.match(r"^\d+\.\s", stripped):
            flush()
            items = []
            while i < len(lines) and re.match(r"^\d+\.\s", lines[i].strip()):
                items.append("<li>" + _inline(re.sub(r"^\d+\.\s+", "", lines[i].strip())) + "</li>")
                i += 1
            i -= 1
            start = re.match(r"^(\d+)\.", stripped).group(1)
            parts.append(f'<ol start="{start}">' + "".join(items) + "</ol>")
        elif stripped.startswith("#"):
            flush()
            level = len(stripped) - len(stripped.lstrip("#"))
            parts.append(f"<h{level}>{_inline(stripped[level:].strip())}</h{level}>")
        elif stripped.startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            flush()
            head = _cells(stripped)
            aligns = ["num" if cell.endswith(":") else "" for cell in _cells(lines[i + 1])]
            rows = []
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(_cells(lines[i]))
                i += 1
            i -= 1

            def cell(tag: str, value: str, index: int) -> str:
                cls = f' class="{aligns[index]}"' if index < len(aligns) and aligns[index] else ""
                return f"<{tag}{cls}>{_inline(value)}</{tag}>"

            parts.append(
                "<table><thead><tr>"
                + "".join(cell("th", value, n) for n, value in enumerate(head))
                + "</tr></thead><tbody>"
                + "".join("<tr>" + "".join(cell("td", value, n) for n, value in enumerate(row)) + "</tr>" for row in rows)
                + "</tbody></table>"
            )
        elif stripped.startswith("- "):
            flush()
            items = []
            while i < len(lines) and lines[i].strip().startswith("- "):
                items.append("<li>" + _inline(lines[i].strip()[2:]) + "</li>")
                i += 1
            i -= 1
            parts.append("<ul>" + "".join(items) + "</ul>")
        elif not stripped:
            flush()
        else:
            paragraph.append(stripped)
        i += 1
    flush()
    return "\n".join(parts)


def document_html(path: Path, title: str) -> str:
    body = markdown_to_html(path.read_text(encoding="utf-8"))
    return (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        f"<title>{html.escape(title)}</title>"
        f"<style>{POLICY_CSS}</style></head><body>{body}</body></html>"
    )


def policy_html() -> str:
    return document_html(POLICY_MD, "Stateframe Policy Scenario Comparison")


def deck_html() -> str:
    from src.deck import render_deck_html

    static = ROOT / "src" / "web" / "static"
    css = "\n".join((static / name).read_text(encoding="utf-8") for name in ("tokens.css", "styles.css", "deck.css"))
    page = render_deck_html()
    page = (
        page.replace('<link rel="stylesheet" href="/tokens.css">', "")
        .replace('<link rel="stylesheet" href="/styles.css">', "")
        .replace('<link rel="stylesheet" href="/deck.css">', f"<style>\n{css}\n</style>")
        .replace('<script src="/deck.js"></script>', "")
    )
    return page


def _launch(playwright):  # type: ignore[no-untyped-def]
    try:
        return playwright.chromium.launch()
    except Exception:
        return playwright.chromium.launch(channel="chrome")


def render(which: str) -> list[Path]:
    from playwright.sync_api import sync_playwright

    written = []
    with sync_playwright() as playwright, tempfile.TemporaryDirectory() as tmp:
        browser = _launch(playwright)
        page = browser.new_page()
        documents = [
            ("policy", POLICY_PDF, policy_html),
            ("model", MODEL_PDF, lambda: document_html(MODEL_MD, "Stateframe Model and Assumptions Overview")),
        ]
        for name, target, build in documents:
            if which not in {name, "all"}:
                continue
            source = Path(tmp) / f"{name}.html"
            source.write_text(build(), encoding="utf-8")
            page.goto(source.as_uri())
            page.pdf(path=str(target), format="Letter", prefer_css_page_size=True, print_background=True)
            written.append(target)
        if which in {"deck", "all"}:
            source = Path(tmp) / "deck.html"
            source.write_text(deck_html(), encoding="utf-8")
            page.set_viewport_size({"width": 1100, "height": 850})
            page.goto(source.as_uri())
            page.emulate_media(media="print")
            page.pdf(path=str(DECK_PDF), format="Letter", landscape=True, prefer_css_page_size=True, print_background=True)
            written.append(DECK_PDF)
        browser.close()
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("which", nargs="?", choices=("policy", "model", "deck", "all"), default="all")
    args = parser.parse_args(argv)
    for path in render(args.which):
        print(f"Wrote {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

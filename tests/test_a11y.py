# Copyright 2026 Tejas Chaudhari, Yoon Yik Ng, and Christopher Severns
# SPDX-License-Identifier: Apache-2.0
"""Structural accessibility and on-screen provenance checks. No npm."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "src" / "web" / "static" / "index.html").read_text(encoding="utf-8")
LAB = (ROOT / "src" / "web" / "static" / "lab.html").read_text(encoding="utf-8")
APP_JS = (ROOT / "src" / "web" / "static" / "app.js").read_text(encoding="utf-8")
LAB_JS = (ROOT / "src" / "web" / "static" / "lab.js").read_text(encoding="utf-8")
CSS = (ROOT / "src" / "web" / "static" / "styles.css").read_text(encoding="utf-8")
LAB_CSS = (ROOT / "src" / "web" / "static" / "lab.css").read_text(encoding="utf-8")
TOKENS = (ROOT / "src" / "web" / "static" / "tokens.css").read_text(encoding="utf-8")


def test_start_here_and_headline_sit_above_the_map():
    for page in (INDEX, LAB):
        assert page.index('id="start-here"') < page.index('id="map-stage"')
        assert page.index('id="headline"') < page.index('id="map-stage"')
        assert 'href="#county-table"' in page
        assert 'id="county-select"' in page
        assert 'role="region"' in page
        assert 'prefers-reduced-motion' not in page


def test_lab_why_drawer_and_table_headers_are_labeled():
    assert 'aria-expanded="false"' in LAB
    assert 'aria-controls="why"' in LAB
    assert 'id="why"' in LAB
    assert LAB_JS.count("aria-valuetext") >= 1
    assert 'for="' in LAB_JS
    assert 'role="group"' in LAB_JS
    assert "Escape" in LAB_JS
    assert "whyEl.focus" in LAB_JS
    assert "close-call threshold" in LAB_JS
    assert 'tag("calculated")' in LAB_JS
    for header in ("Extra homes", "Eligible lots", "Lots where it pays off", "Local-rules range", "Census survey error"):
        assert header in LAB
    assert LAB.index("Extra homes") < LAB.index("county-body")


def test_core_tabs_and_card_buttons():
    assert 'role="tablist"' in INDEX
    assert 'role="tab"' in INDEX
    assert re.search(r"<nav[^>]*role=", INDEX) is None
    assert 'id="more-tabs"' in INDEX
    assert "For analysts" in INDEX
    assert "createElement(\"h3\")" in APP_JS
    assert "titleBtn" in APP_JS
    assert "aria-valuetext" in APP_JS
    assert 'role="group"' in APP_JS
    assert "badge-uncertain" in APP_JS
    assert "Outcome uncertain" in APP_JS
    assert "Too close to call" in LAB_JS
    assert "completeness" in APP_JS and 'badge("calculated")' in APP_JS


def test_product_controls_share_a_44px_screen_target_floor():
    assert re.search(r"--control:\s*44px;", TOKENS)
    rule = re.search(r"([^{}]*a\[href\][^{}]*)\{([^{}]*min-height:[^{}]*)\}", CSS)
    assert rule
    selectors, declarations = rule.groups()
    for page in (".core-body", ".lab-body", ".brief-body"):
        assert page in selectors
    for target in ("a[href]", "button", "input", "select", "summary", "[data-bind]"):
        assert target in selectors
    # Component rules and generated inline links still specify smaller sizes.
    for dimension in ("width", "height"):
        assert f"min-{dimension}: var(--control) !important;" in declarations
    assert re.search(r'#county-table tbody tr\s*\{[^}]*height:\s*var\(--control\)', CSS)
    assert not re.search(r"#county-table\s*\{[^}]*display:\s*none", LAB_CSS)


def test_reduced_motion_and_print():
    assert "prefers-reduced-motion" in CSS
    assert "prefers-reduced-motion" in LAB_CSS
    assert "size: letter" in CSS
    assert ":focus-visible" in CSS
    assert re.search(r"min-height:\s*360px", CSS)
    assert "--sun: #f2b632" in TOKENS
    assert "role=\"dialog\"" in LAB
    assert "aria-live=\"polite\"" in LAB
    assert 'id="state-list"' not in LAB
    assert "onViewTabKey" in LAB_JS
    assert 'class="tog" aria-pressed' in LAB_JS
    assert 'role="listitem" aria-pressed' not in LAB_JS


def test_lab_js_tags_envelope_as_calculated():
    assert "Likely range" in LAB_JS
    assert LAB_JS.count('tag("calculated")') >= 4
    assert 'tag("assumed")' in LAB_JS
    assert "rationale" in LAB_JS
    assert "Package is not a sum" in LAB_JS
    assert "Also modeled, not a Handbook benchmark" in LAB


def test_answer_comes_before_guidance_and_briefing_hides_code_paths():
    assert INDEX.index('id="headline"') < INDEX.index('id="takeaways"') < INDEX.index('id="start-here"')
    assert INDEX.index('id="start-here"') < INDEX.index('studio-bill-card')
    assert re.search(r'\[data-depth="briefing"\] \.audit-only\s*\{\s*display:\s*none', CSS)
    for page in (INDEX, LAB):
        pill = re.search(r'class="lens-isolation-pill">(.*?)</span>\s*<span', page, re.S).group(1)
        assert "<code>" not in pill.split('class="audit-only"')[0]
    assert 'badge("calculated") + "</p>"' not in APP_JS.split("function renderHeadline")[1].split("function ")[0]
    # Impact Note bill boxes stay small; their label row keeps the 44px target.
    assert 'input:not(.brief-sheet label > input[type="checkbox"])' in CSS

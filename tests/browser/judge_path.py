# Copyright 2026 Tejas Chaudhari, Yoon Yik Ng, and Christopher Severns
# SPDX-License-Identifier: Apache-2.0
"""Run explicitly with pytest so the default suite doesn't need a browser."""

import csv
import io
import json
import re
from http.server import ThreadingHTTPServer
from math import floor
from threading import Thread
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Locator, Page, expect, sync_playwright

from src.web.server import App, make_handler

# Allow cold server calculations the same timeout as Playwright's navigation and clicks.
expect.set_options(timeout=30_000)


@pytest.fixture(scope="module")
def server_url():
    with ThreadingHTTPServer(("127.0.0.1", 0), make_handler(App())) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        with playwright.chromium.launch() as chromium:
            yield chromium


@pytest.fixture
def page(browser, server_url):
    errors = []
    with browser.new_context(base_url=server_url, reduced_motion="reduce") as context:
        tab = context.new_page()
        tab.on("pageerror", lambda error: errors.append(error))
        yield tab
    assert not errors


def download(page: Page, extension: str) -> str:
    with page.expect_download() as pending:
        page.locator(f"#export-{extension}").click()
    file = pending.value
    assert file.suggested_filename == f"stateframe-NH.{extension}"
    return file.path().read_text(encoding="utf-8-sig")


def check_downloads(page: Page):
    rows = list(csv.DictReader(io.StringIO(download(page, "csv"))))
    (result,) = json.loads(download(page, "json"))["results"]
    table = [
        [cell.strip() for cell in line.strip("|").split("|")]
        for line in download(page, "md").splitlines()
        if line.startswith("|")
    ]
    markdown = dict(zip(table[0], table[2], strict=True))
    assert result["state"] == markdown["State"] == "NH"

    columns = {
        "baseline": "Baseline completions",
        "adu": "ADUs",
        "missing_middle": "Missing middle",
        "tod": "TOD",
        "parking": "Parking",
        "fees": "Fees",
        "combined": "Package",
    }
    assert len(rows) == len(columns)
    assert {row["scenario"] for row in rows} == columns.keys()
    for row in rows:
        assert row["state"] == "NH"
        scenario = row["scenario"]
        baseline = scenario == "baseline"
        field = "completions_5yr" if baseline else "incremental_completions"
        column = 3 if baseline else 4
        tr = page.locator("#compare-table tbody tr").filter(has_text=row["scenario_label"])
        cell = tr.locator(f"td:nth-child({column}) .num")
        expect(cell).to_be_visible()
        # The UI rounds full-precision values to homes; CSV rounds independently to tenths.
        raw = result["scenarios"][scenario][field]
        displayed = f"{floor(raw + 0.5):,}"
        expect(cell).to_have_text(re.compile(rf"^{displayed}\s*calculated$", re.I))
        assert float(row[field]) == round(raw, 1)
        assert markdown[columns[scenario]] == f"{displayed} [calculated]"


def test_compare_trace_export_and_reload(page: Page):
    page.goto("/")
    path = "scenarios.combined.incremental_completions"
    package = page.locator(f'#headline .middle-est [data-bind="{path}"]')
    expect(package).to_have_text("46,219")
    baseline = page.locator('#headline .middle-est [data-bind="baseline_completions_5yr"]')
    expect(baseline).to_have_text("113,269")

    state = page.locator("#studio-state-select")
    state.select_option("NH")
    expect(package).to_have_text("4,180")
    fees = page.locator("#cards").get_by_role("checkbox", name=re.compile("Fee reduction"))
    fees.uncheck()
    expect(package).to_have_text("3,593")
    page.locator("#cards").get_by_role("button", name="Accessory dwelling units").click()
    page.locator('[data-depth-btn="audit"]').click()
    page.locator("#tab-compare").click()
    rows = page.locator("#compare-table tbody tr")
    adu = rows.filter(has_text="Accessory dwelling units")
    expect(adu).to_have_attribute("aria-pressed", "true")
    expect(adu).to_contain_text("2,278")
    combined = rows.filter(has_text="Combined package")
    combined.click()
    expect(combined).to_have_attribute("aria-pressed", "true")
    expect(combined).to_contain_text("3,593")

    page.locator("#inspect-toggle").click()
    package.click()
    dialog = page.locator("#lineage-popover")
    expect(dialog).to_be_visible()
    expect(dialog.locator(".lineage-val")).to_have_text("3,593")
    expect(dialog).to_contain_text(path)
    expect(dialog).to_contain_text("src/model/engine.py")
    expect(dialog.locator(".lineage-head .tag")).to_have_text("calculated")
    page.keyboard.press("Escape")
    expect(dialog).to_be_hidden()
    page.locator("#inspect-toggle").click()
    check_downloads(page)

    rows.filter(has_text="Missing middle").click()
    page.locator('#map-stage .map-hit[data-fips="33013"]').click()
    shared = parse_qs(urlsplit(page.url).query)
    assert shared["st"] == ["NH"]
    assert set(shared["on"][0].split(",")) == {"adu", "mm", "tod", "parking"}
    assert shared["county"] == ["33013"]
    assert shared["scenario"] == ["missing_middle"]
    page.reload()
    expect(state).to_have_value("NH")
    expect(package).to_have_text("3,593")
    expect(fees).not_to_be_checked()
    expect(page.locator("#panel-compare")).to_be_visible()
    expect(rows.filter(has_text="Missing middle")).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#county-detail")).to_contain_text("Merrimack County")
    assert parse_qs(urlsplit(page.url).query) == shared


def check_lab_package(section: Locator, central: str, low: str, high: str):
    for field, value in (("central", central), ("p10", low), ("p90", high)):
        figure = section.locator(f'[data-bind="statewide.results.package.{field}"]')
        expect(figure).to_be_visible()
        expect(figure).to_have_text(value)


@pytest.mark.parametrize(
    "state, fips, county, gain, central, low, high",
    [
        ("PA", "42003", "Allegheny County", "4,081", "+13,285", "6,313", "17,512"),
        ("NH", "33013", "Merrimack County", "289", "+1,890", "949", "2,583"),
    ],
    ids=["PA", "NH"],
)
def test_studio_county_to_lab_and_impact_note(
    page: Page, state, fips, county, gain, central, low, high
):
    page.goto(f"/?st={state}")
    page.locator(f'#map-stage .map-hit[data-fips="{fips}"]').click()
    receipt = page.locator("#county-detail")
    expect(receipt).to_contain_text(county)
    expect(receipt.locator(".receipt-hero-kpi .v")).to_contain_text("+" + gain)
    receipt.locator(".county-handoff-cta").click()
    expect(page.locator("#state-select")).to_have_value(state)
    expect(page.locator("#county-select")).to_have_value(fips)
    expect(page.locator("#county-detail")).to_contain_text(county)

    check_lab_package(page.locator("#headline"), central, low, high)

    page.locator("#lab-nav-impact-note").click()
    expect(page.get_by_role("heading", name="Housing Impact Note")).to_be_visible()
    expect(page.locator("#brief-state")).to_have_value(state)
    check_lab_package(page.locator("#answer"), central, low, high)


def test_judge_audit_band_split_fee_benchmark_and_parcel_check(page: Page):
    page.goto("/?st=PA")
    hero = page.locator("#headline .range-hero")
    # The published 250-draw band sits next to the locked headline.
    expect(hero).to_contain_text("25,769")
    expect(hero).to_contain_text("74,971")
    expect(hero).to_contain_text("250")
    package_card = page.locator("#cards .is-package-card .split-mini")
    expect(package_card).to_contain_text("Shapley")
    expect(page.locator("#cards .fee-benchmark-mini")).to_contain_text("2,932")

    page.locator('[data-depth-btn="audit"]').click()
    page.locator("#tab-compare").click()
    audit = page.locator("#judge-audit")
    expect(audit.locator("#audit-uncertainty")).to_contain_text("25,769")
    shapley = audit.locator("#audit-shapley")
    expect(shapley).to_contain_text("32")
    expect(shapley.locator('[data-bind="package_split.sum_of_homes"]')).to_have_text(re.compile(r"^46,219"))
    expect(shapley).to_contain_text("30,448")
    fee = audit.locator("#audit-fee-benchmark")
    expect(fee).to_contain_text("$50k Handbook Benchmark Comparison")
    expect(fee).to_contain_text("1,524")
    expect(fee).to_contain_text("2,932")
    lots = audit.locator("#audit-allegheny")
    expect(lots).to_contain_text("403,843")
    expect(lots).to_contain_text("0.690")
    expect(lots).to_contain_text("23,436")
    erie = audit.locator("#audit-erie")
    expect(erie).to_contain_text("112,686")
    expect(erie).to_contain_text("0.851")
    expect(erie).to_contain_text("28,894")
    expect(audit.locator("#audit-reconcile")).to_contain_text("13,285")
    datasets = audit.locator("#audit-datasets")
    expect(datasets).to_contain_text("Feeds model equations")
    expect(datasets).to_contain_text("Reference only")
    expect(datasets).to_contain_text("Erie County only")

    with page.expect_download() as pending:
        page.locator("#export-json").click()
    exported = json.loads(pending.value.path().read_text(encoding="utf-8-sig"))["judge_audit"]
    assert round(exported["uncertainty"]["p10"]) == 25769
    assert exported["shapley"]["sum_of_homes"] == 46219
    assert round(exported["fee_benchmark"]["fees"]["handbook"]) == 2932
    assert exported["allegheny_lot_check"]["parcels"] == 403843
    assert {row["role"] for row in exported["dataset_usage"]["rows"]} == {"model_input", "validation", "reference"}


def test_all_states_link_and_plain_takeaways(page: Page):
    page.goto("/?st=ALL")
    expect(page.locator("#studio-state-select")).to_have_value("ALL")
    expect(page.locator("#state-notice")).to_be_hidden()
    takeaways = page.locator("#takeaways")
    expect(takeaways).to_contain_text("ADUs drive most of the package in Pennsylvania")
    takeaways.locator("#why-two-numbers summary").click()
    expect(takeaways.locator(".takeaway-table")).to_contain_text("13,285")
    expect(takeaways.locator(".takeaway-table")).to_contain_text("46,219")
    page.goto("/?st=ZZ")
    expect(page.locator("#state-notice")).to_contain_text("Unknown state ZZ")


def test_impact_note_shows_pay_and_rent_and_flags_bad_links(page: Page):
    page.goto("/brief?st=PA&model=county&on=adu,mm")
    expect(page.locator("#rent-relief-body")).to_contain_text("Typical pay: $76,081/yr")
    expect(page.locator("#rent-relief-body")).to_contain_text("Typical rent: $1,162/mo")
    expect(page.locator("#print-brief")).to_be_enabled()
    page.goto("/brief?st=PA&on=adu,bogus")
    expect(page.locator("#state-notice")).to_contain_text("Skipped unknown bills: bogus")


def test_county_why_drawer_shows_the_county_range(page: Page):
    page.goto("/lab?st=PA&on=mm,fees,adu,parking&county=42003")
    page.locator("#why-toggle").click()
    total = page.locator("#why .funnel-total")
    expect(total).to_contain_text(re.compile(r"\+1,549 homes, likely 657–1,977 homes"))

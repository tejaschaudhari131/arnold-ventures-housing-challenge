# Copyright 2026 Tejas Chaudhari, Yoon Yik Ng, and Christopher Severns
# SPDX-License-Identifier: Apache-2.0
"""Every published number carries an observed, assumed, or calculated tag."""

from __future__ import annotations

import csv
import io
import json
import re
from itertools import combinations

from src.data.schema import CHALLENGE_STATES
from src.export.report import comparison_rows, ranking_sentence, simulate_many, to_csv, to_json, to_markdown
from src.lab.config import LAB_STATES
from src.lab.explain import BENCHMARKS, brief_markdown, county_csv, locked_results
from src.model.crossval import cross_validate_state
from src.model.engine import SCENARIO_ORDER, simulate_state
from src.model.provenance import TAGS, untagged_numbers
from src.model.sensitivity import monte_carlo, tornado
from src.web.server import App


def test_every_simulation_field_is_tagged(bundle):
    fixtures, assumptions = bundle
    for code in CHALLENGE_STATES:
        result = simulate_state(fixtures, assumptions, code)
        missing = untagged_numbers(result)
        assert missing == [], missing
        assert result["provenance"]["baseline_completions_5yr"] == "calculated"
        assert result["provenance"]["tier"] == "classification"
        assert result["provenance"]["completeness"] == "calculated"
        for scenario in result["scenarios"].values():
            assert scenario["provenance"]["incremental_completions"] == "calculated"
            for step in scenario["trace"]:
                assert step["provenance"]["result"] == "calculated"
                assert step["inputs"]
                assert {item["tag"] for item in step["inputs"]} <= set(TAGS)
        for county in result["counties"]:
            assert county["provenance"]["housing_units"] == "observed"
            assert county["provenance"]["baseline_completions"] == "calculated"
            if county["value_imputed"]:
                assert county["provenance"]["median_value"] == "assumed"
            else:
                assert county["provenance"]["median_value"] == "observed"


def test_pennsylvania_lot_screen_is_assumed_and_connecticut_is_calculated(bundle):
    fixtures, assumptions = bundle
    pennsylvania = simulate_state(fixtures, assumptions, "PA")
    connecticut = simulate_state(fixtures, assumptions, "CT")
    assert pennsylvania["lot_feasible_tag"] == "assumed"
    assert pennsylvania["provenance"]["lot_feasible_share"] == "assumed"
    assert connecticut["lot_feasible_tag"] == "calculated"
    assert connecticut["provenance"]["lot_feasible_share"] == "calculated"


def test_csv_and_json_exports_tag_every_number(bundle):
    fixtures, assumptions = bundle
    results = simulate_many(fixtures, assumptions, ["RI", "PA"])
    rows = comparison_rows(results)
    table = list(csv.DictReader(io.StringIO(to_csv(results))))
    assert table
    for row in rows:
        for key, value in row.items():
            if key.endswith("_provenance") or isinstance(value, bool) or not isinstance(value, (int, float)):
                continue
            assert row[f"{key}_provenance"] in TAGS
    assert any(row.get("completeness_source") == "docs/DATA_PROVENANCE.md" for row in rows)
    assert any(row.get("tier_provenance") == "classification" for row in rows)
    assert any(row.get("completeness_provenance") == "calculated" for row in rows)
    assert any("annualized_level" in row and "annualized_increment" in row for row in rows)
    for exported in table:
        for key, value in exported.items():
            if key.endswith("_provenance") or value in {"True", "False"}:
                continue
            try:
                float(value)
            except ValueError:
                continue
            assert exported[f"{key}_provenance"] in TAGS
    payload = json.loads(to_json(results))
    assert set(payload["provenance_legend"]) == set(TAGS)
    for result in payload["results"]:
        assert untagged_numbers(result) == []
    markdown = to_markdown(results)
    assert "[calculated]" in markdown
    assert "[observed]" in markdown


def test_sensitivity_and_crosscheck_numbers_are_tagged(bundle):
    fixtures, assumptions = bundle
    chart = tornado(fixtures, assumptions, "RI", "fees")
    band = monte_carlo(fixtures, assumptions, "RI", "fees", draws=8, seed=3)
    report = cross_validate_state(fixtures, assumptions, "RI", draws=4)
    assert untagged_numbers(chart) == []
    assert untagged_numbers(band) == []
    assert untagged_numbers(report) == []
    assert band["provenance"]["p10"] == "calculated"
    assert band["provenance"]["seed"] == "assumed"
    assert "crosses_zero" in band


def test_screening_exports_match_each_state_and_scenario_at_display_precision():
    app = App()
    for code in CHALLENGE_STATES:
        displayed = app.simulate({"state": code})["scenarios"]
        rows = list(csv.DictReader(io.StringIO(app.export(code, "csv")[0].decode())))
        [exported] = json.loads(app.export(code, "json")[0])["results"]
        table = app.export(code, "md")[0].decode().splitlines()[2].strip("|").split("|")
        assert exported["state"] == table[0].strip() == code
        assert [row["scenario"] for row in rows] == list(SCENARIO_ORDER)
        for row, cell in zip(rows, table[3:], strict=True):
            scenario = row["scenario"]
            key = "completions_5yr" if scenario == "baseline" else "incremental_completions"
            run = displayed[scenario]
            assert row["state"] == code
            for field in (
                "permits_5yr", "completions_5yr", "incremental_permits", "incremental_completions",
                "annualized_completions", "annualized_level", "annualized_increment", "lift_pct",
                "capacity_completions",
            ):
                assert exported["scenarios"][scenario][field] == run[field]
                assert float(row[field]) == round(run[field], 2 if field == "lift_pct" else 1)
            assert cell.strip() == f"{run[key]:,.0f} [calculated]"


def test_lab_county_csv_matches_published_estimates_and_ranges():
    for code in LAB_STATES:
        counties = locked_results(code)["counties"]
        expected = {
            (county["fips"], scenario): row
            for county in counties
            for scenario, row in county["results"].items()
        }
        for row in csv.DictReader(io.StringIO(county_csv(code))):
            result = expected.pop((row["fips"], row["scenario"]))
            for field in ("central", "p10", "p90"):
                column = field if field == "central" else f"envelope_{field}"
                assert float(row[column]) == result[field]
        assert not expected


_BROKEN_COPY = re.compile(
    r"\b(?:undefined|nan|null|by\s+in|([a-z]+)\s+\1)\b"
    r"|\ufffd|\{\{|\$\{|\{\s*\}|\[\s*\]|\(\s*\)",
    re.IGNORECASE,
)


def _check_copy(value, path):
    # Match within a rendered string, not across adjacent cells or JSON nulls.
    if isinstance(value, str):
        assert not _BROKEN_COPY.search(value), (path, value)
    elif isinstance(value, dict):
        for key, item in value.items():
            _check_copy(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _check_copy(item, f"{path}[{index}]")


def test_generated_copy_across_states_scenarios_and_county_briefs():
    app = App()
    for code in CHALLENGE_STATES:
        result = app.simulate({"state": code})
        _check_copy(result, code)
        _check_copy(ranking_sentence(result), code)
        _check_copy(to_markdown([result]), code)
        _check_copy(app.assumption_catalog(code), code)
        for stair in (False, True):
            _check_copy(app.insights({"state": code, "single_stair": stair}), code)

    _check_copy(app.lab_assumptions(), "Lab")
    for code in LAB_STATES:
        results = app.lab_results(code)
        _check_copy(results, code)
        for size in range(len(BENCHMARKS) + 1):
            for reforms in combinations(BENCHMARKS, size):
                _check_copy(brief_markdown(code, reforms=list(reforms)), (code, reforms))
        for county in results["counties"]:
            _check_copy(brief_markdown(code, county["fips"]), county["fips"])

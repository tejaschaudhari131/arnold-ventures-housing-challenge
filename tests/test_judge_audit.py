# Copyright 2026 Tejas Chaudhari, Yoon Yik Ng, and Christopher Severns
# SPDX-License-Identifier: Apache-2.0
"""Judge audit side checks: none of them may move a locked headline."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.model.audit import (
    DATASET_USAGE,
    allegheny_lot_check,
    fee_benchmark,
    judge_audit,
    published_band,
    shapley_split,
)
from src.model.case_study import build_case_study, render_markdown
from src.model.engine import simulate_state
from src.model.provenance import untagged_numbers

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def pa(bundle):
    fixtures, assumptions = bundle
    return simulate_state(fixtures, assumptions, "PA", with_decomposition=True)


def test_published_band_is_the_250_draw_config_band(bundle):
    fixtures, assumptions = bundle
    band = published_band(fixtures, assumptions, "PA")
    assert band["draws"] == assumptions.monte_carlo_draws == 250
    assert (round(band["p10"]), round(band["p90"])) == (25769, 74971)
    assert band["p10"] < 46219 < band["p90"]


def test_shapley_split_adds_to_the_package_exactly(pa):
    split = shapley_split(pa)
    assert split["combinations"] == 32
    assert abs(split["residual"]) < 1e-6
    assert split["sum_of_homes"] == split["rounded_total"] == 46219
    homes = {row["reform"]: row["homes"] for row in split["rows"]}
    assert homes == {"adu": 30448, "missing_middle": 10817, "tod": 337, "parking": 1723, "fees": 2894}
    assert abs(sum(row["share"] for row in split["rows"]) - 1.0) < 1e-9


def test_fee_benchmark_is_a_side_check_on_the_uniform_50k_stack(bundle, pa):
    fixtures, assumptions = bundle
    bench = fee_benchmark(fixtures, assumptions, "PA", result=pa)
    assert bench["label"] == "$50k Handbook Benchmark Comparison"
    assert bench["handbook_fee"] == 50000 and bench["handbook_savings"] == 25000
    assert bench["segment_fees"]["single_family"] == 15000
    assert round(bench["fees"]["segment"]) == 1524
    assert round(bench["fees"]["handbook"]) == 2932
    assert round(bench["package"]["segment"]) == 46219
    assert round(bench["package"]["handbook"]) == 47627
    # Only the pipeline fee piece changes, so the package moves by the same amount.
    assert abs(bench["package"]["difference"] - bench["fees"]["difference"]) < 1e-6
    # The headline path is untouched by the new keyword.
    default = simulate_state(fixtures, assumptions, "PA")
    explicit = simulate_state(fixtures, assumptions, "PA", fee_basis="segment")
    assert default["scenarios"] == explicit["scenarios"]
    with pytest.raises(ValueError):
        simulate_state(fixtures, assumptions, "PA", fee_basis="flat")


def test_handbook_fee_rises_with_the_cut_and_vanishes_at_neutral(bundle):
    fixtures, assumptions = bundle
    low = simulate_state(fixtures, assumptions, "PA", {"fee_reduction_fraction": 0.25}, fee_basis="handbook")
    high = simulate_state(fixtures, assumptions, "PA", {"fee_reduction_fraction": 0.75}, fee_basis="handbook")
    assert high["scenarios"]["fees"]["incremental_completions"] > low["scenarios"]["fees"]["incremental_completions"]
    neutral = simulate_state(fixtures, assumptions, "PA", neutral=True, fee_basis="handbook")
    assert neutral["scenarios"]["combined"]["incremental_completions"] == 0


def test_allegheny_lot_check_reads_403843_parcels_without_moving_the_headline(bundle, pa):
    fixtures, assumptions = bundle
    check = allegheny_lot_check(fixtures, assumptions, result=pa)
    assert check["parcels"] == 403843
    assert check["observed_share_at_cutoff"] == pytest.approx(0.690, abs=0.001)
    assert check["observed_share_at_7500"] == pytest.approx(0.517, abs=0.001)
    assert check["imputed_share"] == 0.89
    published, at_5000, at_7500 = check["rows"]
    assert published["lot_share"] == 0.89 and round(published["pa_package"]) == 46219
    assert round(at_5000["pa_adu"]) == 23436 and round(at_7500["pa_adu"]) == 17542
    assert published["allegheny_adu"] > at_5000["allegheny_adu"] > at_7500["allegheny_adu"]
    assert check["provenance"]["parcels"] == "observed"
    assert check["provenance"]["imputed_share"] == "assumed"
    assert round(simulate_state(fixtures, assumptions, "PA")["scenarios"]["combined"]["incremental_completions"]) == 46219


def test_dataset_usage_separates_inputs_validation_and_reference(bundle):
    roles = {row["id"]: row["role"] for row in DATASET_USAGE}
    assert roles["acs"] == roles["census_bps"] == roles["gazetteer"] == "model_input"
    assert roles["fhfa_hpi"] == roles["hud_fmr"] == roles["ntad_stops"] == roles["ms_footprints"] == "validation"
    assert roles["state_gis_portals"] == "reference"
    gaps = " ".join(next(row for row in DATASET_USAGE if row["id"] == "state_gis_portals")["gaps"])
    assert "GRANIT" in gaps and "Erie County only" in gaps
    for name in ("allegheny_lots.json", "transit_inventory.json", "tier1_benchmarks.json", "fixtures.json"):
        assert list((ROOT / "data" / "sample").rglob(name))
    from src.model.playhouse_insights import official_sources_catalog

    fixtures, _ = bundle
    catalog = official_sources_catalog(fixtures)
    summary = catalog["summary"]
    assert summary["families_feeding_model"] + summary["families_validation"] + summary["families_reference"] == 10
    assert all(fam["model_role"] in {"model_input", "validation", "reference"} for fam in catalog["handbook_families"])


def test_judge_audit_and_exports_carry_every_block(bundle):
    from src.web.server import App

    fixtures, assumptions = bundle
    audit = judge_audit(fixtures, assumptions, "PA")
    assert untagged_numbers(audit) == []
    assert round(audit["reconciliation"]["lab_package"]) == 13285
    assert round(audit["reconciliation"]["fees_at_handbook_stack_lab_elasticity"]) == 6414
    assert judge_audit(fixtures, assumptions, "CT")["allegheny_lot_check"] is None
    full_mix = {rid: 1.0 for rid in ("adu", "missing_middle", "tod", "parking", "fees")}
    assert judge_audit(fixtures, assumptions, "PA", reform_weights=full_mix)["reconciliation"]
    assert judge_audit(fixtures, assumptions, "PA", reform_weights={**full_mix, "fees": 0.0})["reconciliation"] is None

    app = App()
    body, _, _ = app.export("PA", "json")
    exported = json.loads(body)["judge_audit"]
    for key in ("uncertainty", "shapley", "fee_benchmark", "allegheny_lot_check", "dataset_usage", "reconciliation"):
        assert exported[key], key
    markdown = app.export("PA", "md")[0].decode("utf-8")
    for heading in (
        "Judge audit: Pennsylvania",
        "exact Shapley, 32 combinations",
        "$50k Handbook Benchmark Comparison",
        "Allegheny parcel lot-share check",
        "Dataset usage",
        "python scripts/check_numbers.py",
    ):
        assert heading in markdown
    assert "Dataset usage" in app.export("all", "md")[0].decode("utf-8")
    simulated = app.simulate({"state": "PA"})
    assert simulated["package_split"]["sum_of_homes"] == 46219
    assert round(simulated["fee_benchmark"]["fees"]["handbook"]) == 2932


def test_case_study_names_data_roles_honestly(bundle):
    fixtures, assumptions = bundle
    study = build_case_study(fixtures, assumptions)
    text = render_markdown(study)
    for stale in ("all on the official data list", "does not use a Pittsburgh parcel file", "cuts half of a $50,000 stack"):
        assert stale not in text
    assert "not on the official state list" in text
    assert "Context only" in text and "Validation only" in text
    assert "Observed parcel cross-check" in text and "403,843" in text
    assert "$15,000 / $25,000 / $40,000" in text
    assert study["lot_check"]["parcels"] == 403843
    assert (ROOT / "docs" / "CASE_STUDY_PA_ALLEGHENY.md").read_text(encoding="utf-8") == text


def test_overclaims_are_gone_from_every_surface():
    from src.deck import render_deck_html
    from src.insight import _REASONS

    deck = render_deck_html()
    assert "Full Official Data Coverage" not in deck
    assert "feed model equations" in deck and "reference only" in deck
    assert deck.count('class="slide') == 16
    assert "Both halve a $50,000" not in _REASONS["fees"]
    model = (ROOT / "docs" / "MODEL_AND_ASSUMPTIONS.md").read_text(encoding="utf-8")
    assert "$50k Handbook Benchmark Comparison" in model
    assert "plus the $50,000 stack" not in model
    assert "| Supply elasticity | 0.80" in model and "1.75" in model and "trims 553 homes" in model
    policy = (ROOT / "docs" / "POLICY_SCENARIO_COMPARISON.md").read_text(encoding="utf-8")
    assert "Deck and video are out of scope" not in policy
    assert "25,769–74,971" in policy


def test_erie_lot_check_is_an_upper_bracket_from_the_official_portal(bundle, pa):
    from src.data.erie_lots import LOT_EDGES_SQFT, load_erie_lots
    from src.model.audit import erie_lot_check

    doc = load_erie_lots()
    assert doc["parcels"] == sum(doc["counts"]) == 112686
    assert tuple(doc["lot_edges_sqft"]) == LOT_EDGES_SQFT
    assert "EPSG:2271" in doc["area_field"] and "all parcel types" in doc["scope"]
    # Aggregates only: nothing that could identify a parcel or owner is stored.
    assert not {"TaxPin", "FullStreet", "owner", "geometry"} & set(doc)
    fixtures, assumptions = bundle
    check = erie_lot_check(fixtures, assumptions, result=pa)
    assert check["observed_share_at_cutoff"] == pytest.approx(0.851, abs=0.001)
    assert check["observed_share_at_7500"] == pytest.approx(0.700, abs=0.001)
    allegheny = allegheny_lot_check(fixtures, assumptions, result=pa)
    # Both observed counties sit below the imputation; Erie (all types) above Allegheny (homes).
    assert allegheny["observed_share_at_cutoff"] < check["observed_share_at_cutoff"] < check["imputed_share"]
    published, erie = check["rows"]
    assert round(published["pa_adu"]) == 30213 and round(erie["pa_adu"]) == 28894
    assert round(erie["pa_package"]) == 44880
    assert check["provenance"]["parcels"] == "observed"
    assert judge_audit(fixtures, assumptions, "PA")["erie_lot_check"]["parcels"] == 112686


def test_published_audit_is_current_and_served_for_the_default_view(bundle):
    from src.model.audit import PUBLISHED_AUDIT, inputs_fingerprint, load_published, published_state
    from src.web.server import App

    committed = json.loads(PUBLISHED_AUDIT.read_text(encoding="utf-8"))
    # A changed input without `python -m src.model.audit --write` fails here.
    assert committed["inputs_fingerprint"] == inputs_fingerprint()
    assert load_published() is not None
    assert set(committed["states"]) == {"PA", "CT", "WI", "UT", "OR", "HI", "AZ", "VA", "TN", "RI", "NH"}
    fixtures, assumptions = bundle
    for code in ("PA", "NH"):
        fresh = json.loads(json.dumps(published_state(fixtures, assumptions, code)))
        assert fresh == committed["states"][code], code

    app = App()
    full = {"adu": 1, "missing_middle": 1, "tod": 1, "parking": 1, "fees": 1}
    assert app.audit({"state": "VA", "reforms": full}) == committed["states"]["VA"]["audit"]
    sens = app.sensitivity({"state": "VA", "scenario": "combined", "draws": 250, "reforms": full})
    assert sens["monte_carlo"] == committed["states"]["VA"]["sensitivity"]["monte_carlo"]
    assert sens["tornado"] == committed["states"]["VA"]["sensitivity"]["tornado"]
    # Overrides and partial mixes are never served from the file.
    custom = app.audit({"state": "PA", "overrides": {"supply_elasticity": 1.0}})
    assert round(custom["uncertainty"]["p10"]) != round(committed["states"]["PA"]["audit"]["uncertainty"]["p10"])
    assert app.audit({"state": "PA", "reforms": {**full, "fees": 0}})["reconciliation"] is None


def test_stale_published_audit_is_ignored(tmp_path):
    from src.model.audit import load_published

    stale = tmp_path / "published_audit.json"
    stale.write_text(json.dumps({"inputs_fingerprint": "0" * 16, "states": {}}), encoding="utf-8")
    cache = __import__("src.model.audit", fromlist=["_PUBLISHED"])._PUBLISHED
    saved = dict(cache)
    cache.clear()
    try:
        assert load_published(stale) is None
    finally:
        cache.clear()
        cache.update(saved)

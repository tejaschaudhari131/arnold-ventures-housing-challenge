# Copyright 2026 Tejas Chaudhari, Yoon Yik Ng, and Christopher Severns
# SPDX-License-Identifier: Apache-2.0
"""Judge audit readouts for the Screening engine.

Every block here is a side check. None of them changes a published headline.

1. ``published_band``: the seeded Monte Carlo p10-p90 for the package at the
   published draw count in ``config/assumptions.yaml`` (250 draws).
2. ``shapley_split``: the exact Shapley allocation over all 32 on/off
   combinations of the five reforms, rounded so the integers add up to the
   rounded package.
3. ``fee_benchmark``: the "$50k Handbook Benchmark Comparison". The published
   fee scenario halves segment fees ($15,000 single-family, $25,000 2-4 unit,
   $40,000 5+). This reruns the same equations with the uniform $50,000 stack.
4. ``allegheny_lot_check`` and ``erie_lot_check``: the 403,843 WPRDC Allegheny
   County residential parcels and the 112,686 PASDA Erie County parcels against
   Pennsylvania's imputed 0.89 ADU lot share.
5. ``dataset_usage``: which datasets feed equations, which only validate or
   give context, and which are reference-only portals.
6. ``reconciliation``: the parameter differences behind the Screening-to-Lab
   gap for Pennsylvania.
"""

from __future__ import annotations

import json
from collections import OrderedDict
from pathlib import Path
from typing import Any

from src.model.engine import REFORM_IDS, simulate_state
from src.model.equations import largest_remainder, share_at_least
from src.model.provenance import stamp_tree
from src.model.sensitivity import monte_carlo

ROOT = Path(__file__).resolve().parents[2]
ALLEGHENY_LOTS = ROOT / "data" / "sample" / "lab" / "allegheny_lots.json"
ALLEGHENY_FIPS = "42003"
ERIE_LOTS = ROOT / "data" / "sample" / "erie_lots.json"
ERIE_FIPS = "42049"
FEE_BENCHMARK_LABEL = "$50k Handbook Benchmark Comparison"
REFORM_LABELS = {
    "adu": "Accessory dwelling units",
    "missing_middle": "Missing middle",
    "tod": "Transit-oriented density",
    "parking": "Parking reform",
    "fees": "Fee reduction",
}
VERIFY_COMMANDS = [
    "python scripts/check_numbers.py",
    "python -m src.lab.check",
]

_CACHE: OrderedDict[str, Any] = OrderedDict()
_CACHE_LIMIT = 64


def _cached(key: tuple[Any, ...], build: Any) -> Any:
    text = json.dumps(key, sort_keys=True, default=str)
    if text in _CACHE:
        _CACHE.move_to_end(text)
        return _CACHE[text]
    value = build()
    _CACHE[text] = value
    if len(_CACHE) > _CACHE_LIMIT:
        _CACHE.popitem(last=False)
    return value


def _package(result: dict[str, Any]) -> float:
    return float(result["scenarios"]["combined"]["incremental_completions"])


def published_band(
    fixtures: dict[str, Any],
    assumptions: Any,
    state: str,
    overrides: dict[str, Any] | None = None,
    reform_weights: dict[str, Any] | None = None,
    draws: int | None = None,
) -> dict[str, Any]:
    """Package p10-p90 at the published draw count and seed."""
    count = int(draws if draws is not None else assumptions.monte_carlo_draws)

    def build() -> dict[str, Any]:
        mc = monte_carlo(
            fixtures,
            assumptions,
            state,
            "combined",
            draws=count,
            overrides=overrides,
            reform_weights=reform_weights,
        )
        return {
            "scenario": "combined",
            "p10": float(mc["p10"]),
            "p50": float(mc["p50"]),
            "p90": float(mc["p90"]),
            "draws": int(mc["draws"]),
            "seed": int(mc["seed"]),
            "crosses_zero": bool(mc["crosses_zero"]),
            "source": "src/model/sensitivity.py monte_carlo (seeded triangular draws over the published bands)",
            "provenance": {"p10": "calculated", "p50": "calculated", "p90": "calculated", "draws": "assumed", "seed": "assumed"},
        }

    return _cached(("band", state, overrides or {}, reform_weights, count), build)


def shapley_split(result: dict[str, Any]) -> dict[str, Any]:
    """Each reform's interaction-adjusted share of the package.

    Shapley values are efficient: they add up to the package minus the
    all-off run, which is zero. Integers use largest-remainder rounding so the
    table adds up to the rounded package exactly.
    """
    decomposition = result.get("decomposition")
    if not decomposition:
        raise ValueError("simulate_state(..., with_decomposition=True) is required")
    shapley = {rid: float(decomposition["shapley"][rid]) for rid in REFORM_IDS}
    total = float(decomposition["total"])
    rounded_total = round(total)
    integers = largest_remainder([max(0.0, shapley[rid]) for rid in REFORM_IDS], rounded_total)
    if any(value < 0 for value in shapley.values()):
        integers = [round(shapley[rid]) for rid in REFORM_IDS]
    ordered = {step["reform"]: float(step["increment"]) for step in decomposition["ordered"]}
    rows = []
    for index, rid in enumerate(REFORM_IDS):
        rows.append(
            {
                "reform": rid,
                "label": REFORM_LABELS[rid],
                "shapley": shapley[rid],
                "homes": int(integers[index]),
                "share": 0.0 if total == 0 else shapley[rid] / total,
                "standalone": float(result["scenarios"][rid]["incremental_completions"]),
                "ordered_increment": ordered.get(rid, 0.0),
            }
        )
    residual = sum(shapley.values()) - total
    return stamp_tree({
        "method": (
            "Exact Shapley value over all 32 on/off combinations of the five reforms. Each reform's share is its "
            "average marginal contribution across every order in which the package could be assembled, so "
            "interactions (shared lots, shared absorption, fee and parking savings inside other pro formas) are "
            "split evenly instead of credited to whichever reform is added last."
        ),
        "combinations": 2 ** len(REFORM_IDS),
        "rows": rows,
        "total": total,
        "rounded_total": rounded_total,
        "sum_of_homes": sum(row["homes"] for row in rows),
        "residual": residual,
        "sum_of_standalone": sum(row["standalone"] for row in rows),
        "order": list(decomposition["order"]),
        "source": "src/model/engine.py package_decomposition",
    })


def fee_benchmark(
    fixtures: dict[str, Any],
    assumptions: Any,
    state: str,
    overrides: dict[str, Any] | None = None,
    reform_weights: dict[str, Any] | None = None,
    result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Published segment-fee scenario beside the uniform $50,000 Handbook stack."""
    published = result or simulate_state(fixtures, assumptions, state, overrides, reform_weights=reform_weights)
    handbook = _cached(
        ("fee_benchmark", state, overrides or {}, reform_weights),
        lambda: simulate_state(fixtures, assumptions, state, overrides, reform_weights=reform_weights, fee_basis="handbook"),
    )
    params = assumptions.resolve(state, overrides)
    cut = float(params["fee_reduction_fraction"])
    segment_fees = {
        "single_family": float(params["sf_fee_per_unit"]),
        "two_to_four": float(params["mm_fee_per_unit"]),
        "five_plus": float(params["tod_fee_per_unit"]),
    }
    stack = float(params["fee_challenge_baseline"])

    def pair(key: str) -> dict[str, float]:
        seg = float(published["scenarios"][key]["incremental_completions"])
        hb = float(handbook["scenarios"][key]["incremental_completions"])
        return {"segment": seg, "handbook": hb, "difference": hb - seg}

    assumed_fees = {name: "assumed" for name in segment_fees}
    return stamp_tree({
        "label": FEE_BENCHMARK_LABEL,
        "headline_basis": "segment",
        "fee_reduction_fraction": cut,
        "segment_fees": {**segment_fees, "provenance": assumed_fees},
        "segment_savings": {name: fee * cut for name, fee in segment_fees.items()},
        "handbook_fee": stack,
        "handbook_savings": stack * cut,
        "fees": pair("fees"),
        "package": pair("combined"),
        "note": (
            f"The published fee scenario halves each segment's own fee (${segment_fees['single_family']:,.0f} "
            f"single-family, ${segment_fees['two_to_four']:,.0f} 2-4 unit, ${segment_fees['five_plus']:,.0f} 5+). "
            f"The Handbook benchmark is a uniform ${stack:,.0f} stack in every segment. This side comparison "
            "reruns the same pipeline equation with that stack. Zoning pro formas keep their own fees. "
            "The locked headline uses the segment fees and does not change."
        ),
        "source": "src/model/engine.py simulate_state(fee_basis='handbook')",
        "provenance": {"handbook_fee": "assumed", "fee_reduction_fraction": "assumed"},
    })


def _bins(edges: list[float], counts: list[float]) -> list[dict[str, float]]:
    bins = []
    for index, low in enumerate(edges):
        high = edges[index + 1] if index + 1 < len(edges) else 1.0e9
        bins.append({"min_sqft": float(low), "max_sqft": float(high), "n": float(counts[index])})
    return bins


def _merge(groups: list[dict[str, Any]], weights: list[float]) -> list[float]:
    size = len(groups[0]["counts"])
    return [sum(weight * float(group["counts"][i]) for group, weight in zip(groups, weights)) for i in range(size)]


def allegheny_lot_check(
    fixtures: dict[str, Any],
    assumptions: Any,
    overrides: dict[str, Any] | None = None,
    reform_weights: dict[str, Any] | None = None,
    result: dict[str, Any] | None = None,
    path: Path = ALLEGHENY_LOTS,
) -> dict[str, Any]:
    """Observed Allegheny lot shares against Pennsylvania's imputed ADU lot screen."""
    doc = json.loads(path.read_text(encoding="utf-8"))
    params = assumptions.resolve("PA", overrides)
    cutoff = float(params["adu_semi_min_lot_sqft"])
    attached_weight = float(params["adu_attached_eligible_share"])
    edges = [float(edge) for edge in doc["lot_edges_sqft"]]
    groups = doc["groups"]
    everything = list(groups.values())
    detached = [group for key, group in groups.items() if key.endswith(":detached")]
    attached = [group for key, group in groups.items() if key.endswith(":attached")]
    all_bins = _bins(edges, _merge(everything, [1.0] * len(everything)))
    host_bins = _bins(
        edges,
        _merge(detached + attached, [1.0] * len(detached) + [attached_weight] * len(attached)),
    )
    parcels = int(sum(int(group["parcels"]) for group in everything))
    share_cutoff = share_at_least(all_bins, cutoff)
    share_7500 = share_at_least(all_bins, 7500.0)
    host_cutoff = share_at_least(host_bins, cutoff)
    imputed = float(params["imputed_lot_feasible_share"])

    published = result or simulate_state(fixtures, assumptions, "PA", overrides, reform_weights=reform_weights)

    def run(share: float) -> dict[str, Any]:
        side = _cached(
            ("lot_check", overrides or {}, reform_weights, round(share, 6)),
            lambda: simulate_state(fixtures, assumptions, "PA", overrides, reform_weights=reform_weights, lot_share_override=share),
        )
        return _lot_row(side, share)

    rows = [_lot_row(published, float(published["lot_feasible_share"]), label="Published (imputed)")]
    rows.append({**run(share_cutoff), "label": f"Allegheny parcels >= {cutoff:,.0f} sq ft"})
    rows.append({**run(share_7500), "label": "Allegheny parcels >= 7,500 sq ft"})
    for row in rows[1:]:
        row["pa_adu_change"] = row["pa_adu"] - rows[0]["pa_adu"]
        row["pa_package_change"] = row["pa_package"] - rows[0]["pa_package"]
        row["allegheny_adu_change"] = row["allegheny_adu"] - rows[0]["allegheny_adu"]
    rows[0].update({"pa_adu_change": 0.0, "pa_package_change": 0.0, "allegheny_adu_change": 0})
    rows[0]["provenance"] = {"lot_share": "assumed"}
    return stamp_tree({
        "source": doc["source"],
        "resource_id": doc["resource_id"],
        "license": doc["license"],
        "file": "data/sample/lab/allegheny_lots.json",
        "parcels": parcels,
        "cutoff_sqft": cutoff,
        "observed_share_at_cutoff": share_cutoff,
        "observed_share_at_7500": share_7500,
        "host_weighted_share_at_cutoff": host_cutoff,
        "attached_weight": attached_weight,
        "imputed_share": imputed,
        "gap_vs_imputed": share_cutoff - imputed,
        "rows": rows,
        "note": (
            f"{parcels:,} observed Allegheny single-family and townhouse/rowhouse parcels (WPRDC, CC0; 2012 "
            f"base-year assessed lot areas). {share_cutoff:.1%} are at least {cutoff:,.0f} sq ft and "
            f"{share_7500:.1%} are at least 7,500 sq ft, against the {imputed:.0%} share Pennsylvania imputes "
            "from Connecticut and Wisconsin. Allegheny contains Pittsburgh and is more built-up than most of "
            "Pennsylvania, so its lots are likely smaller than the state's; the statewide rerun is a lower-side "
            "sensitivity, not a replacement. The published headline keeps the imputed share."
        ),
        "provenance": {
            "parcels": "observed",
            "cutoff_sqft": "assumed",
            "attached_weight": "assumed",
            "imputed_share": "assumed",
        },
    })


def _lot_row(result: dict[str, Any], share: float, label: str = "") -> dict[str, Any]:
    county = next(row for row in result["counties"] if row["fips"] == ALLEGHENY_FIPS)
    return {
        "label": label,
        "lot_share": share,
        "pa_adu": float(result["scenarios"]["adu"]["incremental_completions"]),
        "pa_package": _package(result),
        "allegheny_adu": int(county["adu"]),
        "allegheny_package": int(county["combined"]),
    }


def erie_lot_check(
    fixtures: dict[str, Any],
    assumptions: Any,
    overrides: dict[str, Any] | None = None,
    reform_weights: dict[str, Any] | None = None,
    result: dict[str, Any] | None = None,
    path: Path = ERIE_LOTS,
) -> dict[str, Any]:
    """Observed Erie County lot shares (PASDA, all parcel types) against the imputed screen.

    The layer has no land-use field, so farms, commercial, and vacant parcels are
    included. Large non-residential parcels push the share up, so this is an
    upper-side bracket; Allegheny's single-family parcels are the lower side.
    """
    doc = json.loads(path.read_text(encoding="utf-8"))
    params = assumptions.resolve("PA", overrides)
    cutoff = float(params["adu_semi_min_lot_sqft"])
    bins = _bins([float(edge) for edge in doc["lot_edges_sqft"]], [float(n) for n in doc["counts"]])
    share_cutoff = share_at_least(bins, cutoff)
    share_7500 = share_at_least(bins, 7500.0)
    imputed = float(params["imputed_lot_feasible_share"])
    published = result or simulate_state(fixtures, assumptions, "PA", overrides, reform_weights=reform_weights)
    side = _cached(
        ("lot_check", overrides or {}, reform_weights, round(share_cutoff, 6)),
        lambda: simulate_state(fixtures, assumptions, "PA", overrides, reform_weights=reform_weights, lot_share_override=share_cutoff),
    )

    def row(run: dict[str, Any], share: float, label: str) -> dict[str, Any]:
        county = next(item for item in run["counties"] if item["fips"] == ERIE_FIPS)
        return {
            "label": label,
            "lot_share": share,
            "pa_adu": float(run["scenarios"]["adu"]["incremental_completions"]),
            "pa_package": _package(run),
            "erie_adu": int(county["adu"]),
        }

    rows = [
        {**row(published, float(published["lot_feasible_share"]), "Published (imputed)"), "provenance": {"lot_share": "assumed"}},
        row(side, share_cutoff, f"Erie parcels >= {cutoff:,.0f} sq ft (all types)"),
    ]
    rows[1]["pa_adu_change"] = rows[1]["pa_adu"] - rows[0]["pa_adu"]
    rows[0]["pa_adu_change"] = 0.0
    parcels = int(doc["parcels"])
    return stamp_tree({
        "source": doc["source"],
        "layer": doc["layer"],
        "access_date": doc["access_date"],
        "scope": doc["scope"],
        "file": "data/sample/erie_lots.json",
        "parcels": parcels,
        "cutoff_sqft": cutoff,
        "observed_share_at_cutoff": share_cutoff,
        "observed_share_at_7500": share_7500,
        "imputed_share": imputed,
        "gap_vs_imputed": share_cutoff - imputed,
        "rows": rows,
        "note": (
            f"{parcels:,} Erie County parcels from PASDA, Pennsylvania's official portal. The layer has no land-use "
            f"field, so every parcel type is counted. {share_cutoff:.1%} are at least {cutoff:,.0f} sq ft and "
            f"{share_7500:.1%} at least 7,500 sq ft. Farms, commercial, and vacant land raise that share, so it is "
            f"an upper-side bracket. Even so it sits below the {imputed:.0%} imputation, as does Allegheny's "
            "single-family share: both observed counties suggest the imputed screen is generous for Pennsylvania. "
            "The published headline keeps the imputed share."
        ),
        "provenance": {"parcels": "observed", "cutoff_sqft": "assumed", "imputed_share": "assumed"},
    })


# Where each dataset family enters the tool. "model_input" feeds an equation
# behind a published number. "validation" checks or contextualizes a number
# without moving it. "reference" is catalogued only.
DATASET_USAGE: list[dict[str, Any]] = [
    {
        "id": "acs",
        "name": "Census ACS 5-year (2019-2023 Screening; 2020-2024 Lab)",
        "role": "model_input",
        "used_for": "Housing stock by structure type, tenure, median value and rent, income, pre-1940 share, transit commute share.",
        "where": "data/sample/fixtures.json; data/sample/lab/PA.json, NH.json",
    },
    {
        "id": "census_bps",
        "name": "Census Building Permits Survey county files (2022-2024; 2023-2025 for PA and NH)",
        "role": "model_input",
        "used_for": "Baseline permit run-rate by segment and the pipeline that the fee and parking shocks move.",
        "where": "data/sample/fixtures.json; data/sample/lab/PA.json, NH.json",
    },
    {
        "id": "gazetteer",
        "name": "Census 2024 county gazetteer",
        "role": "model_input",
        "used_for": "Land area for the urban/suburban/rural context that sets parking ratios; interior points for the map.",
        "where": "data/sample/fixtures.json; data/sample/county_points.json",
    },
    {
        "id": "tier1_parcels",
        "name": "Tier-1 state parcel extracts: Connecticut CAMA and Wisconsin statewide parcel lot bins, Utah Housing Unit Inventory mean lot, Hawaii State Land Use urban share",
        "role": "model_input",
        "used_for": "ADU lot screen (CT, WI bins; UT lognormal from the mean) and Hawaii's geographic eligibility. Midpoint of CT and WI sets the 0.89 imputed share for tier-2 states.",
        "where": "data/sample/tier1_benchmarks.json; fixtures.json tier1 blocks",
    },
    {
        "id": "wprdc_allegheny",
        "name": "WPRDC Allegheny County Property Assessments lot-area bins (403,843 parcels)",
        "role": "model_input",
        "used_for": "Lab host-lot grid for Allegheny County. In Screening it is a validation check only (see the Allegheny lot-share check).",
        "where": "data/sample/lab/allegheny_lots.json",
    },
    {
        "id": "pasda_erie",
        "name": "PASDA Erie County Parcels lot-area bins (112,686 parcels, all types)",
        "role": "validation",
        "used_for": "Second observed Pennsylvania county for the lot-share check, from the official state portal. The layer has no land-use field, so it is an upper-side bracket. Not an equation input.",
        "where": "data/sample/erie_lots.json (refresh: python -m src.data.erie_lots)",
    },
    {
        "id": "transit_inventory",
        "name": "Screened major-transit inventory (agency rail and BRT stations, frequent bus route miles)",
        "role": "model_input",
        "used_for": "Transit-oriented density walkshed area.",
        "where": "data/sample/transit_inventory.json",
    },
    {
        "id": "fhfa_hpi",
        "name": "FHFA All-Transactions state house-price index",
        "role": "validation",
        "used_for": "Price change since 2020, reported beside results. Not an equation input.",
        "where": "fixtures.json fhfa_hpi_*; result field fhfa_change_since_2020",
    },
    {
        "id": "census_pep",
        "name": "Census population estimates (NST-EST2024)",
        "role": "validation",
        "used_for": "Annual population growth, reported as context. Not an equation input.",
        "where": "fixtures.json pop_growth_annual",
    },
    {
        "id": "bls",
        "name": "BLS construction employment (CES) and materials PPI",
        "role": "validation",
        "used_for": "Workforce and cost context in the data hub and single-stair screen. Does not move the headline.",
        "where": "data/sample/official_sources.json",
    },
    {
        "id": "hud_fmr",
        "name": "HUD FY2026 Fair Market Rents",
        "role": "validation",
        "used_for": "Rent cross-check in the Lab Why drawer and AMI breakeven screen. Lab results do not change when it is missing.",
        "where": "data/sample/lab/PA.json, NH.json hud_fmr",
    },
    {
        "id": "acs_b25004",
        "name": "ACS B25004 vacancy status",
        "role": "validation",
        "used_for": "Vacancy context card. Not an equation input.",
        "where": "data/sample/official_sources.json",
    },
    {
        "id": "ntad_stops",
        "name": "USDOT NTAD National Transit Map stop counts",
        "role": "validation",
        "used_for": "Context beside the screened transit inventory. The walkshed uses the screened inventory, not these counts.",
        "where": "data/sample/official_sources.json",
    },
    {
        "id": "ms_footprints",
        "name": "Microsoft US Building Footprints v2 summary counts",
        "role": "validation",
        "used_for": "Footprints-per-home context. No geometry is redistributed.",
        "where": "data/sample/official_sources.json",
    },
    {
        "id": "state_gis_portals",
        "name": "Eleven official state GIS portals (PASDA, NH GRANIT, and nine others)",
        "role": "reference",
        "used_for": "Catalogued record counts only. Not used by either model.",
        "where": "data/sample/official_sources.json states[*].portal, gis",
        "gaps": [
            "NH GRANIT's statewide parcel mosaic has no usable parcel areas, so it cannot produce lot-size bins for New Hampshire.",
            "PASDA's public parcel layer covers Erie County only; there is no statewide Pennsylvania parcel file.",
            "Oregon (Metro RLIS covers the Portland area only), Tennessee (parcel files by request), Virginia (local coverage varies), Arizona, and Rhode Island supply no statewide lot-size distribution; Screening uses the imputed share there.",
        ],
    },
]
ROLE_LABELS = {
    "model_input": "Feeds model equations",
    "validation": "Validation or context only",
    "reference": "Reference only",
}


def dataset_usage() -> dict[str, Any]:
    groups = {role: [row for row in DATASET_USAGE if row["role"] == role] for role in ROLE_LABELS}
    return {
        "roles": ROLE_LABELS,
        "rows": DATASET_USAGE,
        "counts": {role: len(rows) for role, rows in groups.items()},
        "note": (
            "Only the model-input rows move a published number. Validation rows check or explain a result. "
            "Reference rows are catalogued portals; a record count is not a model input."
        ),
    }


def reconciliation(fixtures: dict[str, Any], assumptions: Any, result: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Pennsylvania Screening-to-Lab parameter differences, published defaults only."""
    from src.adu_fee_note import comparison
    from src.lab.config import param_spec
    from src.lab.results import load_results

    try:
        lab = load_results("PA", allow_compute=False)
    except (FileNotFoundError, OSError):
        return None
    core = result or simulate_state(fixtures, assumptions, "PA")
    params = assumptions.resolve("PA")
    bridge = comparison("PA")
    hb = _cached(("fee_benchmark", "PA", {}, None), lambda: simulate_state(fixtures, assumptions, "PA", fee_basis="handbook"))
    lab_rows = lab["statewide"]["results"]
    lab_eps = float(param_spec("pipeline_sigma")["elasticity_central"])
    core_eps = float(params["supply_elasticity"])
    core_fees = float(core["scenarios"]["fees"]["incremental_completions"])
    hb_fees = float(hb["scenarios"]["fees"]["incremental_completions"])
    # The fee shock is dQ = Q x elasticity x savings / cost, linear in elasticity.
    hb_fees_lab_eps = hb_fees * lab_eps / core_eps
    combined = core["scenarios"]["combined"]
    rows = [
        {
            "driver": "ADU fee",
            "screening": f"${params['adu_fee_per_unit']:,.0f} per ADU (adu_fee_per_unit, assumed)",
            "lab": f"${bridge['lab_fee']:,.0f} Handbook stack on every home, including ADUs",
            "effect": f"Lab ADUs {bridge['lab_adu']:,} at $50,000; {bridge['after_fee']:,} at $6,000.",
        },
        {
            "driver": "ADU valuation and lags",
            "screening": "Homeowner yield (4.5% cap rate, rent x 0.85, no operating share) and its own adoption hazard",
            "lab": "Rental valuation with explicit adoption and build lags",
            "effect": (
                f"Lab ADUs rise to {bridge['after_yield']:,} with homeowner valuation and {bridge['after_lags']:,} without lags, "
                f"against Screening's {round(core['scenarios']['adu']['incremental_completions']):,}."
            ),
        },
        {
            "driver": "Fee-shock basis",
            "screening": "Half of segment fees ($15,000 / $25,000 / $40,000)",
            "lab": "Half of the uniform $50,000 Handbook stack",
            "effect": f"Screening fee scenario {round(core_fees):,} on segment fees; {round(hb_fees):,} on the $50,000 stack.",
        },
        {
            "driver": "Supply elasticity",
            "screening": f"{core_eps:.2f} (assumed; band 0.35-1.60)",
            "lab": f"{lab_eps:.2f} (Saiz 2010 metro mean, calibrated through pipeline_sigma)",
            "effect": (
                f"At the $50,000 stack and elasticity {lab_eps:.2f}, Screening's fee scenario would be {round(hb_fees_lab_eps):,}, "
                f"against the Lab's {round(lab_rows['fees']['central']):,}."
            ),
        },
        {
            "driver": "Absorption cap",
            "screening": "Missing middle and TOD share a county merchant cap (absorption_ratio 0.75)",
            "lab": "No merchant absorption cap; five-year hazards pace delivery",
            "effect": (
                f"The cap binds in Pennsylvania's package and trims {round(float(combined.get('binding_amount') or 0.0)):,} homes "
                f"(uncapped {round(float(combined['uncapped_potential'])):,}). It narrows the gap rather than causing it."
            ),
        },
        {
            "driver": "Scope",
            "screening": "Five reforms including transit-oriented density",
            "lab": "Four small-home benchmarks; TOD not modeled",
            "effect": f"Screening TOD adds {round(core['scenarios']['tod']['incremental_completions']):,} standalone.",
        },
    ]
    return {
        "state": "PA",
        "screening_package": _package(core),
        "lab_package": float(lab_rows["package"]["central"]),
        "gap": _package(core) - float(lab_rows["package"]["central"]),
        "lab_fingerprint": lab.get("fingerprint"),
        "rows": rows,
        "fees_at_handbook_stack": hb_fees,
        "fees_at_handbook_stack_lab_elasticity": hb_fees_lab_eps,
        "lab_elasticity": lab_eps,
        "screening_elasticity": core_eps,
        "provenance": {"lab_elasticity": "assumed", "screening_elasticity": "assumed"},
    }


def judge_audit(
    fixtures: dict[str, Any],
    assumptions: Any,
    state: str,
    overrides: dict[str, Any] | None = None,
    reform_weights: dict[str, Any] | None = None,
    result: dict[str, Any] | None = None,
    draws: int | None = None,
) -> dict[str, Any]:
    """Everything a reviewer needs to re-derive the Screening headline from one export."""
    if result is None or "decomposition" not in result:
        result = simulate_state(
            fixtures, assumptions, state, overrides, reform_weights=reform_weights, with_decomposition=True
        )
    band = published_band(fixtures, assumptions, state, overrides, reform_weights, draws)
    pa = state == "PA"
    default_view = is_default_view(overrides, reform_weights)
    return stamp_tree({
        "state": state,
        "name": result["name"],
        "headline": {
            "package": _package(result),
            "baseline": float(result["baseline_completions_5yr"]),
            "p10": band["p10"],
            "p90": band["p90"],
            "draws": band["draws"],
        },
        "uncertainty": band,
        "shapley": shapley_split(result),
        "fee_benchmark": fee_benchmark(fixtures, assumptions, state, overrides, reform_weights, result),
        "allegheny_lot_check": (
            allegheny_lot_check(fixtures, assumptions, overrides, reform_weights, result) if pa else None
        ),
        "erie_lot_check": erie_lot_check(fixtures, assumptions, overrides, reform_weights, result) if pa else None,
        "reconciliation": reconciliation(fixtures, assumptions) if pa and default_view else None,
        "dataset_usage": dataset_usage(),
        "verify": {
            "commands": VERIFY_COMMANDS,
            "note": "Both commands finish in under a minute and check every locked headline and Lab fingerprint.",
        },
    })


def audit_markdown(audit: dict[str, Any]) -> str:
    """The same audit as a Markdown section for the export."""
    head = audit["headline"]
    lines = [
        f"## Judge audit: {audit['name']}",
        "",
        f"Package {head['package']:,.0f} extra homes over five years (likely {head['p10']:,.0f}-{head['p90']:,.0f}, "
        f"10th-90th percentile of {head['draws']} seeded draws) on a baseline of {head['baseline']:,.0f}.",
        "",
        "### Package split (exact Shapley, 32 combinations)",
        "",
        "| Reform | Shapley share | Homes | Standalone |",
        "| ------ | ------------: | ----: | ---------: |",
    ]
    split = audit["shapley"]
    for row in split["rows"]:
        lines.append(f"| {row['label']} | {row['share']:.1%} | {row['homes']:,} | {row['standalone']:,.0f} |")
    lines.append(f"| **Package** | 100% | {split['sum_of_homes']:,} | {split['sum_of_standalone']:,.0f} (sum, not the package) |")
    fee = audit["fee_benchmark"]
    lines += [
        "",
        f"### {fee['label']}",
        "",
        "| Readout | Segment fees (published) | Uniform $50,000 stack | Difference |",
        "| ------- | -----------------------: | --------------------: | ---------: |",
        f"| Fee scenario | {fee['fees']['segment']:,.0f} | {fee['fees']['handbook']:,.0f} | {fee['fees']['difference']:+,.0f} |",
        f"| Package | {fee['package']['segment']:,.0f} | {fee['package']['handbook']:,.0f} | {fee['package']['difference']:+,.0f} |",
        "",
        fee["note"],
    ]
    lot = audit.get("allegheny_lot_check")
    if lot:
        lines += [
            "",
            "### Allegheny parcel lot-share check",
            "",
            "| Lot share | Share | PA ADUs | PA package | Allegheny ADUs |",
            "| --------- | ----: | ------: | ---------: | -------------: |",
        ]
        for row in lot["rows"]:
            lines.append(
                f"| {row['label']} | {row['lot_share']:.3f} | {row['pa_adu']:,.0f} | {row['pa_package']:,.0f} | {row['allegheny_adu']:,} |"
            )
        lines += ["", lot["note"]]
    erie = audit.get("erie_lot_check")
    if erie:
        lines += [
            "",
            "### Erie County parcel lot-share check (PASDA, official portal)",
            "",
            "| Lot share | Share | PA ADUs | PA package | Erie ADUs |",
            "| --------- | ----: | ------: | ---------: | --------: |",
        ]
        for row in erie["rows"]:
            lines.append(
                f"| {row['label']} | {row['lot_share']:.3f} | {row['pa_adu']:,.0f} | {row['pa_package']:,.0f} | {row['erie_adu']:,} |"
            )
        lines += ["", erie["note"]]
    rec = audit.get("reconciliation")
    if rec:
        lines += [
            "",
            "### Screening vs. Lab reconciliation (Pennsylvania)",
            "",
            f"Screening {rec['screening_package']:,.0f}; Lab {rec['lab_package']:,.0f}; gap {rec['gap']:,.0f}.",
            "",
            "| Driver | Screening | Lab | Effect |",
            "| ------ | --------- | --- | ------ |",
        ]
        for row in rec["rows"]:
            lines.append(f"| {row['driver']} | {row['screening']} | {row['lab']} | {row['effect']} |")
    lines.append(dataset_usage_markdown(audit["dataset_usage"]).rstrip("\n"))
    lines += ["", "Verify in under a minute: " + "; ".join(f"`{cmd}`" for cmd in audit["verify"]["commands"]) + "."]
    return "\n".join(lines) + "\n"


def dataset_usage_markdown(usage: dict[str, Any]) -> str:
    lines = ["", "### Dataset usage", "", "| Dataset | Role | Used for |", "| ------- | ---- | -------- |"]
    for row in usage["rows"]:
        lines.append(f"| {row['name']} | {usage['roles'][row['role']]} | {row['used_for']} |")
    lines.append("")
    lines.append(usage["note"])
    for row in usage["rows"]:
        for gap in row.get("gaps", []):
            lines.append("")
            lines.append(f"Data gap: {gap}")
    return "\n".join(lines) + "\n"


# --- Published default-view audit --------------------------------------------
# The live site serves the default view of every state from this committed
# file, so a cold serverless start does not rerun 250 draws. Overrides and
# custom reform mixes are always computed live. The file carries a fingerprint
# of every input; if any input changes without a rebuild, the server ignores the
# file and computes live, and tests/test_judge_audit.py fails.

PUBLISHED_AUDIT = ROOT / "data" / "sample" / "published_audit.json"
_FINGERPRINT_DIRS = ("config", "data/sample", "src/model", "src/lab", "src/data")
_FINGERPRINT_FILES = ("src/adu_fee_note.py", "src/plain.py", "src/insight.py")
_FINGERPRINT_SUFFIXES = {".py", ".yaml", ".yml", ".json"}


def inputs_fingerprint() -> str:
    import hashlib

    paths = []
    for folder in _FINGERPRINT_DIRS:
        for path in (ROOT / folder).rglob("*"):
            if path.is_file() and path.suffix in _FINGERPRINT_SUFFIXES and "__pycache__" not in path.parts:
                paths.append(path)
    paths += [ROOT / name for name in _FINGERPRINT_FILES]
    digest = hashlib.sha256()
    # Sort by the POSIX string: WindowsPath ordering is case-insensitive, PosixPath is not.
    for path in sorted(set(paths), key=lambda item: item.relative_to(ROOT).as_posix()):
        if path == PUBLISHED_AUDIT:
            continue
        digest.update(path.relative_to(ROOT).as_posix().encode())
        digest.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()[:16]


def _round_floats(node: Any, digits: int = 4) -> Any:
    if isinstance(node, float):
        return round(node, digits)
    if isinstance(node, dict):
        return {key: _round_floats(value, digits) for key, value in node.items()}
    if isinstance(node, list):
        return [_round_floats(value, digits) for value in node]
    return node


def published_state(fixtures: dict[str, Any], assumptions: Any, state: str) -> dict[str, Any]:
    """Default-view audit and package sensitivity for one state, rounded for the committed file."""
    from src.model.sensitivity import tornado

    return _round_floats(
        {
            "audit": judge_audit(fixtures, assumptions, state),
            "sensitivity": {
                "tornado": tornado(fixtures, assumptions, state, "combined"),
                "monte_carlo": monte_carlo(fixtures, assumptions, state, "combined", draws=assumptions.monte_carlo_draws),
            },
        }
    )


def build_published(fixtures: dict[str, Any], assumptions: Any) -> dict[str, Any]:
    from src.data.schema import CHALLENGE_STATES

    return {
        "note": (
            "Default-view judge audit and package sensitivity for every state. Regenerate with "
            "`python -m src.model.audit --write`. Floats are rounded to 4 decimals."
        ),
        "inputs_fingerprint": inputs_fingerprint(),
        "states": {code: published_state(fixtures, assumptions, code) for code in CHALLENGE_STATES},
    }


_PUBLISHED: dict[str, Any] = {}


def load_published(path: Path = PUBLISHED_AUDIT) -> dict[str, Any] | None:
    """The committed file, or None when it is missing or its inputs changed."""
    if "doc" not in _PUBLISHED:
        doc = None
        if path.is_file():
            candidate = json.loads(path.read_text(encoding="utf-8"))
            if candidate.get("inputs_fingerprint") == inputs_fingerprint():
                doc = candidate
        _PUBLISHED["doc"] = doc
    return _PUBLISHED["doc"]


def is_default_view(overrides: dict[str, Any] | None, reform_weights: dict[str, Any] | None) -> bool:
    if overrides:
        return False
    return reform_weights is None or all(float(reform_weights.get(rid, 1.0)) == 1.0 for rid in REFORM_IDS)


def main(argv: list[str] | None = None) -> int:
    import argparse

    from src.bundle import load_bundle

    parser = argparse.ArgumentParser(description="Build the committed default-view judge audit.")
    parser.add_argument("--write", action="store_true", help=f"Write {PUBLISHED_AUDIT.relative_to(ROOT).as_posix()}")
    args = parser.parse_args(argv)
    fixtures, assumptions = load_bundle()
    doc = build_published(fixtures, assumptions)
    if args.write:
        PUBLISHED_AUDIT.write_text(json.dumps(doc, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8")
        print(f"Wrote {PUBLISHED_AUDIT.relative_to(ROOT).as_posix()} ({doc['inputs_fingerprint']})")
    else:
        committed = load_published()
        same = committed is not None and committed["states"] == json.loads(json.dumps(doc["states"]))
        print("published audit matches" if same else "published audit is stale; rerun with --write")
        return 0 if same else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

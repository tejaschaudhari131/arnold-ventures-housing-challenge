# Copyright 2026 Tejas Chaudhari, Yoon Yik Ng, and Christopher Severns
# SPDX-License-Identifier: Apache-2.0
"""Plain-language takeaways and the Screening-to-Lab reconciliation.

Nothing here computes a new model number. Every value is read from an
existing core result (``simulate_state``) or a committed Lab results file,
and every line names the JSON path it came from, so the inspector and a
reader can check it.
"""

from __future__ import annotations

from typing import Any

REFORMS = ("adu", "missing_middle", "tod", "parking", "fees")
SHORT = {
    "adu": "ADUs",
    "missing_middle": "Missing middle",
    "tod": "Transit-oriented density",
    "parking": "Parking reform",
    "fees": "The fee cut",
}


def _homes(value: float) -> str:
    return f"{round(value):,}"


def _pct(part: float, whole: float) -> str:
    if not whole:
        return "0%"
    return f"{round(100 * part / whole)}%"


def _active(weights: dict[str, float] | None) -> list[str]:
    if weights is None:
        return list(REFORMS)
    return [rid for rid in REFORMS if float(weights.get(rid, 1.0)) > 0]


def takeaways(result: dict[str, Any], weights: dict[str, float] | None = None) -> list[dict[str, Any]]:
    """Return up to four short, sourced sentences about a core result.

    ``weights`` is the reform mix sent to ``/api/simulate`` (None means all
    five reforms at full weight). Standalone scenarios are always run at full
    strength, so the package-versus-sum line compares the package with the
    standalone runs of the reforms that are switched on.
    """
    scen = result["scenarios"]
    name = result.get("name") or result.get("state", "")
    active = _active(weights)
    out: list[dict[str, Any]] = []
    pack = float(scen["combined"]["incremental_completions"])
    if not active:
        return [{
            "id": "none",
            "text": "No reforms are switched on, so the package adds no homes.",
            "paths": ["scenarios.combined.incremental_completions"],
        }]

    shapley = (result.get("decomposition") or {}).get("shapley") or {}
    shares = {rid: float(shapley[rid]) for rid in active if isinstance(shapley.get(rid), (int, float))}
    if shares and pack > 0:
        lead = max(shares, key=lambda rid: shares[rid])
        out.append({
            "id": "lead",
            "text": (
                f"{SHORT[lead]} drive most of the package in {name}: {_homes(shares[lead])} of "
                f"{_homes(pack)} extra homes ({_pct(shares[lead], pack)}), using a fair-share "
                "(Shapley) split of the package."
            ) if lead == "adu" and shares[lead] > pack / 2 else (
                f"{SHORT[lead]} {'contribute' if lead == 'adu' else 'contributes'} the most to the package in {name}: {_homes(shares[lead])} of "
                f"{_homes(pack)} extra homes ({_pct(shares[lead], pack)}), using a fair-share "
                "(Shapley) split of the package."
            ),
            "paths": [f"decomposition.shapley.{lead}", "scenarios.combined.incremental_completions"],
        })

    if len(active) > 1:
        summed = sum(float(scen[rid]["incremental_completions"]) for rid in active)
        gap = pack - summed
        if abs(gap) >= max(1.0, 0.01 * abs(summed)):
            verb = "more" if gap > 0 else "fewer"
            if gap < 0 and weights and any(float(weights.get(rid, 1.0)) < 1 for rid in active):
                why = (
                    "The one-at-a-time runs use full strength, but this package sets at least one reform "
                    "below 100 percent. Reforms that share a lot are also counted once."
                )
            elif gap < 0:
                why = "The reforms overlap: some lots could use more than one reform but are counted once."
            elif {"fees", "parking"} & set(active):
                why = (
                    "The reforms reinforce each other: inside the package, the fee cut and parking reform "
                    "make more of the newly legal homes pay for themselves."
                )
            else:
                why = "The reforms reinforce each other inside the package pro forma."
            out.append({
                "id": "interaction",
                "text": (
                    f"Together the reforms add {_homes(pack)} homes, {_homes(abs(gap))} {verb} than the "
                    f"{len(active)} reforms run one at a time ({_homes(summed)}). {why}"
                ),
                "paths": ["scenarios.combined.incremental_completions"]
                + [f"scenarios.{rid}.incremental_completions" for rid in active],
            })
        else:
            out.append({
                "id": "interaction",
                "text": (
                    f"The package ({_homes(pack)}) is close to the {len(active)} reforms run one at a time "
                    f"({_homes(summed)}), so they barely interact here."
                ),
                "paths": ["scenarios.combined.incremental_completions"]
                + [f"scenarios.{rid}.incremental_completions" for rid in active],
            })

    if len(active) > 1:
        standalone = {rid: float(scen[rid]["incremental_completions"]) for rid in active}
        low = min(standalone, key=lambda rid: standalone[rid])
        line = f"{SHORT[low]} adds the least on its own: {_homes(standalone[low])} homes."
        if scen[low].get("close_call"):
            line += " Under the published assumption ranges it may add none."
        out.append({"id": "least", "text": line, "paths": [f"scenarios.{low}.incremental_completions"]})

    named = {p.split(".")[1] for item in out if item["id"] == "least" for p in item["paths"]}
    uncertain = [rid for rid in active if scen[rid].get("close_call") and rid not in named]
    if uncertain:
        names = ", ".join(SHORT[rid] for rid in uncertain)
        out.append({
            "id": "uncertain",
            "text": f"Treat with care: {names} sits near the break-even line, so small assumption changes flip the result.",
            "paths": [f"scenarios.{rid}.close_call" for rid in uncertain],
        })
    return out


# Why each engine gives a different number. Each reason names where it is
# documented so a reader can check it. Values are filled in at run time.
_REASONS = {
    "adu": (
        "The Lab charges the Handbook's $50,000 fee on each ADU, values it as a rental, and waits for "
        "adoption and build lags. The screen uses a $6,000 ADU fee (config/assumptions.yaml: "
        "adu_fee_per_unit) and a different adoption and valuation model. Step-by-step walk: "
        "docs/SMALL_HOMES_LAB.md section 9."
    ),
    "missing_middle": (
        "The Lab prices each lot (keep the house and add one, or rebuild as 4 or 6) at the Handbook's "
        "$50,000 fee per home, and treats lots with unknown zoning as mostly prohibited today. The screen "
        "uses county pro formas and a $25,000 fee per home (config/assumptions.yaml: mm_fee_per_unit)."
    ),
    "tod": "The Lab does not model transit-oriented density. Only the screen covers it.",
    "parking": (
        "The Lab removes minimums lot by lot and lets builders choose market parking "
        "(config/lab/scenarios.yaml). The screen uses its own parking model."
    ),
    "fees": (
        "The Lab halves the Handbook's uniform $50,000 stack and turns that saving into homes with a "
        "Saiz-calibrated elasticity of 1.75; it also charges the stack on ADUs and 2-6 home lots, so halving it "
        "unlocks more of them. The screen halves its segment fees ($15,000 / $25,000 / $40,000; "
        "config/assumptions.yaml) at an assumed elasticity of 0.80. The $50k Handbook Benchmark Comparison in "
        "the judge audit reruns the screen on the uniform stack."
    ),
    "package": (
        "The Lab package has no transit-oriented density and lets reforms compete for the same lot "
        "(one option per lot), which removes double counting. See the Lab's package decomposition."
    ),
}

_LAB_ID = {"package": "package"}


def reconcile(core: dict[str, Any], lab: dict[str, Any]) -> dict[str, Any]:
    """Side-by-side Screening and Lab numbers for one state, with reasons.

    ``core`` is a default ``simulate_state`` result and ``lab`` a committed Lab
    results document for the same state. Both are published defaults.
    """
    lab_rows = (lab.get("statewide") or {}).get("results") or {}
    scen = core["scenarios"]
    rows: list[dict[str, Any]] = []

    core_base = float(core["baseline_completions_5yr"])
    lab_base_row = lab_rows.get("baseline") or {}
    lab_base = float(lab_base_row.get("central", 0.0))
    host = float(lab_base_row.get("host_adjustment", 0.0))
    residual = lab_base - core_base - host
    rows.append({
        "id": "baseline",
        "label": "Baseline (homes expected anyway)",
        "screening": core_base,
        "lab": lab_base,
        "lab_p10": lab_base_row.get("p10"),
        "lab_p90": lab_base_row.get("p90"),
        "reason": (
            f"Both start from the same county permit pipeline. The Lab adds {_homes(host)} homes for "
            "already-legal hosts the permit window cannot contain yet"
            + ("." if round(residual) == 0 else f"; {_homes(residual)} is left over from other differences.")
        ),
        "paths": {"screening": "baseline_completions_5yr", "lab": "statewide.results.baseline.central"},
    })
    for rid in (*REFORMS, "package"):
        core_id = "combined" if rid == "package" else rid
        lab_row = lab_rows.get(_LAB_ID.get(rid, rid))
        rows.append({
            "id": rid,
            "label": "Package (all reforms)" if rid == "package" else SHORT[rid],
            "screening": float(scen[core_id]["incremental_completions"]),
            "lab": float(lab_row["central"]) if lab_row else None,
            "lab_p10": lab_row.get("p10") if lab_row else None,
            "lab_p90": lab_row.get("p90") if lab_row else None,
            "reason": _REASONS[rid],
            "paths": {
                "screening": f"scenarios.{core_id}.incremental_completions",
                "lab": f"statewide.results.{rid}.central" if lab_row else None,
            },
        })
    return {
        "state": core.get("state"),
        "name": core.get("name"),
        "lab_fingerprint": lab.get("fingerprint"),
        "summary": (
            "Two models, two questions. The screen is a fast county-level estimate for all eleven states. "
            "The Lab prices individual lots in Pennsylvania and New Hampshire using the Handbook's exact "
            "scenario rules, including the $50,000 fee stack. They answer different questions, so "
            "their numbers differ. Each row below says why."
        ),
        "rows": rows,
    }

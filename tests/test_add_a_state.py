# Copyright 2026 Tejas Chaudhari, Yoon Yik Ng, and Christopher Severns
# SPDX-License-Identifier: Apache-2.0
"""A new state is data, not code.

This builds a made-up twelfth state ("ZZ") only from the three data records
docs/ADD_A_STATE.md lists: a fixture record, an assumptions entry, and a
transit inventory entry. The engine runs it without any code change, and the
eleven published states are untouched. Arizona is the template because it has
no optional Lab permit file (data/sample/lab/{code}.json), which PA and NH use
to refresh county permits.
"""

from __future__ import annotations

import copy

from src.bundle import load_bundle
from src.model.assumptions import Assumptions
from src.model.engine import simulate_state


def _with_new_state():
    fixtures, assumptions = load_bundle()
    fixtures = copy.deepcopy(fixtures)
    raw = copy.deepcopy(assumptions.raw)

    state = copy.deepcopy(fixtures["states"]["AZ"])
    state.update({"code": "ZZ", "fips": "99", "name": "Example State"})
    for i, county in enumerate(state["counties"]):
        county["fips"] = f"99{i + 1:03d}"
    fixtures["states"]["ZZ"] = state

    entry = copy.deepcopy(raw["states"]["AZ"])
    entry["name"] = "Example State"
    entry["legal_note"] = "Example only: copied from Arizona to show the config path."
    raw["states"]["ZZ"] = entry

    fixtures["_transit"] = copy.deepcopy(fixtures["_transit"])
    fixtures["_transit"]["states"]["ZZ"] = copy.deepcopy(fixtures["_transit"]["states"]["AZ"])
    return fixtures, Assumptions(raw)


def test_a_new_state_runs_from_data_alone():
    fixtures, assumptions = _with_new_state()
    result = simulate_state(fixtures, assumptions, "ZZ")
    assert result["name"] == "Example State"
    assert set(result["scenarios"]) >= {"baseline", "adu", "missing_middle", "tod", "parking", "fees", "combined"}
    county_sum = sum(round(c["baseline_completions"]) for c in result["counties"])
    assert abs(county_sum - round(result["baseline_completions_5yr"])) <= len(result["counties"])


def test_a_copied_state_reproduces_its_source_and_leaves_the_others_alone():
    fixtures, assumptions = _with_new_state()
    copy_result = simulate_state(fixtures, assumptions, "ZZ")
    original_fixtures, original_assumptions = load_bundle()
    source = simulate_state(original_fixtures, original_assumptions, "AZ")
    for sid in ("baseline", "adu", "missing_middle", "tod", "parking", "fees", "combined"):
        assert round(copy_result["scenarios"][sid]["completions_5yr"]) == round(source["scenarios"][sid]["completions_5yr"])
    pa = simulate_state(fixtures, assumptions, "PA")
    assert round(pa["scenarios"]["combined"]["incremental_completions"]) == 46219

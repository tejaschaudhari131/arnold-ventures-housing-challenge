# Copyright 2026 Tejas Chaudhari, Yoon Yik Ng, and Christopher Severns
# SPDX-License-Identifier: Apache-2.0
"""The Lab fingerprint check exits nonzero when the committed file is stale."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import check_numbers
from src.lab.check import check_codes, main


def test_check_matches_committed_fingerprints():
    assert main(["--states", "PA,NH"]) == 0
    assert check_numbers.check_numbers() == 0


@pytest.mark.parametrize("field", ["central", "p10", "p90", "fingerprint"])
def test_guard_rejects_drift_even_when_sample_and_inputs_share_a_hash(tmp_path, monkeypatch, field):
    original = check_numbers.sample_path
    path = tmp_path / "results_NH.json"
    doc = json.loads(original("NH").read_text(encoding="utf-8"))
    if field == "fingerprint":
        doc["fingerprint"] = "0" * 16
        fingerprint = check_numbers.fingerprint
        monkeypatch.setattr(check_numbers, "fingerprint", lambda code: doc["fingerprint"] if code == "NH" else fingerprint(code))
    else:
        doc["statewide"]["results"]["package"][field] += 1
    path.write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setattr(check_numbers, "sample_path", lambda code: path if code == "NH" else original(code))
    assert check_numbers.check_numbers() == 1


def test_guard_rejects_changed_screening_baseline(monkeypatch):
    simulate = check_numbers.simulate_state

    def changed(*args):
        result = simulate(*args)
        result["baseline_completions_5yr"] += 1
        return result

    monkeypatch.setattr(check_numbers, "simulate_state", changed)
    assert check_numbers.check_numbers() == 1


def test_regenerated_guard_checks_data_not_just_inputs(tmp_path, monkeypatch):
    monkeypatch.setattr(check_numbers, "CACHE_DIR", tmp_path)
    for code in ("PA", "NH"):
        original = check_numbers.sample_path(code)
        doc = json.loads(original.read_text(encoding="utf-8"))
        doc["generated"] = "2026-12-14"
        path = tmp_path / original.name
        path.write_text(json.dumps(doc), encoding="utf-8")
    assert check_numbers.check_numbers(regenerated=True) == 0
    doc["counties"][0]["results"]["adu"]["p90"] += 0.1
    path.write_text(json.dumps(doc), encoding="utf-8")
    assert check_numbers.check_numbers(regenerated=True) == 1


def test_readme_documents_regen_time_and_hud_fmr():
    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
    provenance = (Path(__file__).resolve().parents[1] / "docs" / "DATA_PROVENANCE.md").read_text(encoding="utf-8")
    assert "Lab regeneration alone took" in readme
    assert "make reproduce" in readme
    assert r"python scripts\reproduce.py" in readme
    assert "python -m src.lab.check" in readme
    assert "https://www.huduser.gov/portal/datasets/fmr/fmr2026/FY26_FMRs.xlsx" in readme
    assert "2026-10-31" in readme
    assert "not a model input" in readme
    assert "https://www.huduser.gov/portal/datasets/fmr/fmr2026/FY26_FMRs.xlsx" in provenance
    assert "not a model input" in provenance


def test_check_exits_nonzero_when_the_hash_changes(monkeypatch, capsys):
    monkeypatch.setattr("src.lab.check.fingerprint", lambda _code: "0" * 16)
    assert check_codes(["PA"]) == 1
    assert "MISMATCH" in capsys.readouterr().out

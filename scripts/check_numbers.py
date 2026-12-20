# Copyright 2026 Tejas Chaudhari, Yoon Yik Ng, and Christopher Severns
# SPDX-License-Identifier: Apache-2.0
"""Check the published headlines independently of any refreshed snapshots."""

from __future__ import annotations

import argparse
import json
import sys
from math import floor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    # Lets `python scripts/check_numbers.py` run from a clean shell without PYTHONPATH.
    sys.path.insert(0, str(ROOT))

from src.bundle import load_bundle  # noqa: E402
from src.lab.config import CACHE_DIR  # noqa: E402
from src.lab.results import fingerprint, sample_path  # noqa: E402
from src.model.engine import simulate_state  # noqa: E402

LAB_LOCKS = {
    "PA": (13285, 6313, 17512, "ff74d3855bef642e"),
    "NH": (1890, 949, 2583, "34efe66165ffe25a"),
}


def homes(value: float) -> int:
    """Use the browser's Math.round, including at half homes."""
    return floor(value + 0.5)


def check_numbers(*, regenerated: bool = False) -> int:
    fixtures, assumptions = load_bundle()
    pa = simulate_state(fixtures, assumptions, "PA")
    baseline = homes(pa["baseline_completions_5yr"])
    added = homes(pa["scenarios"]["combined"]["incremental_completions"])
    print(f"PA Screening: {added:,} extra homes; baseline {baseline:,}")
    failed = (added, baseline) != (46219, 113269)
    if failed:
        print("MISMATCH: expected 46,219 extra homes; baseline 113,269")

    for code, expected in LAB_LOCKS.items():
        doc = json.loads(sample_path(code).read_text(encoding="utf-8"))
        row = doc["statewide"]["results"]["package"]
        central, low, high = (homes(row[key]) for key in ("central", "p10", "p90"))
        current = fingerprint(code)
        print(f"{code} Lab: {central:,} ({low:,}-{high:,}); {current}")
        if (central, low, high, current) != expected or doc["fingerprint"] != current:
            print(f"MISMATCH: expected {expected}; published fingerprint {doc['fingerprint']}")
            failed = True
        if regenerated:
            path = CACHE_DIR / sample_path(code).name
            fresh = json.loads(path.read_text(encoding="utf-8"))
            # The day the envelope was calculated is not a model result.
            del fresh["generated"], doc["generated"]
            if fresh != doc:
                print(f"MISMATCH: {path} differs from the published Lab results")
                failed = True
    return int(failed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--regenerated", action="store_true", help="Also compare both fresh 2,000-draw files.")
    raise SystemExit(check_numbers(**vars(parser.parse_args())))

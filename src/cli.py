# Copyright 2026 Tejas Chaudhari, Yoon Yik Ng, and Christopher Severns
# SPDX-License-Identifier: Apache-2.0
"""Command line for Stateframe.

    python -m src.cli serve
    python -m src.cli run --out output
    python -m src.cli report --out output
    python -m src.cli view --recipe stateframe-view.json --out output
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from src.bundle import load_bundle
from src.export.report import simulate_many, to_csv, to_json, to_markdown


def _write_exports(out_dir: Path, states: list[str] | None) -> None:
    fixtures, assumptions = load_bundle()
    if states:
        unknown = [code for code in states if code not in fixtures["states"]]
        if unknown:
            raise SystemExit(f"Unknown state code: {', '.join(unknown)}")
    results = simulate_many(fixtures, assumptions, states)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "comparison.csv").write_text(to_csv(results), encoding="utf-8")
    (out_dir / "comparison.json").write_text(to_json(results), encoding="utf-8")
    (out_dir / "comparison.md").write_text(to_markdown(results), encoding="utf-8")
    print(f"Wrote {out_dir / 'comparison.csv'}")
    print(f"Wrote {out_dir / 'comparison.json'}")
    print(f"Wrote {out_dir / 'comparison.md'}")


def _write_view(recipe_path: Path, out_dir: Path) -> None:
    """Rerun one on-screen view from the recipe the web app downloads."""
    from src.model.assumptions import AssumptionError
    from src.web.server import App

    try:
        payload = json.loads(recipe_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Cannot read recipe {recipe_path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise SystemExit("A recipe must be a JSON object.")
    try:
        result = App().simulate(payload)
    except (AssumptionError, ValueError) as exc:
        raise SystemExit(f"Recipe rejected: {exc}") from exc
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"view_{result['state']}.json"
    target.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
    pack = round(float(result["scenarios"]["combined"]["incremental_completions"]))
    base = round(float(result["baseline_completions_5yr"]))
    print(f"{result['name']}: package adds {pack:,} homes on top of {base:,} over five years.")
    print(f"Wrote {target}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Stateframe housing policy simulator")
    sub = parser.add_subparsers(dest="command")

    serve = sub.add_parser("serve", help="Start the local web simulator")
    serve.add_argument("--host", default=os.environ.get("STATEFRAME_HOST", "127.0.0.1"))
    serve.add_argument("--port", type=int, default=int(os.environ.get("STATEFRAME_PORT", "8080")))

    run = sub.add_parser("run", help="Write CSV, JSON, and Markdown comparisons")
    run.add_argument("--state", default="all", help="State code or 'all'")
    run.add_argument("--out", default="output")

    report = sub.add_parser("report", help="Alias for run")
    report.add_argument("--state", default="all")
    report.add_argument("--out", default="output")

    view = sub.add_parser("view", help="Rerun one on-screen view from its downloaded recipe")
    view.add_argument("--recipe", required=True, help="JSON recipe from 'Reproduce this view'")
    view.add_argument("--out", default="output")

    args = parser.parse_args(argv)
    command = args.command or "serve"
    if command == "serve":
        from src.web.server import serve as serve_app

        host = getattr(args, "host", os.environ.get("STATEFRAME_HOST", "127.0.0.1"))
        port = getattr(args, "port", int(os.environ.get("STATEFRAME_PORT", "8080")))
        serve_app(host, port)
        return 0
    if command == "view":
        _write_view(Path(args.recipe), Path(args.out))
        return 0
    state = args.state
    states = None if state == "all" else [code.strip().upper() for code in state.split(",") if code.strip()]
    _write_exports(Path(args.out), states)
    return 0


if __name__ == "__main__":
    sys.exit(main())

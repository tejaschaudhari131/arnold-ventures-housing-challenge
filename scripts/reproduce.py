#!/usr/bin/env python3
# Copyright 2026 Tejas Chaudhari, Yoon Yik Ng, and Christopher Severns
# SPDX-License-Identifier: Apache-2.0
"""Reproduce the published Screening and Lab runs without changing the samples."""

import os
import shutil
import subprocess
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(*command: str | Path) -> None:
    start = perf_counter()
    print(">", *command, flush=True)
    subprocess.run(command, cwd=ROOT, check=True)
    print(f"Finished in {perf_counter() - start:.1f}s", flush=True)


def main() -> None:
    if sys.version_info < (3, 11):
        raise SystemExit("Use Python 3.11 or newer.")
    if not shutil.which("node"):
        raise SystemExit("Install Node.js for the JavaScript tests and add node to PATH.")
    if not shutil.which("bash"):
        raise SystemExit("Install Bash for the data fallback test (Git Bash on Windows).")
    os.environ["PYTHONUTF8"] = "1"
    run(sys.executable, "-m", "venv", ".venv")
    run(PYTHON, "-m", "pip", "install", "-r", "requirements-dev.txt", "-r", "tests/browser/requirements.txt")
    run(PYTHON, "-m", "playwright", "install", "chromium")
    run(PYTHON, "-m", "compileall", "-q", "src", "tests", "scripts")
    run(PYTHON, "-m", "ruff", "check", "src", "tests", "scripts/check_numbers.py", "scripts/reproduce.py")
    run(PYTHON, "-m", "scripts.check_numbers")
    run(PYTHON, "-m", "pytest")
    run(PYTHON, "-m", "pytest", "tests/browser/judge_path.py")
    run(PYTHON, "-m", "src.cli", "report", "--out", "output")
    # Recompute every state's default-view judge audit and compare it to the committed file.
    run(PYTHON, "-m", "src.model.audit")
    run(PYTHON, "-m", "src.lab.results")
    run(PYTHON, "-m", "scripts.check_numbers", "--regenerated")


if __name__ == "__main__":
    main()

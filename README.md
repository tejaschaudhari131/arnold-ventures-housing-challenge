# Stateframe

A transparent, replicable simulator of state housing reforms for the [Arnold Ventures / The Turnout Housing Data and Technology Innovation Challenge](https://housingchallenge.turnout.rocks/).

Stateframe compares a calibrated baseline with five benchmark reforms, plus a combined package, over a five-year horizon. It covers all eleven states in the official data list: Pennsylvania, Connecticut, Wisconsin, Utah, Oregon, Hawaii, Arizona, Virginia, Tennessee, Rhode Island, and New Hampshire. The arithmetic is structural and inspectable. Assumptions live in `config/assumptions.yaml`. Equations live in `src/model/equations.py`. Nothing in the runtime is a machine-learning model.

**Authors:** Tejas Chaudhari (tchaudha@andrew.cmu.edu), Yoon Yik Ng (yoonyikn@andrew.cmu.edu), and Christopher Severns (cseverns@andrew.cmu.edu), Carnegie Mellon University.

**License:** [Apache-2.0](LICENSE).

## Judge quick check (under a minute)

After `bash scripts/setup.sh` (or `python scripts\reproduce.py` on Windows), these two commands re-derive every locked headline and verify the Lab fingerprints without rerunning anything slow:

```bash
python scripts/check_numbers.py   # PA Screening 46,219 (baseline 113,269); PA Lab 13,285 (6,313–17,512); NH Lab 1,890 (949–2,583)
python -m src.lab.check           # SHA-256 input fingerprints ff74d3855bef642e (PA) and 34efe66165ffe25a (NH)
```

Use `.venv/bin/python` (or `.\.venv\Scripts\python.exe`) if the venv is not active. Both exit nonzero on any mismatch. The full rebuild, `make reproduce` (about 65 minutes, almost all of it the two 2,000-draw Lab envelopes), is described under [Command contract](#command-contract).

Submission PDFs: [`docs/POLICY_SCENARIO_COMPARISON.pdf`](docs/POLICY_SCENARIO_COMPARISON.pdf) (4 pages, US Letter, 1-inch margins, 12 pt serif), [`docs/MODEL_AND_ASSUMPTIONS.pdf`](docs/MODEL_AND_ASSUMPTIONS.pdf) (10 pages, same layout, cap 25), and [`docs/STATEFRAME_DECK.pdf`](docs/STATEFRAME_DECK.pdf) (16 slides). Rebuild all three with `python scripts/build_pdfs.py` after installing `tests/browser/requirements.txt` and `python -m playwright install chromium`. The tagged submission snapshot is the `v1.0-submission` GitHub release, which attaches the same PDFs.

The live site answers each state's default view from `data/sample/published_audit.json`, so the likely range and judge audit load instantly. `python -m src.model.audit` recomputes all eleven states and compares them with that file (about 45 seconds); `--write` regenerates it. The file stores a fingerprint of every model input, and the server ignores it and computes live if any input changed. Any slider or reform change is always computed live.

## What you can do with it

- Compare baseline permits and completions with ADUs, missing middle, transit-oriented density, parking reform, and a 50 percent fee cut.
- Open a state on the map and drill into a county. The shapes are convex hulls of Census interior points, drawn in the browser from `data/sample/county_points.json`.
- Read a scenario card with the before, the after, and a plain-language sentence.
- Switch reforms on or off, or give one a weight below 100 percent, and see the combined package.
- Move any published assumption inside its low-to-high band and recalculate. Reset restores the published case and the full reform mix.
- See a close-call badge when a margin sits near the feasibility hurdle, when the increment is under 1 percent of baseline, or when a seeded p10–p90 band crosses zero.
- Open "Show the math" for the selected state and scenario, with the numbers substituted and tagged.
- Read a tornado chart and a seeded Monte Carlo band.
- Check that county rows sum to the state.
- Walk Pennsylvania from Allegheny County up to the state total, with observed inputs separated from imputations (`docs/CASE_STUDY_PA_ALLEGHENY.md`, and the case-study tab in the app).
- Open the [Small Homes Policy Lab](https://stateframe-housing.vercel.app/lab) at https://stateframe-housing.vercel.app/lab for a 67-county Pennsylvania comparison (New Hampshire is the portability test), with a Why drawer, close-call badges, and a downloadable brief.
- Run the tier-1 states through the incomplete-data estimator and see the error, or inspect where uncertainty comes from (behavioral & cost band vs. unmapped local zoning vs. Census MOE).
- Toggle **Inspect numbers** (or `Alt+Click` any figure) to open live provenance and equation lineage on any displayed number, use **Committee amendment presets**, **Pin & Compare (A vs. B)**, or color counties by **Primary bottleneck** (*Zoning-locked*, *Fee-sensitive*, *Rent/cost-constrained*).
- Open `/deck` (or run `PYTHONPATH=. .venv/bin/python scripts/build_deck.py`) for a 16-slide data-bound executive presentation deck ready for Print-to-PDF, paired with `docs/DEMO_SCRIPT.md`.
- Read **What this means** under the headline: plain-language takeaways, each citing the result fields it comes from; for PA and NH, a table explaining why the Lot Lab's number differs from the screen's; and **Reproduce this exact view**, which downloads a recipe that `python -m src.cli view --recipe stateframe-view.json` reruns to the same total.
- Add a state from data alone: see `docs/ADD_A_STATE.md` and `tests/test_add_a_state.py`.
- Export CSV, JSON, and Markdown. Every numeric field in the CSV and JSON carries an observed, assumed, or calculated tag.
- Open the **Judge audit** under the Compare tab (or `GET /api/audit?state=PA`): the published 250-draw p10–p90 band beside the headline (Pennsylvania 25,769–74,971 around 46,219), the exact Shapley split of the package over all 32 reform combinations, the **$50k Handbook Benchmark Comparison** for the fee scenario, the Allegheny parcel lot-share check (403,843 WPRDC parcels), the Screening-to-Lab reconciliation, and a dataset usage matrix that separates model inputs from validation-only and reference-only sources. The JSON and Markdown exports carry the same audit.

## How to read a number

| Tag | Meaning |
| --- | ------- |
| observed | A public measurement stored for that place |
| assumed | A published assumption or an imputation, not a measurement for that place |
| calculated | The equations in `src/model/equations.py` |

The same three tags appear as badges in the app, on each line of "Show the math," and as `*_provenance` columns in the CSV. Pennsylvania's lot screen is assumed. Connecticut's lot screen is calculated from observed bins.

## Command contract

Start with Python 3.11 or 3.12, Node.js (tested with 24), and Bash on `PATH`.
On Windows use Git Bash, not the WSL launcher. From a clean checkout run
`make reproduce` on Linux/macOS or `python scripts\reproduce.py` in PowerShell.
This creates `.venv`, installs the Python dependencies and Playwright Chromium,
runs Ruff, the default test suite and the judge-path browser tests,
writes the three Screening reports under `output/`, and regenerates both
2,000-draw Lab files under `data/cache/lab/`. It checks the published numbers
and input fingerprints, then compares all regenerated fields except the run date
to the committed samples. It does not refresh source data or overwrite samples.
On minimal Linux systems, install Chromium's system libraries first (CI uses
Ubuntu 24.04 and `python -m playwright install --with-deps chromium`). The
reproduction command itself does not request administrator permissions.

For just the numbers guard after setup, run `python scripts/check_numbers.py` (or
`.venv/bin/python -m scripts.check_numbers`; `.\.venv\Scripts\python.exe scripts\check_numbers.py` on Windows). To start the
app on Windows, run `.\.venv\Scripts\python.exe -m src.cli serve`.

Individual Linux/macOS commands:

```bash
bash scripts/setup.sh    # creates .venv and installs pinned dependencies
bash scripts/test.sh     # compile, pytest, and ruff
bash scripts/run.sh      # web app at http://127.0.0.1:8080
bash scripts/get_data.sh # optional refresh; works offline (keeps data/sample)
```

The same three targets exist in the `Makefile` (`make setup`, `make test`, `make run`). CI (`.github/workflows/ci.yml`) runs `scripts/setup.sh` and `scripts/test.sh`. An optional `workflow_dispatch` job (`.github/workflows/lab-results.yml`) recomputes the Lab and checks the committed fingerprints.

Run CI's separate judge-path browser tests after setup (CI uses Ubuntu 24.04; the tests start and stop the local server):

```bash
.venv/bin/python -m pip install -r tests/browser/requirements.txt
.venv/bin/python -m playwright install --with-deps chromium
.venv/bin/python -m pytest tests/browser/judge_path.py
```

Lab results, from a clean checkout after setup:

```bash
PYTHONPATH=. .venv/bin/python -m src.lab.check            # fingerprint check, a few seconds
PYTHONPATH=. .venv/bin/python -m src.lab.results          # full regeneration; timing below
PYTHONPATH=. .venv/bin/python -m src.lab.results --draws 20   # quicker smoke run, not the published envelope
PYTHONPATH=. .venv/bin/python -m src.lab.run --state PA --county Allegheny
bash scripts/run.sh                                       # then open http://127.0.0.1:8080/lab
```

`python -m src.lab.results` recomputes the 2,000-draw envelope and writes `data/cache/lab/`.
Lab regeneration alone took **64 minutes 46 seconds** on Windows with Python 3.12.5
and a six-core Intel Core i5-11400H at 2.70 GHz (PA 53m 40s, NH 11m 04s,
plus startup). Other tests and a second regeneration were running concurrently.
This is a measured example, not a runtime guarantee.

`python -m src.lab.check` compares the committed fingerprints in `data/sample/lab/results_*.json` with a fresh hash of the inputs and exits nonzero on a mismatch. It does not rerun the envelope. `--draws` shortens a regeneration; those files will not match the published fingerprints.

Write the comparison files instead of starting the server:

```bash
bash scripts/run.sh report --out output
# output/comparison.csv, comparison.json, comparison.md
```

One state, from the command line after setup:

```bash
PYTHONPATH=. .venv/bin/python -m src.cli run --state PA --out output
```

`scripts/get_data.sh` streams Census ACS, Building Permits Survey, population estimates, the county gazetteer, and the FHFA state house-price index. It does not need an API key. If the download fails, or the acquirer exits for any other reason, it prints a fallback message and exits 0 so CI and offline checkouts keep using `data/sample/`.

### HUD Fair Market Rents are fetched by hand

`scripts/get_lab_data.sh` refreshes Census, gazetteer, and boundary files. It does not download HUD Fair Market Rents. `www.huduser.gov` answers the script's user agent with an HTTP 202 challenge page, and the script does not work around that. Download the FY2026 workbook by hand:

https://www.huduser.gov/portal/datasets/fmr/fmr2026/FY26_FMRs.xlsx

The committed extract used that workbook on 2026-10-31. Pass it with `python -m src.lab.acquire --hud-file FY26_FMRs.xlsx` if you refresh the sample. Fair Market Rents are an optional rent cross-check in the Why drawer. They are not a model input: Lab results stay the same when the field is missing.

## How the model is organized

| Path | Role |
| ---- | ---- |
| `config/assumptions.yaml` | Every default, with low / central / high and the state legal shares |
| `src/model/equations.py` | Closed forms (feasibility, hazards, elasticity, walkshed, largest remainder) |
| `src/model/engine.py` | County pro formas, summed to the state; scenario definitions |
| `src/model/sensitivity.py` | Tornado and seeded triangular Monte Carlo |
| `src/model/audit.py` | Judge audit: published p10–p90, Shapley split, $50k fee benchmark, Allegheny and Erie parcel checks, reconciliation, dataset usage; `python -m src.model.audit` checks `data/sample/published_audit.json` |
| `src/data/erie_lots.py` | Refreshes the PASDA Erie County lot-area counts in `data/sample/erie_lots.json` (aggregate counts only) |
| `src/model/crossval.py` | Tier-1 extract versus the tier-2 imputation, and versus a state-median screen |
| `src/data/` | Schema, adapter, and the public-data acquisition script |
| `data/sample/` | Small committed benchmark so tests run with no network |
| `src/web/` | Standard-library server, single-page apps, and `inspector.js` number-lineage popover |
| `src/deck.py` | 16-slide data-bound executive presentation deck (`/deck` and `scripts/build_deck.py`) |
| `docs/MODEL_AND_ASSUMPTIONS.md` | Equations, calibration, and limits |
| `docs/API.md` | HTTP routes, including `draws: null` |
| `docs/POLICY_SCENARIO_COMPARISON.md` | Lab comparison (≤4 pages) and the eleven-state core table; rendered to `.pdf` by `scripts/build_pdfs.py` |
| `docs/STATEFRAME_DECK.pdf` | The 16-slide `/deck`, rendered by `scripts/build_pdfs.py` |
| `docs/MODEL_AND_ASSUMPTIONS.pdf` | The Model & Assumptions Overview with rendered equations, by `scripts/build_pdfs.py` |
| `docs/SMALL_HOMES_LAB.md` | Lab method: hosts, options, uncertainty, core-engine gap |
| `docs/NH_PORTABILITY.md` | New Hampshire as the lower-data portability test |
| `docs/DATA_PROVENANCE.md` | Sources, vintages, cleaning, and privacy |
| `docs/DISCLOSURES.md` | AI use, prior work, datasets, dependencies, and external services |
| `docs/CASE_STUDY_PA_ALLEGHENY.md` | Allegheny County to Pennsylvania, with observed and imputed inputs separated |
| `docs/DEMO_SCRIPT.md` | Timestamped 5-minute demonstration video script aligned to the challenge rubric |
| `docs/sbom.cdx.json` | CycloneDX bill of materials for the resolved app and dev trees |
| `data/sample/county_points.json` | Census 2024 gazetteer interior points for the eleven states |

## Tests that lock the economics

- Zero policy change produces a zero increment on permits and completions.
- At a zero permit trend, five-year baseline permits are exactly five times the annual run-rate.
- County integer columns sum to the rounded state total.
- Package components sum to the package.
- A higher fee cut, a higher supply elasticity, a higher price, and a higher FAR each raise the outcome they are supposed to move.
- Overlap removes walkshed parcels from missing middle and from parking.
- Dependency licenses stay inside Apache-2.0, MIT, BSD, ISC, and PSF.

## Dependencies

Runtime: Python 3.11+ and PyYAML 6.0.3 (MIT). Tests: pytest 9.2.0 (MIT). Lint: ruff 0.17.5 (MIT). The test-only CSV check uses pandas 3.1.1 (BSD-3-Clause). No copyleft packages. The license test fails the build if one appears.

After a dependency update, run `.venv/bin/python scripts/write_sbom.py`
(`.\.venv\Scripts\python.exe scripts\write_sbom.py` on Windows). The CycloneDX
file targets the Linux `requirements.txt` tree, not Windows-only console support
or the separate pandas CSV compatibility check.

## Prior work

The interaction ideas — a map with drill-down, before-and-after scenario cards, plain language beside the figures, assumption controls with a reset, close-call flags, and a one-page brief — were inspired by PlayHouse, an earlier Pittsburgh parcel explorer by Tejas Chaudhari ([repository](https://github.com/tejaschaudhari131/playhouse), [live site](https://playhouse-pittsburgh.vercel.app)). PlayHouse was written before the challenge coding window, it has no open-source license, and it is not part of this submission. No PlayHouse source, data, or visual asset was copied. Stateframe was written for this challenge and stays at state and county level, with the baseline and the five benchmark reforms. Details are in `docs/DISCLOSURES.md`.

## Security

No secrets are required and none are committed. `.env.example` documents an optional Census key that this pipeline does not use. The web server binds to localhost, refuses unknown routes, and clamps slider overrides to the published band. See `SECURITY.md` and `docs/REPO_SETUP_GUIDE.md` for the GitHub secret-scanning, Dependabot, and CodeQL toggles. The CodeQL workflow in this repo analyzes Python.

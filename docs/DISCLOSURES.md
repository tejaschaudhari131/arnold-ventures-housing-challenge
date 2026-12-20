# Disclosures

Prepared for the Arnold Ventures / The Turnout Housing Data and Technology Innovation Challenge by Tejas Chaudhari (tchaudha@andrew.cmu.edu), Yoon Yik Ng (yoonyikn@andrew.cmu.edu), and Christopher Severns (cseverns@andrew.cmu.edu), Carnegie Mellon University.

# Prior work

PlayHouse is an earlier Pittsburgh parcel explorer by Tejas Chaudhari. The repository is [github.com/tejaschaudhari131/playhouse](https://github.com/tejaschaudhari131/playhouse). A deployment is at [playhouse-pittsburgh.vercel.app](https://playhouse-pittsburgh.vercel.app). It was written before the Registration and Coding Periods of this challenge, it has no open-source license, and it operates at city and parcel scale. It is not this submission, and it cannot be submitted under Rules §7a and §7c.

The PlayHouse license was rechecked on 2026-11-01. GitHub still reports `license: null` (no OSI license file). The named interaction patterns in the redesign spec — StudioTour, Glossary, FactorReceipt, SiteBrief print styles, and PlannerMap reduced-motion — are therefore not MIT- or Apache-licensed components that this repo can vendor. The Lab tour, Why receipt rows, glossary titles, one-page print brief, and reduced-motion map durations were written in this repository after those patterns. No PlayHouse source file, stylesheet, image, icon, 3D asset, or parcel extract was copied, forked, or vendored.

Stateframe also borrows interaction ideas from that project: a map a person can click, before-and-after numbers, plain language next to a result, controls that reset, a flag when a result is close, and a one-page brief. Yoon Yik Ng and Christopher Severns are co-authors of Stateframe. The eleven-state screening map is generated in the browser from Census gazetteer interior points in `data/sample/county_points.json`. The Lab map uses public-domain Census cartographic boundary rings in `data/sample/lab/{PA,NH}_counties.geo.json`. The scenario arithmetic is the county pro forma in `src/model/` and `src/lab/`.

`src/model/playhouse_insights.py` adds three clean-room Apache-2.0 policy screens inspired by housing-policy concepts explored in PlayHouse — a 30–120% HUD Area Median Income (AMI) breakeven rent screen, a single-stair point-access building code (up to 6 stories) and BLS construction workforce absorption screen, and five stakeholder priority stances with a 3.0-point caution band. All equations, weights, and UI components in `src/model/playhouse_insights.py` and `src/web/static/` were written from scratch in this repository on top of Stateframe's county pro forma and `data/sample/official_sources.json`, with zero PlayHouse code, styles, or data copied.

# AI-Assisted Code Generation

Cursor cloud agents, Grok Bot assistants, Claude Opus, and GitHub Copilot drafted code, tests, the web client, and documentation under the authors' specification. In the final pre-submission pass, GitHub Copilot (agent mode, powered by Claude Opus) drafted the judge audit (`src/model/audit.py`: published p10–p90 band, Shapley split readout, $50k Handbook fee benchmark, Allegheny parcel lot-share check, dataset usage matrix), the PDF build script, and the related documentation and tests. The authors are responsible for the equations, the committed figures, and the Apache-2.0 license on the output. The terms of Cursor, GitHub Copilot, and Anthropic's Claude, as used for this challenge submission, permit the authors to own and openly license the generated source. No prompt, weight, or hidden chain is required to run, test, or modify Stateframe. A reviewer can recompute every published integer from `bash scripts/test.sh` and the files in `config/` and `data/sample/`.

The same assistants were used for wording in this disclosure. The running application does not call a model API.

# Pretrained Models, Weights, and Embeddings

None. The runtime path is closed-form arithmetic in `src/model/equations.py` plus the Python standard library and PyYAML. The normal CDF is `math.erf`. There is no scikit-learn, PyTorch, TensorFlow, ONNX, embeddings file, or remote inference call.

| Model / asset | Source | License / terms | Restrictions |
| ------------- | ------ | --------------- | ------------ |
| None | — | — | No pretrained model is shipped or called |

# External APIs and Hosted Services

The installed app runs offline on `data/sample/`. Live refresh is optional.

| Service | Used for | Required to run? | Terms |
| ------- | -------- | ---------------- | ----- |
| www2.census.gov summary files | ACS, BPS, PEP, gazetteer | No. Fallback is the committed benchmark | Public domain data, no key |
| www.fhfa.gov state HPI workbook | State house-price index | No. Same fallback | Public statistical release |
| api.census.gov | Not called. The API now requires a key and is avoided on purpose | No | Optional `CENSUS_API_KEY` is unused |
| ArcGIS / Hawaii GIS feature services | One-time aggregate counts stored in `tier1_benchmarks.json` | No | Public open-data services; only aggregates are stored |
| National Transit Database SODA | Attempted; endpoints returned 404. Not a runtime dependency | No | Replaced by the screened inventory |
| BLS v2 Public Data API (`api.bls.gov`) | Optional refresh of state construction jobs (`SMU`) and materials `PPI` (`WPUSI012011`) in `official_sources.json` | No. Fallback is `data/sample/official_sources.json` | Public domain, unauthenticated v2 query |
| USDOT NTAD ArcGIS & 11 State GIS Open-Data Services | Optional refresh of aggregate transit stop, parcel, zoning, UGB, conservation, and footprint counts in `official_sources.json` | No. Fallback is `data/sample/official_sources.json` | Public federal and state open-data services; aggregate counts only |

No paid API, no authentication token, and no service whose disappearance changes a result the tests already locked. `scripts/get_data.sh` exits 0 when the network fails and leaves the sample benchmark in place.

# Datasets

Every series below is public. All are on the challenge data list or its recommended national families except the WPRDC Allegheny assessment bins (a county open-data portal) and the team-created legal screens and screened transit counts, which are assumptions or compilations of public facts rather than a redistributed dataset. Not every series feeds an equation: `DATASET_USAGE` in `src/model/audit.py` (shown in the app's Judge audit and in every JSON/Markdown export) labels each one as a model input, validation or context only, or reference only. The code license does not relicense the data. Full vintages, cleaning, and the privacy rule are in `docs/DATA_PROVENANCE.md`.

| Dataset | License or terms | Where it appears |
| ------- | ---------------- | ---------------- |
| ACS 2019–2023 5-year summary file (Census) | Public domain, U.S. government work | `data/sample/fixtures.json` |
| Building Permits Survey, 2022–2024 state and county files (Census) | Public domain, U.S. government work | `data/sample/fixtures.json` |
| Building Permits Survey 2023-2025 county files (Lab) | Public domain | `data/sample/lab/{PA,NH}.json` |
| Population estimates NST-EST2024 (Census) | Public domain, U.S. government work | `data/sample/fixtures.json` |
| County gazetteer, 2024, land area and interior points (Census) | Public domain, U.S. government work | `data/sample/fixtures.json` and `data/sample/county_points.json` |
| FHFA All-Transactions state house-price index | Public FHFA statistical release | `data/sample/fixtures.json` |
| Connecticut CAMA and parcel aggregates | Connecticut open data; counts and lot-size bins only | `data/sample/tier1_benchmarks.json` |
| Wisconsin Statewide Parcels, improved residential class bins | Wisconsin statewide parcel program; aggregates only | `data/sample/tier1_benchmarks.json` |
| Utah Housing Unit Inventory aggregates | Utah Geospatial Resource Center / SGID derivative; aggregates only | `data/sample/tier1_benchmarks.json` |
| Hawaii parcel count and State Land Use acres | Hawaii statewide GIS; aggregates only | `data/sample/tier1_benchmarks.json` |
| Major transit stop inventory | Team-compiled counts of public system facts, not a GTFS extract | `data/sample/transit_inventory.json` |
| Legal-baseline shares | Team assumptions in `config/assumptions.yaml`, not a dataset | `config/assumptions.yaml` |
| ACS 2020–2024 5-year (Lab) | Public domain, U.S. government work | `data/sample/lab/{PA,NH}.json` |
| Census cartographic boundaries, counties 2024 (Lab) | Public domain; simplified in-repo | `data/sample/lab/{PA,NH}_counties.geo.json` |
| WPRDC Allegheny assessments, lot-area bins only | CC0 1.0; 2012 base-year land values | `data/sample/lab/allegheny_lots.json` |
| PASDA Erie County Parcels, lot-area counts only | Pennsylvania state open data (official portal); aggregate counts, no geometry or owner fields | `data/sample/erie_lots.json` |
| HUD FY2026 FMR workbook (optional Lab context) | Public domain; not a model input | committed extract, vintage labeled |
| Lab zoning evidence | Team summaries of public law with source URLs | `config/lab/evidence/{PA,NH}.yaml` |
| ACS B25004 vacancy breakdown, BLS CES construction jobs & materials PPI, USDOT NTAD transit stops, 2024 Gazetteer water/land, VGIN & Microsoft v2 footprint counts, and 11 official state GIS portal counts | Public domain federal series and public state open-data aggregates; zero PII or raw geometry | `data/sample/official_sources.json` |

No raw parcel geometry, owner table, or household microdata is committed. `scripts/get_data.sh` refreshes the Census and FHFA portion, including gazetteer interior points, and falls back to `data/sample/` when the network is unavailable.

# Dependency Licenses

Direct dependencies are pinned in `requirements.txt`. `tests/test_licenses.py` reads installed metadata and fails if a pin is missing from the allowlist or if the license text contains GPL, LGPL, AGPL, MPL, EUPL, CC0, or SSPL. Transitive test dependencies (pulled only because pytest depends on them) are listed for completeness. None are imported by `src/`.

| Dependency | License | Runtime or dev-only | Notes |
| ---------- | ------- | ------------------- | ----- |
| PyYAML 6.0.3 | MIT | Runtime | `yaml.safe_load` only |
| pytest 9.2.0 | MIT | Dev | Test runner |
| ruff 0.17.5 | MIT | Dev | Linter invoked by `scripts/test.sh` (via `.venv` or `python -m ruff`) |
| pluggy (pytest) | MIT | Dev, transitive | Not imported by the app |
| iniconfig (pytest) | MIT | Dev, transitive | Not imported by the app |
| packaging (pytest) | Apache-2.0 or BSD | Dev, transitive | Not imported by the app |
| Pygments (pytest 9) | BSD-2-Clause | Dev, transitive | Not imported by the app |
| Playwright 1.57.0 | Apache-2.0 | Dev (browser tests and `scripts/build_pdfs.py`) | Pinned in `tests/browser/requirements.txt`; not imported by the app |
| latex2mathml 3.81.1 | MIT | Dev (`scripts/build_pdfs.py` only) | Renders the LaTeX in `MODEL_AND_ASSUMPTIONS.pdf` as MathML; no dependencies; not imported by the app |

The web client has no npm dependencies, no chart library, and no remote font. Python's standard library serves HTTP. There is no Flask, FastAPI, or copyleft package. pandas is not imported by the app; `requirements-dev.txt` pins it for the CSV test only, because NumPy's license expression includes CC0.

`docs/sbom.cdx.json` is a CycloneDX 1.5 bill of materials for the resolved tree: PyYAML is `required` (the app); pytest, ruff, and their installed dependencies are `optional` (dev). `tests/test_licenses.py` checks every resolved package. GitHub's dependency graph, once Dependabot is enabled from the repository settings (the `dependabot.yml` file is already in the repo), is the upstream source of truth for alerts. No license exception is requested.

# Security settings

`SECURITY.md` and `docs/REPO_SETUP_GUIDE.md` describe the dashboard toggles for secret scanning, Dependabot alerts, and CodeQL. This repository commits `.github/workflows/codeql.yml` (Python and JavaScript) and `.github/dependabot.yml` (pip and GitHub Actions, with `github/codeql-action*` grouped so `init`, `autobuild`, and `analyze` stay on one version). The HTTP server binds to 127.0.0.1 by default, caps JSON bodies at 64 KB, uses a fixed route map (`STATIC_FILES` plus `/api/...` and allowlisted `/docs/*.md`), and clamps assumption overrides to the published band. Responses send `Content-Security-Policy`, `Permissions-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: no-referrer`. Parcel and WPRDC queries are not allowed to request owner or mailing fields. On Vercel, `GET /api/lab/results` reads committed files only (`allow_compute=False`). Lab acquisition reaches only www2.census.gov, data.wprdc.org, and www.huduser.gov.

Dependabot has opened Python version-bump pull requests (pytest, PyYAML, setuptools, ruff) and GitHub Actions bumps. Python bumps are left unmerged until `requirements.txt`, `docs/sbom.cdx.json`, and `tests/test_licenses.py` are updated in one commit so the locked pins and SBOM stay aligned.

# Other

No noncommercial, research-only, or field-of-use restriction is added on top of Apache-2.0. Data terms remain with the data producers, as described in `docs/DATA_PROVENANCE.md`.

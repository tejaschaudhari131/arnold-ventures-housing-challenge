# Submission Checklist

Advisory only. The Official Rules govern completeness. Team: Tejas Chaudhari, Yoon Yik Ng, and Christopher Severns, Carnegie Mellon University. Tool: Stateframe.

## Eligibility gates

- [x] Reproducible setup from documented commands (`bash scripts/setup.sh`, `bash scripts/run.sh`, `bash scripts/test.sh`, also the Makefile)
- [x] Automated tests covering core logic, with a documented run command (`bash scripts/test.sh`)
- [x] No committed secrets; `.env` is gitignored and `.env.example` has no credentials
- [x] Dependabot alerts and CodeQL enabled in the GitHub security settings; workflows are committed (`.github/workflows/codeql.yml`, `.github/dependabot.yml`) and the dashboard steps are in docs/REPO_SETUP_GUIDE.md
- [x] Approved OSI-compliant license (Apache-2.0)

Verified on 2026-12-20 with the GitHub API: secret scanning and push protection are enabled; open alerts are 0 for Dependabot, 0 for code scanning, and 0 for secret scanning. `main` is branch-protected and requires `test (3.11)`, `test (3.12)`, `judge-path`, `Analyze (python)`, and `Analyze (javascript-typescript)`.

## Deliverables

- [x] Interactive tool (web app at `bash scripts/run.sh`, plus CSV/JSON/Markdown export with the judge audit)
- [x] Slide deck (≤ 30 slides, PDF): `docs/STATEFRAME_DECK.pdf`, 16 slides, rendered from `/deck` by `scripts/build_pdfs.py`
- [ ] Demo video (5 minutes, viewable without an account), recorded by the team from `docs/DEMO_SCRIPT.md`. Link: _to be added_
- [x] Model & Assumptions Overview (`docs/MODEL_AND_ASSUMPTIONS.md` and `docs/MODEL_AND_ASSUMPTIONS.pdf`, 10 pages)
- [x] Source code (this repository)
- [x] Software Bill of Materials (`docs/sbom.cdx.json`, summarized in `docs/DISCLOSURES.md`)
- [x] Policy scenario comparison (`docs/POLICY_SCENARIO_COMPARISON.md` and `docs/POLICY_SCENARIO_COMPARISON.pdf`, 4 pages)

## Scope and disclosures

- [x] Baseline and all five benchmark scenarios, plus the combined package, for all eleven states
- [x] Data provenance documented (`docs/DATA_PROVENANCE.md`)
- [x] AI tools, models, APIs, and dependencies disclosed (`docs/DISCLOSURES.md`)

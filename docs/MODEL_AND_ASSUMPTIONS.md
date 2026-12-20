# Model and Assumptions Overview

Stateframe is a state-level housing policy simulator for the Arnold Ventures / The Turnout Housing Data and Technology Innovation Challenge. Authors: Tejas Chaudhari, Yoon Yik Ng, and Christopher Severns, Carnegie Mellon University. License: Apache-2.0.

The model is a set of closed-form equations in `src/model/equations.py`, applied county by county in `src/model/engine.py`, with every default in `config/assumptions.yaml`. There is no fitted machine-learning model, no pretrained weight, and no lookup of a precomputed grid. The web app posts the current sliders to the same function the tests call.

## 1. Question and outcome

The question is: if a state adopted one of the five benchmark reforms, or the package of all five, how many additional homes would be permitted and completed over five years, relative to continuing the recent production run-rate?

For each state and scenario the engine reports:

- Permits issued over five years (the level, baseline plus the increment).
- Units completed and added to stock over five years.
- The increment over baseline, the annualized rate (increment divided by 5; for the baseline, the level divided by 5), and the percent lift of completions over baseline.

Net completions subtract a demolished home when a teardown or a transit-oriented rebuild replaces it. Permits count every unit in the new building, including replacements, and only when the reform is what induces the building. A transit reform that does not raise floor-area ratio induces nothing.

The official state total is the sum of county results. Feasibility is a curved function of the price-to-cost margin, so a pro forma at the state median is not the average of the county pro formas. The state-median screen exists only as a cross-check (`resolution="state"`).

## 2. Two-tier data architecture

All eleven challenge states run through one schema (`src/data/schema.py`) and one adapter (`src/data/adapters.py`). A new state is a JSON document with the same keys.

**Tier 1, statewide or urban-county parcel or land-use extract.** Connecticut (CAMA lot-size bins), Wisconsin (statewide residential parcel bins), Utah (Housing Unit Inventory mean lot size on urban counties), Hawaii (State Land Use district acres). Observed bins or the lognormal tail replace the imputed lot-feasibility share.

**Tier 2, Census and permits, with parcel fields imputed.** Pennsylvania, Oregon, Virginia, Arizona, Tennessee, Rhode Island, New Hampshire. Every county still has ACS prices, structure, tenure, and a Building Permits Survey cell reconciled to the state total. What is missing is a lot-size distribution and a statewide zoning layer. Pennsylvania's PASDA county portals (Allegheny, Philadelphia, Montgomery, and others) are the natural next adapter. This build does not invent parcel statistics for them. The completeness score records that gap: 0.35 ACS, 0.20 state permits, 0.15 county-permit coverage, 0.20 a tier-1 parcel or land-use observation, 0.10 lot-size bins. Connecticut and Wisconsin score 1.00. Utah scores 0.90 (mean lot, no bins). Hawaii scores 0.87. The tier-2 states score about 0.69 to 0.70, which is full Census and permit coverage and no parcel extract.

**Cross-validation.** On Connecticut, Wisconsin, Utah, and Hawaii the app can hide the parcel extract (`parcel_mode="imputed"`) and, separately, collapse counties to the state median. Section 10 reports the errors. The point of the mode is to show a policymaker how much the answer moves when the rich file is absent.

## 3. Baseline

Let \(B_s\) be the multi-year average annual permits in segment \(s\) (single-family, 2–4 units, 5+ units; 2023–2025 for Pennsylvania and New Hampshire, 2022–2024 for the other nine states). Over \(T = 5\) years at annual trend \(g\),

\[
H(g, T) = \begin{cases} T & \text{if } g = 0 \\ \dfrac{(1+g)^T - 1}{g} & \text{otherwise.} \end{cases}
\]

Central \(g\) is 0, so five-year permits equal \(5 \times\) the annual run-rate exactly. That identity is tested. Completions in a segment equal permits times a completion ratio (central 0.93 single-family, 0.90 small buildings, 0.90 multifamily, 0.92 ADUs). The ratios are assumed never-complete shares. For a steady baseline pipeline, homes permitted just before the window offset homes permitted at the end of it, so the ratio is not a construction schedule. Reform cohorts start from zero. Their timing is an explicit adoption lag and build lag in `config/assumptions.yaml`, and those lags are in the Monte Carlo set.

Permit data is the file actually loaded. Pennsylvania and New Hampshire use the 2023–2025 county Building Permits Survey files. The other nine states stay on the 2022–2024 screening fixture. Each result carries `meta.permit_vintage` (`BPS 2023-2025` or `BPS 2022-2024`). The package chooses county-level best use: inside a transit walkshed the county takes the larger of the TOD path and the path without that claim. Per-lot best use needs parcel data and is future work.

The fee cut on the baseline pipeline is half of that segment's own fee, divided by that segment's own cost stack. Homes created by a zoning reform carry the fee cut inside their own pro forma only when fees are in the package.

Where the Lab has county permit files (Pennsylvania and New Hampshire), its pipeline baseline is the same sum: five times the 2023–2025 county average, times 0.93 / 0.90 / 0.90. The Lab reads the 5+ share from `completion_ratio_mf`. That pipeline total matches the core baseline. The Lab's published baseline is the pipeline plus a host adjustment for already-legal homes the permit window cannot contain yet, so the two headline baselines are not the same number.

County permit cells are reconciled to the state Building Permits Survey total. Counties present in the county file keep their counts. Any residual is spread to non-reporting counties by housing-unit weight. If the reporting counties already exceed the state, they are scaled down. After reconciliation, county permits sum to the state total.

## 4. Shared building blocks

All of these are functions in `src/model/equations.py`.

**Margin.** \((V - C) / C\). A non-positive cost returns a large negative margin only when value is also negative; a zero cost with non-negative value returns 0.

**Feasibility share.** \(\Phi((m - m^\star) / \sigma)\), where \(\Phi\) is the standard normal CDF via `math.erf`, \(m^\star\) is the hurdle (central 0), and \(\sigma\) is cross-site dispersion of the margin (central 0.22). A site at a zero margin is a coin flip. The normal CDF is a distribution of sites, not a statistical fit to a particular state's historical response.

**Homeowner or merchant value.** Gross rent capitalization is \(\text{rent} \times 12 \times (1 - \text{opex}) / \text{cap rate}\). Sale value per unit is \((\text{median value} / 1{,}800) \times \text{premium} \times \text{unit size}\), with central premium 1.10.

**Cost shock on an existing pipeline.** \(dQ = Q \cdot \varepsilon \cdot (\text{savings} / \text{cost base})\), central \(\varepsilon = 0.80\) (band 0.35 to 1.60). Land is not in the cost base. Land is the residual the pro forma already tests.

**Integer counties.** Hamilton's largest-remainder method turns county weights into integers that sum exactly to the rounded state total. The county table in the app is that allocation. Adding the column recovers the state.

**Context.** A county is urban above 1,500 homes per square mile or a transit-commute share of 6 percent, suburban above 200 homes per square mile, and rural otherwise (core engine; the Lab uses 2,000 per config/lab/assumptions.yaml:27). Parking minimums, market ratios, and the surface-versus-structured mix depend on that label.

## 5. Scenario 1 — accessory dwelling units

The benchmark allows one detached or semi-detached ADU of at least 600 square feet on a lot with an existing single-family building, with no additional parking.

Eligible homes =

\[
(\text{detached} + 0.35 \times \text{attached}) \times \text{geography} \times (1 - \text{already legal}) \times \text{tenure} \times \text{lot feasibility}.
\]

Tenure weights owners at 0.90 and landlords at 0.40 of the occupied mix. Lot feasibility is the share of lots of at least 5,000 square feet (semi-detached). Where bins exist, the share interpolates inside the cutoff bin. Utah has a mean (22,218 square feet) and no bins, so the share is the lognormal tail at \(\sigma_{\ln} = 0.70\). Tier-2 states use the imputed share 0.89, the midpoint of the Connecticut and Wisconsin screens. The central prototype is 800 square feet, not the 600 square foot minimum.

Cost is hard cost per square foot (central $250) times the state's single-family cost index, plus 12 percent soft cost, plus a $6,000 fee. Parking cost is $0 because the benchmark includes the waiver. Value is the maximum of the homeowner gross yield (rent scaled by 0.85, cap rate 4.5 percent, no operating-expense ratio, no developer profit) and the sale value of the square feet.

Annual adoption hazard is \(\min(0.06,\ 0.004 \times e^{1.2 \times \text{margin}})\). The five-year share is \(1 - e^{-\text{hazard} \times 5}\). Permits are eligible homes times that share, then capped at 4.5 percent of eligible homes so the central hazard does not silently hit a ceiling. The high hazard band does hit it in some states. Completions apply the 0.92 ADU ratio.

Already-legal shares, central: Pennsylvania 0.15, Connecticut 0.67 (Public Act 21-29 with municipal opt-outs; band 0.32–0.75; the result is the residual gap), Wisconsin 0.10, Utah 0.35, Oregon 0.70, Hawaii 0.40, Arizona 0.25, Virginia 0.20, Tennessee 0.15, Rhode Island 0.30, New Hampshire 0.45 (RSA 674:72). These are assumptions with low/high bands, not a measurement of each ordinance.

**Allegheny parcel cross-check (Pennsylvania lot screen).** Pennsylvania has no statewide lot-size file, so its 0.89 lot share is imputed. The one large observed sample is the WPRDC Allegheny County Property Assessments roll: 403,843 single-family and townhouse/rowhouse parcels, committed as aggregate lot-area bins in `data/sample/lab/allegheny_lots.json` (CC0, 2012 base-year assessed areas). With the engine's own bin interpolation, 0.690 of those parcels are at least 5,000 square feet and 0.517 are at least 7,500. `allegheny_lot_check` in `src/model/audit.py` reruns Pennsylvania with those shares in place of 0.89: statewide ADUs move from 30,213 to 23,436 and 17,542, the package from 46,219 to 39,338 and 33,354, and Allegheny's own ADUs from 2,894 to 2,245 and 1,680. Allegheny is more built-up than most of the state, so this is a lower-side sensitivity, not a replacement; the locked headline keeps the imputed share. The check appears in the Judge audit, the case study, and the exports.

**Erie parcel cross-check (upper side).** PASDA, Pennsylvania's official portal on the challenge list, publishes one public parcel layer: Erie County, 112,686 parcels. `src/data/erie_lots.py` stores only `returnCountOnly` counts per lot-area bin (`Shape_Area`, square feet in EPSG:2271) in `data/sample/erie_lots.json`. The layer has no land-use field, so farms, commercial, and vacant parcels are counted too, which pushes the share up: 0.851 are at least 5,000 square feet and 0.700 at least 7,500. Applied statewide, 0.851 gives 28,894 ADUs and a 44,880 package (`erie_lot_check`). Both observed counties sit below the 0.89 imputation, so the published ADU figure is more likely high than low.

## 6. Scenario 2 — missing middle

Parcels now limited to one house may hold 2 to 6 units, up to 3 stories. The benchmark says setbacks and lot coverage do not further constrain that building, so lot size is not a second screen here.

Two pathways:

1. **Teardown** of an obsolete slice of the pre-1940 stock (central 20 percent of that stock, times the legal gap). Opportunity cost is 40 percent of the county median, not the whole house. Revenue is the sale or rent value of an expected 4 units of 1,050 square feet at $225 per square foot Type V-B, indexed, plus soft costs, a $25,000 fee, mandated parking, demolition, and a 15 percent profit on hard plus soft. Net units per parcel are expected units minus one. In most counties this margin is negative. The model says so.

2. **Conversion** keeps the house and adds 1.5 units of 900 square feet at $165,000 per unit before the cost index. The eligible pool is 14 percent of single-family homes in the legal gap, minus parcels already counted as teardowns. This is where near-term units come from.

Both pathways are paced by a cumulative hazard (central annual pace 0.08). Completions use the small-building ratio. A county absorption cap then binds: net merchant completions cannot exceed the maximum of (baseline county completions × absorption ratio) and (housing stock × 0.002 × absorption ratio). Central absorption ratio is 0.75. Standalone, missing middle may use the whole cap. In the package it shares the cap with transit-oriented rebuilds.

## 7. Scenario 3 — transit-oriented density

Major transit stops are defined in `data/sample/transit_inventory.json` and justified as follows. A major stop is a local fixed-guideway station (heavy rail, light rail, commuter rail, streetcar) or a bus-rapid-transit station, or a stop on a bus corridor with scheduled headway of 15 minutes or better. Intercity Amtrak-only stops are excluded. New Hampshire has zero rail and zero BRT stations under that definition, so its transit scenario is about 5 completions. Downeaster stops are intercity and are not reclassified to manufacture a result.

Walkshed area is

\[
\left(n_{\text{rail+BRT}}\pi r^2 + \text{bus miles} \times 2 b\right) \times (1 - \text{overlap}).
\]

Central \(r = 0.50\) miles and \(b = 0.25\) miles. Both are sliders, so the 0.25-mile and 0.50-mile cases are both in the published band. Overlap is a screened factor (0.42 in Pennsylvania, 0.05 in New Hampshire), not a geometric union of polygons. Homes in the shed equal area times 4,500 units per square mile, allocated across counties by transit-commute share times housing units, and capped at each county's stock. `tod_station_scale` (central 1.0) is the inventory uncertainty.

Eighteen percent of walkshed homes are redevelopment candidates. The replacement building uses a podium cost of $325 per square foot times the multifamily cost index, a $40,000 fee, parking at 0.25 spaces (the reduced transit ratio, not the citywide minimum), and a 12 percent transit price premium. Net new units per rebuilt home are \(\text{FAR}_{\text{policy}} / \text{FAR}_{\text{existing}} - 1\). Central FAR goes from 1.3 to 3.5. If that ratio is 1, rebuilt homes are zero: the reform did not change the envelope. Gross permits, when the envelope does rise, are rebuilt homes times (net per home + 1), because replacements are permitted too. Completions are the net times the multifamily ratio, then the absorption cap.

## 8. Scenario 4 — parking

The mandate falls to a market ratio that is still below the mandate and depends on context. Central minimums are 1.25 urban, 1.75 suburban, 2.00 rural. Central market ratios are 0.70, 1.25, and 1.70. The market ratio is capped at the minimum, so a slider cannot invent a mandate that is looser than the market.

Space cost is a surface stall (central $8,500) times the cost index, except in urban counties, where 60 percent of stalls are structured at $35,000. Underground ($55,000) is in the file as a high-cost reference and is not the central urban mix. Savings per unit are \((p_{\min} - p_{\text{mkt}}) \times\) space cost. That saving shifts the baseline pipeline through the supply elasticity. A second channel unlocks units on footprint-constrained sites: freed area is spaces saved times 325 square feet, divided by the area the market-parking project still needs, times the constrained share (core engine: 0.45 urban, 0.18 suburban, 0.05 rural from `config/assumptions.yaml`; the Lab uses 0.15 / 0.05 / 0.02 in `config/lab/assumptions.yaml`. ASSUMPTION, widened range). Single-family uses a quarter of that share, small buildings 60 percent. The yield fraction is capped at 1.5.

## 9. Scenario 5 — fees

The published Screening fee scenario halves each segment's own fee assumption on the baseline pipeline: $15,000 single-family (`sf_fee_per_unit`), $25,000 for 2–4 unit buildings (`mm_fee_per_unit`), and $40,000 for 5+ (`tod_fee_per_unit`). The saving is 0.5 × the segment fee. The denominator of the percent cost change is that segment's own stack: hard cost plus soft cost plus mandated parking plus the segment fee (`segment_fee_savings` and `pipeline_increment` in `src/model/engine.py`). ADUs carry their own $6,000 fee. Homes created by a zoning reform carry the cut inside their own pro forma only when fees are in the package.

The Handbook benchmark is different: a uniform $50,000 stack, cut by 50 percent, a $25,000 reduction on every home. The Small Homes Policy Lab uses exactly that (`fee_per_unit`, locked in `config/lab/assumptions.yaml`). Screening reports it beside the published number as the **$50k Handbook Benchmark Comparison** (`fee_benchmark` in `src/model/audit.py`, which calls `simulate_state(fee_basis="handbook")`). That rerun puts $50,000 in every segment of the same pipeline equation and leaves the zoning pro formas and the parking channel unchanged. In Pennsylvania the fee scenario is 1,524 completions on segment fees and 2,932 on the uniform stack; the package is 46,219 and 47,627. The locked headline uses the segment fees. Neither figure claims that any state charges these fees today. The reduction fraction slider runs from 25 percent to 75 percent. A zero cut is the neutral-policy identity, not a slider position.

## 10. Package, overlap, and the cross-check

The package applies the fee cut inside the zoning pro formas and lets missing-middle parking fall to the market ratio. It then removes double-counted parcels, county by county:

- Transit-oriented rebuilds keep the walkshed.
- Missing middle is scaled by the share of homes outside the walkshed.
- ADUs are scaled by the single-family homes not consumed by those two pathways.
- Parking yield inside the walkshed is dropped, because the podium pro forma already used the reduced parking ratio.
- The fee increment on the baseline pipeline is kept. Those projects were legal without the zoning reforms.

Missing middle and transit then share one absorption cap. The five components sum to the package. Because the zoning pro formas get cheaper under the fee and parking pieces, the package can exceed the sum of the five reforms run alone. That is synergy inside a project, not the same parcel counted twice. The identity test checks the component sum. A separate test of the overlap rule, with packaged economics equal to standalone economics, checks that missing middle and parking fall when the walkshed is non-empty.

**Who gets credit inside the package (exact Shapley split).** The component sum above credits shared lots by pathway, not by reform. To credit reforms fairly, `package_decomposition` in `src/model/engine.py` runs the package for all 2⁵ = 32 on/off combinations of the five reforms. Let \(v(S)\) be the package increment with set \(S\) switched on. Reform \(i\) receives

\[
\phi_i = \sum_{S \subseteq N \setminus \{i\}} \frac{|S|!\,(5-|S|-1)!}{5!}\,\bigl(v(S \cup \{i\}) - v(S)\bigr),
\]

its average marginal contribution over every order in which the package could be assembled. The five values add up to \(v(N) - v(\varnothing)\), and \(v(\varnothing) = 0\), so they add up to the package exactly; largest-remainder rounding keeps the integers summing to the rounded total. Pennsylvania: ADUs 30,448, missing middle 10,817, transit-oriented density 337, parking 1,723, fees 2,894, total 46,219. The API returns this as `package_split` on `POST /api/simulate`, and the app shows it under the package card and in the Judge audit.

**Neutral policy.** Setting already-legal shares to 1, policy FAR equal to existing FAR, market parking equal to the minimum, the fee cut to 0, and the transit parking ratio equal to the urban minimum produces an increment of exactly 0 on permits and completions. Tested on Pennsylvania.

**Tier-1 versus tier-2, central case, five-year incremental completions.**

| State | Screen | ADUs | Missing middle | TOD | Package |
| ----- | ------ | ---: | -------------: | --: | ------: |
| CT | Full | 2,650 | 3,452 | 1,481 | 8,469 |
| CT | Hidden parcels | 2,460 (−7.2%) | 3,452 (0) | 1,481 (0) | 8,278 (−2.3%) |
| CT | State median | 2,319 (−12.5%) | 986 (−71%) | 212 (−86%) | 4,598 (−46%) |
| WI | Full | 10,329 | 1,164 | 33 | 14,103 |
| WI | Hidden parcels | 10,431 (+1.0%) | 1,164 | 33 | 14,205 (+0.7%) |
| WI | State median | 10,589 (+2.5%) | 506 (−57%) | 14 (−57%) | 12,945 (−8.2%) |
| UT | Full | 5,656 | 6,662 | 643 | 16,386 |
| UT | Hidden parcels | 5,230 (−7.5%) | 6,662 | 643 | 15,956 (−2.6%) |
| UT | State median | 5,126 (−9.4%) | 5,522 (−17%) | 270 (−58%) | 14,408 (−12.1%) |
| HI | Full | 1,552 | 3,511 | 70 | 5,873 |
| HI | Hidden parcels | 1,669 (+7.5%) | 3,777 (+7.6%) | 70 | 6,296 (+7.2%) |
| HI | State median | 1,720 (+10.9%) | 3,581 (+2.0%) | 45 (−35%) | 6,030 (+2.7%) |

Hiding Hawaii's land-use wall sets the geography-eligible share to 1.0 (the tier-2 default) instead of 0.93. That is why ADUs and missing middle rise there, and why its package Monte Carlo band widens modestly (1.09× the full band). Connecticut's band widens by 1.17×, Wisconsin's by 1.27×, and Utah's changes to 0.92× when the extract is hidden and the feasibility dispersion is scaled by the tier-2 multiplier 1.35. The practical recommendation: do not wait for a statewide parcel file to rank these reforms. County ACS prices and county permits already carry the variation that moves missing middle and transit. Lot-size microdata moves the ADU pathway by a few percent inside this five-year stock model.

## 11. Calibration anchors

Accessed 2026-10-25. National unit-weighted Building Permits Survey value, 2022–2024 average: $297,175 single-family and $150,337 multifamily (5+). State cost indexes are the state's unit value divided by that anchor, shrunk toward 1 when the cell has fewer than 800 units, and clamped to [0.55, 2.40]. Hawaii's multifamily index remains about 2.25 because the cell is not thin enough to shrink away a genuinely high valuation. FHFA All-Transactions index, 2000 = 100, latest year 2025 in the workbook dated March 31, 2026. Population growth is the annualized Census PEP change from July 1, 2020 to July 1, 2024.

Illustrative anchors: Pennsylvania median value $240,500, rent $1,162, transit commute 3.9 percent, pre-1940 share 25 percent, 67 counties. Connecticut median $343,200, nine planning regions (2022 geography; Western Connecticut's median is far above the state). Virginia 133 county equivalents, multifamily cost index 0.75. These are in the fixture file, not typed into the equations.

## 12. Uncertainty

Sliders are the `ui: true` parameters plus the three legal shares. Each has a published low, central, and high. Overrides outside the band are clamped. The tornado sets one slider to low, then high, and records the swing in the selected outcome. The Monte Carlo draws every slider, plus the adoption and build lags, from a triangle (mode = central, support = the band) with seed 20261014. If a slider is overridden, that override becomes the mode of its triangle. The draw still varies between the published low and high. It is not frozen at the override. Config sets 250 draws (`config/assumptions.yaml`). The CLI, the headline band in the web app (`POST /api/audit`), the one-page brief, and the JSON and Markdown exports use those 250 draws; for the Pennsylvania package that band is 25,769–74,971 (p50 48,062), shown next to the 46,219 headline. The on-demand Sensitivity tab uses 80 draws for speed, which is also what `POST /api/sensitivity` uses when `draws` is omitted. Sending `draws: null`, a non-integer, or a value outside 20–400 returns HTTP 400 with `draws must be an integer from 20 to 400.` The cross-check endpoint uses 20–200 and the same rule. The UI cross-check uses 40. `src/model/crossval.py` defaults to 60. Repeating the seed repeats the percentiles. The band is a sensitivity statement about the published ranges. It is not a forecast interval from historical forecast errors. Sensitivity follows the open view: one reform when that reform is selected, and the active package when the package is selected.

Parameters that move the package most, in the central case, are the ADU adoption hazard, the price shock, the construction-cost shock, and the missing-middle conversion cost. In Virginia and Hawaii the conversion-cost and price swings are the same order of magnitude as the central result. That is the model telling you the five-year total is a tail of feasible projects, not a count of zoned capacity.

## 13. What this model cannot tell you

Each scenario carries its own list in the app. The common limits:

- It does not predict which parcel, owner, or lender acts. The hazard rates stand in for that behavior, and they dominate the ADU result.
- It does not draw setbacks, slope, septic, or historic status. Physical feasibility is a lot-size screen, and missing middle follows the benchmark in assuming setbacks do not bind.
- It does not clear infrastructure, school capacity, or political opposition. The pace hazard is a construction speed, not a hearing calendar.
- It does not feed prices back to an equilibrium. The absorption cap is the only demand-side brake.
- It does not know the rent an ADU achieves or whether the unit houses a family member instead of a tenant.
- It does not treat station counts as a parcel-to-stop join. `tod_station_scale` is the honest knob.
- It does not measure today's fee schedule. Scenario 5 halves assumed segment fees; the $50,000 Handbook stack is reported beside it as a comparison.
- Where a reform is already partly law, the result is the residual gap, not the effect of the earlier statute.

A zero policy change produces a zero increment. Higher fee cuts, higher supply elasticity, higher prices, and a higher allowed FAR (when the absorption cap is not doing the work) raise the corresponding outcome. Those properties are tested in `tests/`.

## 14. Adding a state

Supply a state object and a list of counties with the keys in `REQUIRED_STATE_KEYS` and `REQUIRED_COUNTY_KEYS`. Set the tier. Optionally attach a `tier1` object with `lot_bins_sqft` or `mean_lot_sqft` or `urban_land_share`. Add a transit-inventory row and a legal-share block in `config/assumptions.yaml`. Run `validate_state`. The engine does not branch on the state postal code except to read those inputs. Parcel adapters must call `assert_no_pii` and must not request owner or mailing fields.

## 15. Small Homes Policy Lab

The Lab is a county-level comparison of small-home reforms in Pennsylvania (all 67 counties) with New Hampshire as a portability test. It is documented in [SMALL_HOMES_LAB.md](SMALL_HOMES_LAB.md) and configured in `config/lab/`. It resolves competing options lot by lot, keeps unknown zoning unknown, and reports ACS sampling error separately from the assumption envelope. The Lab envelope is 2,000 seeded triangular draws (`config/lab/assumptions.yaml`:17) and is precomputed; Vercel never runs it. The Lab and the core engine answer different questions and use different hosts and uptake assumptions, so their ADU totals differ; section 9 of the Lab method explains the gap. New Hampshire is the portability test (`docs/NH_PORTABILITY.md`). The four-page comparison is `docs/POLICY_SCENARIO_COMPARISON.md`.

**Screening-to-Lab reconciliation, Pennsylvania.** Screening's package is 46,219; the Lab's is 13,285; the gap is 32,934. Nearly all of it is ADUs (30,213 versus 2,742). The parameters that differ, with their measured effect at published defaults (`reconciliation` in `src/model/audit.py`; the ADU steps come from `src/adu_fee_note.py`):

| Driver | Screening | Lab | Effect in Pennsylvania |
| ------ | --------- | --- | ---------------------- |
| ADU fee | $6,000 per ADU (`adu_fee_per_unit`, assumed) | $50,000 Handbook stack on every home | Lab ADUs 2,742 at $50,000; 5,652 at $6,000 |
| ADU valuation and lags | Homeowner yield: 4.5% cap rate, rent × 0.85, no operating share | Rental valuation, explicit adoption and build lags | Lab ADUs 14,392 with homeowner valuation, 22,481 without lags, against Screening's 30,213 |
| Fee-shock basis | Half of segment fees ($15,000 / $25,000 / $40,000) | Half of the uniform $50,000 stack | Screening fee scenario 1,524 on segment fees; 2,932 on the $50,000 stack |
| Supply elasticity | 0.80, assumed (band 0.35–1.60) | 1.75, Saiz 2010 metro mean, set through `pipeline_sigma` | The fee shock is linear in elasticity: at $50,000 and 1.75, Screening's fee scenario would be 6,414, against the Lab's 5,360 |
| Absorption cap | Missing middle and TOD share a county merchant cap (`absorption_ratio` 0.75) | No merchant cap; five-year hazards pace delivery | Binds in Pennsylvania's package and trims 553 homes (uncapped 46,772); it narrows the gap rather than causing it |
| Scope | Five reforms, including TOD | Four small-home benchmarks | Screening TOD adds 612 standalone |

The remaining ADU difference after those steps (about 26 percent of Screening's ADUs) is county-level host and lot competition in the Lab versus the screening adoption hazard. The same table is in the app's Judge audit and in the Pennsylvania JSON and Markdown exports.

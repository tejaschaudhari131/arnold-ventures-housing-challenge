# Policy Scenario Comparison

Small Homes Policy Lab, five-year window 2027–2031. Tejas Chaudhari, Yoon Yik Ng, and Christopher Severns, Carnegie Mellon University. Outcome: **net new homes completed**; a rebuild that replaces one house with four counts +3. Figures come from `src/lab/engine.py`, `config/lab/`, and `data/sample/lab/`. App: https://stateframe-housing.vercel.app/lab.

The Lab compares four Handbook benchmarks — ADUs, missing middle (2–6 homes), parking, and a 50 percent cut of the $50,000 fee — across all 67 Pennsylvania counties, plus a package and an approval-reform extra. Transit-oriented density is not a small-homes reform; the eleven-state core engine runs it, in a separate table at the end.

## Pennsylvania, statewide

Baseline is 113,305 five-year completions: the 2023–2025 Building Permits Survey run-rate at the core engine's completion shares (0.93 / 0.90 / 0.90), plus a 36-home host adjustment. Other columns are increments.

| Scenario | Central | Likely range | Zoning bound | Census survey error |
| -------- | ------: | -----------: | -----------: | ------------------: |
| Baseline (level) | 113,305 | 105,247–117,010 | 113,300–113,307 | ±3 |
| ADUs | +2,742 | 457–4,438 | 2,013–3,303 | ±86 |
| Missing middle (2–6) | +5,775 | 1,564–9,547 | 4,708–6,568 | ±120 |
| Parking | +301 | 96–561 | 301–301 | ±0 |
| Fees | +5,360 | 2,047–6,511 | 5,356–5,362 | ±2 |
| Package (extra) | +13,285 | 6,313–17,512 | 11,776–14,423 | ±111 |
| Approval (extra) | +6,657 | 4,500–10,926 | 6,657–6,657 | ±0 |

Three uncertainty layers are reported and never added: 2,000 seeded triangular draws over the published assumptions (likely range), the zoning priors alone (zoning bound), and ACS 90 percent margins combined in quadrature. Evidence coverage is 13.1 percent for ADUs (Philadelphia prohibited, Pittsburgh allowed as of 2026-10-29) and 0 percent for 2–6 homes. Unknown zoning is a prior, never zero.

Envelope sampling error (bootstrap SE of the statewide P50, 2,000 draws, seed 20261107): Baseline (level) ±123; ADUs ±33; Missing middle (2–6) ±84; Parking ±6; Fees ±38; Package (extra) ±92; Approval (extra) ±70.

**Ranking of the four Handbook benchmarks: Missing middle > Fees > ADUs > Parking.** Central estimate favors Missing middle; Fees ahead in 46% of draws (draw medians Fees 4,134 vs MM 4,346). That pair is a close call (922 of 2,000 draws) and it flips at a zoning bound, so it is not a Statistical tie: the trailer does not win a majority of draws. F_CA, the judgmental California feasible-lot share, is in the envelope (central 0.5, range 0.3 to 0.7). Rebuilds of four or six homes almost never pencil; the missing-middle increment is nearly all `mm2`.

**The package is not a sum.** Legalizing ADUs and 2–6 homes on the same lots, resolved one option per lot, delivers 5,424 homes. Adding the two separate scenarios would count 8,517 (competition reduces that sum by 3,093). The fee cut then adds 7,321 and removing parking minimums adds 540, for a package of 13,285 against 14,178 if the four benchmarks are added. Lot delivery uses the screening completion ratios.

Implied cost elasticity is 1.75, the Saiz 2010 metro mean (QJE 125(3)); the envelope draws ε ~ triangular(0.25, 1.75, 3.0). At ε near 0 the fee increment is +27 and parking +100.

## Allegheny County walkthrough

436,257 single-family hosts (ACS 2020–2024) with observed WPRDC lot-area bins from 403,843 parcels. Pittsburgh's ADU ordinance is observed on its 93,348 hosts; the rest of the county is unknown (ADU evidence coverage 21.4 percent).

| Scenario | Allegheny increment | Likely range | Zoning | Census survey error |
| -------- | ------------------: | -----------: | -----: | ------------------: |
| Baseline (level) | 14,275 | 12,878–14,606 | 14,271–14,278 | ±3 |
| ADUs | +127 | 11–257 | 93–153 | ±10 |
| Missing middle | +386 | 67–737 | 323–432 | ±25 |
| Parking | +81 | 23–130 | 81–81 | ±0 |
| Fees | +838 | 291–986 | 835–841 | ±2 |
| Package | +1,548 | 657–1,977 | 1,440–1,629 | ±35 |
| Approval | +828 | 550–1,338 | 828–828 | ±0 |

Fees lead missing middle here (gap 453; 20% of draws flip): more pipeline to move, fewer unknown lots to unlock. In the Lab, click Allegheny and open Why this result? for every tagged input.

## New Hampshire portability

The lower-data test: 10 counties, no lot file, a statewide ADU statute (RSA 674:72, detached hosts from 2025-07-01), and SB 284's one-space parking cap (2025-09-13). ADU evidence coverage is 92 percent; missing middle 0 percent.

| Scenario | NH increment | Likely range | Zoning | Census survey error |
| -------- | -----------: | -----------: | -----: | ------------------: |
| Baseline (level) | 22,788 | 21,147–23,472 | 22,756–22,810 | ±19 |
| ADUs | +38 | 6–57 | 19–60 | ±3 |
| Missing middle | +870 | 267–1,499 | 750–966 | ±67 |
| Parking | +29 | 6–43 | 19–36 | ±2 |
| Fees | +1,001 | 408–1,161 | 981–1,015 | ±8 |
| Package | +1,890 | 949–2,583 | 1,749–2,003 | ±72 |
| Approval | +1,327 | 899–2,185 | 1,327–1,327 | ±0 |

ADUs add only +38 because about 57 percent of detached hosts already allowed one; that slice and SB 284's 73-home parking response stay in Baseline. Fees lead missing middle, a close call (47% of draws). The same code and assumption file run both states. Detail: `docs/NH_PORTABILITY.md`.

## Limits and reproduction

Neither model names a parcel, builder, or sale price, drafts a statute, or feeds prices back beyond an absorption cap (core) or a five-year hazard (Lab). Rebuilds of four and six homes are legal under missing middle and almost never feasible at Pennsylvania prices. Applying the Handbook's $50,000 fee to ADUs is a judgment call; the core engine uses $6,000 (see below). Verify every number here in under a minute with `python scripts/check_numbers.py` and `python -m src.lab.check` (fingerprints cover configs, extracts, and Lab source); `python -m src.lab.results` regenerates the 2,000-draw envelope.

## Core engine, eleven challenge states

The core engine (`src/model/engine.py`, `config/assumptions.yaml`) estimates statewide completions for all five Handbook reforms, including transit-oriented density, in eleven states. Baseline is the level; other columns are net completions added. Do not add these columns to the Lab table. Pennsylvania's package of 46,219 has a likely range of 25,769–74,971 (10th–90th percentile, 250 seeded draws). Its fee scenario halves segment fees ($15,000 / $25,000 / $40,000) for +1,524; on the Handbook's uniform $50,000 stack it would be +2,932 (package 47,627). Pennsylvania's imputed 0.89 ADU lot share compares with 0.69 observed on Allegheny's parcels, which would put core ADUs at 23,436.

| State | Tier | Baseline completions | ADUs | Missing middle | TOD | Parking | Fees | Package | Permit data |
| ----- | ---- | -------------------: | ---: | -------------: | --: | ------: | ---: | ------: | --- |
| PA | 2 | 113,269 | 30,213 | 9,613 | 612 | 1,458 | 1,524 | 46,219 | BPS 2023-2025 |
| CT | 1 | 26,470 | 2,650 | 3,452 | 1,481 | 440 | 443 | 8,469 | BPS 2022-2024 |
| WI | 1 | 98,922 | 10,329 | 1,164 | 33 | 753 | 1,273 | 14,103 | BPS 2022-2024 |
| UT | 1 | 124,116 | 5,656 | 6,662 | 643 | 683 | 1,469 | 16,386 | BPS 2022-2024 |
| OR | 2 | 79,606 | 3,229 | 6,720 | 1,864 | 691 | 1,081 | 13,822 | BPS 2022-2024 |
| HI | 1 | 18,059 | 1,552 | 3,511 | 70 | 117 | 135 | 5,873 | BPS 2022-2024 |
| AZ | 2 | 273,771 | 20,747 | 13,797 | 204 | 1,880 | 3,618 | 45,195 | BPS 2022-2024 |
| VA | 2 | 167,814 | 30,203 | 28,833 | 6,360 | 1,891 | 2,797 | 72,580 | BPS 2022-2024 |
| TN | 2 | 208,075 | 17,266 | 7,545 | 111 | 1,168 | 2,634 | 30,817 | BPS 2022-2024 |
| RI | 2 | 6,527 | 1,842 | 2,073 | 111 | 55 | 82 | 4,550 | BPS 2022-2024 |
| NH | 2 | 22,463 | 2,278 | 1,143 | 5 | 102 | 247 | 4,180 | BPS 2023-2025 |

Lab at the Handbook's $50,000 fee: +2,742. Lab at a $6,000 fee: +5,652. Core at a $6,000 fee: +30,213. The same $6,000 fee does not match because the Lab is a county-level model and the core uses a different adoption and valuation model. The Lab's Pennsylvania ADU increment (+2,742) applies the Handbook's $50,000 per-home fee to ADUs. The core Stateframe engine uses its own $6,000 ADU fee and reports +30,213. Walking the Lab toward the core: value the ADU the way a homeowner does — 4.5 percent cap rate, no operating share, rent × 0.85 (+14,392); then drop adoption and build lags (+22,481), within about 26 percent of the core. The Lab numbers answer the Handbook scenarios (Handbook $50,000 per-home fees, county-level model). The core numbers are an eleven-state screening model with a $6,000 ADU fee. Pennsylvania package: Lab +13,285, core +46,219. See the Lab at https://stateframe-housing.vercel.app/lab and the core engine at https://stateframe-housing.vercel.app/. The Lab baseline (113,305) and the core baseline (113,269) differ by +36. Pennsylvania's core permits are the same 2023-2025 county files as the Lab. The Lab pipeline uses the same never-complete shares as the core (0.93/0.90/0.90), including completion_ratio_mf for 5+ homes, so the pipeline baselines match. The residual after the host term is +0. The Lab also adds a +36 host adjustment for already-legal homes the permit window cannot contain yet.

Rank reforms by homes inside one model, not by percent lift. The fee cut is the most stable core-engine reform (about 0.8 to 1.7 percent of baseline across all eleven states). Transit-oriented density is local: 6,360 in Virginia, 5 in New Hampshire. Legalization leads where rents clear conversion costs on prohibited lots; fee relief leads where ADUs are already allowed or permit pipelines dominate. Open the Why drawer or "Show the math" before a number leaves the room.

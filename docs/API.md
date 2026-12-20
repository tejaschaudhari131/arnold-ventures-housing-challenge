# HTTP API

The app is a fixed set of routes on the standard-library server (`src/web/server.py`). Nothing the client sends is joined onto a filesystem path.

## `POST /api/sensitivity` and `POST /api/crossval`

`draws` is optional.

- Omit `draws` and the server uses its default (80 for sensitivity, 40 for cross-check).
- A JSON integer inside the allowed range is used as given. Sensitivity allows 20–400. Cross-check allows 20–200.
- `draws: null` is not the default. It returns HTTP 400 with `draws must be an integer from 20 to 400.` on sensitivity, and `from 20 to 200` on cross-check.
- The same 400 is returned for non-integers and for strings that are not ASCII digits. That includes `²`, Arabic-Indic `٢٠`, `""`, `" 20"`, `"1e2"`, and `true`. The body does not repeat the rejected value.

## `POST /api/lab/why`

`scenario` may be one published Lab scenario, or `selection` together with `reforms`, a list of `adu`, `missing_middle`, `parking`, and `fees`.

- An empty list returns HTTP 200 and `empty: true`. Extra homes are 0. It does not explain the baseline as if a reform were selected.
- Two or three reforms return HTTP 200. Eligible and feasible in that JSON are the sum of those reforms, and the note says lots may overlap. The likely range is not computed for that mix. The illustrative options use the fee cut, parking minimums, and ADU parking rule from every selected reform together, so the list order does not change `.options`.
- One reform, or all four, uses that scenario or the package.
- An id outside `adu`, `missing_middle`, `parking`, and `fees` returns HTTP 400 with `Unknown reform.` The id is not dropped and is not repeated in the body. The same 400 applies to the brief, the county CSV, and `GET /api/lab/why` when `reforms` is in the query (`reforms=adu,not_a_reform` or repeated `reforms` keys). `baseline`, `package`, `approval`, and `tod` are not selection ids.
- A repeated id returns HTTP 400 with `Duplicate reform.` It is not counted twice, and it is not dropped. The same 400 applies to the brief and the county CSV.
- The four ids in any order are the package. A shorter unique list is a custom mix.

## `POST /api/lab/recompute`

Recompute always evaluates every Lab scenario: baseline, each reform, and the package. A custom mix is not a new model run. The page adds the selected rows itself.

`reforms` may be omitted. When it is sent, it is the same list as Why: unknown ids return HTTP 400 `Unknown reform.`, and a repeated id returns HTTP 400 `Duplicate reform.` A valid list does not drop scenarios from the response.

## `POST /api/lab/export`

`format` is `md`, `html`, or `csv`. `reforms` is the same list. For zero, two, or three reforms the county CSV leaves p10, p90, and the zoning columns blank and sets `range_role` to `Reference range (defaults) not computed for this mix`. Those cells are not filled with baseline numbers.

A two- or three-reform file does not use the columns `eligible` and `feasible`. It uses `eligible_sum_of_reforms` and `feasible_sum_of_reforms`, because adding those counts double-counts lots that appear in more than one reform. Each data row sets `basis` to `sum of per-reform counts; lots may overlap; not a joint count` and `central_basis` to `simple sum of standalone results, not modelled jointly`. `close_call_top_benchmark` is `not computed for mix`, not `no`. The file starts with that header row. There is no comment line above it. An empty selection leaves the count cells blank and sets `central_basis` to `no reforms selected`.

The Lab page download uses those same columns. A 2- or 3-reform brief says `Close call: not computed for mix` instead of a statistical tie. The on-screen badge uses the same words.

## `POST /api/takeaways`

Takes the same body as `POST /api/simulate` (`state`, `reforms`, `overrides`). Returns:

- `takeaways`: up to four plain-language sentences about the result. Each carries `paths`, the JSON paths in the `/api/simulate` response its numbers come from. No new number is computed; the lead reform uses the existing Shapley split in `decomposition.shapley`.
- `reconciliation`: for states with a Lot Lab results file (PA, NH), the screen and Lab values side by side at published defaults, with the Lab 10th–90th percentile and a reason for each gap. `null` for other states.
- `reproduce`: the `recipe` (the request body), the commit, and the command `python -m src.cli view --recipe stateframe-view.json --out output`, which reruns the same view and prints the same package total.

## `POST /api/simulate`

Body: `state`, optional `reforms`, `overrides`, `parcel_mode`, `resolution`, and `with_decomposition` (default `true`). Besides the engine result, an observed, county-resolution run adds two side readouts. Neither changes a published number.

- `package_split`: the exact Shapley allocation from `decomposition` over all 32 on/off combinations of the five reforms. `rows[].homes` are largest-remainder integers that add up to `rounded_total`; `rows[].standalone` is each reform alone; `residual` is the unrounded Shapley sum minus the package (zero up to floating point). Omitted when `with_decomposition` is `false`.
- `fee_benchmark`: the **$50k Handbook Benchmark Comparison**. `fees` and `package` each give `segment` (published: half of each segment's own fee), `handbook` (half of a uniform $50,000 stack in every segment), and `difference`.

## `GET /api/audit?state=PA` and `POST /api/audit`

The judge audit for one state; `POST` takes the `/api/simulate` body. It returns:

- `uncertainty` and `headline`: the package p10–p90 from the published 250 seeded draws (`config/assumptions.yaml`). Pennsylvania at defaults: 25,769–74,971 around 46,219. The app's headline band reads this route.
- `shapley` and `fee_benchmark`: the same blocks as on `/api/simulate`.
- `allegheny_lot_check` (Pennsylvania only): the 403,843 WPRDC Allegheny parcels' observed lot shares against the imputed 0.89, with Pennsylvania reruns at those shares.
- `erie_lot_check` (Pennsylvania only): the same check on all 112,686 PASDA Erie County parcels (no land-use field, so an upper-side bracket).
- `reconciliation` (Pennsylvania at published defaults only): the parameter differences behind the Screening-to-Lab gap.
- `dataset_usage`: every dataset with its role, `model_input`, `validation`, or `reference`, and known data gaps.
- `verify.commands`: `python scripts/check_numbers.py` and `python -m src.lab.check`.

`POST /api/export` with `format` `json` adds the same object as `judge_audit`; `md` appends it as a Markdown section. The all-states export carries `dataset_usage` only. CSV is unchanged.

For a state's default view (no overrides; every reform on at full weight), `/api/audit`, the export audit, and `POST /api/sensitivity` with `scenario: "combined"` and `draws: 250` are read from the committed `data/sample/published_audit.json` (floats rounded to 4 decimals). The file carries a fingerprint of every model input; if it does not match, the server computes live instead. Any other request is computed live.

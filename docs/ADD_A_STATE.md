# Add a state

The screening engine runs any state from data. You do not edit model code; the only code edits are one-line list entries naming the state (below). `tests/test_add_a_state.py` proves this: it builds a made-up twelfth state from the records below, runs all five reforms and the package, and checks that the eleven published states do not move.

## The records a state needs

| Record | File | What goes in it |
| --- | --- | --- |
| State and county data | `data/sample/fixtures.json` under `states.<CODE>` | Census ACS housing stock, rents, values, income, land area, and Building Permits Survey counts for the state and each county. `python -m src.data.acquire` pulls these from public Census files. Add one line, `(code, fips, name)`, to `STATE_META` in `src/data/acquire.py` and rerun it. |
| Legal starting point | `config/assumptions.yaml` under `states.<CODE>` | `adu_already_legal_share`, `mm_already_legal_share`, and `geography_eligible_share`, each as low / central / high, plus a `legal_note` citing the source. These are the only state-specific judgments. |
| Transit | `data/sample/transit_inventory.json` under `states.<CODE>` | Rail and BRT stations, frequent-bus route miles, and an overlap factor, with a note on the source. |
| Newer permits (optional) | `data/sample/lab/<CODE>.json` | County permit series that replace the fixture's Building Permits Survey counts. Pennsylvania and New Hampshire use this. Without it, the fixture counts are used. |

Every other input (construction costs, fees, parking ratios, hazards, completion ratios) comes from the shared `parameters` block in `config/assumptions.yaml`, so a new state inherits the same published assumptions as the other eleven.

## What is locked on purpose

`src/data/schema.py` accepts exactly the eleven challenge states, so the published fixtures cannot gain or lose a state by accident. To publish a twelfth state, add its code to `CHALLENGE_STATES` and to `TIER1_STATES` or `TIER2_STATES` in that file, then run the full test suite. The test above shows the engine needs nothing else.

## How sure the new state's numbers are

A state built only from Census and permit data is a tier-2 state, like Pennsylvania: it has no observed statewide parcel extract, so its lot screen is imputed. The app tags those inputs as assumed.

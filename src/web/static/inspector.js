/* Live click-any-number provenance and equation lineage inspector.
   Reads existing data-bind, data-derived, and .num provenance badges. */
(function (root) {
  "use strict";

  var active = false;
  var popover = null;
  var lastTrigger = null;
  var context = {};

  function setContext(next) {
    context = next;
    if (typeof document === "undefined" || !document.getElementById) return;
    closePopover();
    var search = document.getElementById("lineage-search");
    if (search && search.value) search.dispatchEvent(new Event("input"));
  }

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function classifyPath(path, derivedFrom, nearTag) {
    if (path === "tier") return "classification";
    if (path === "assumptions.end_year" || path === "baseline_completions_5yr") return "calculated";
    if (/\.results\.\w+\.(central|p10|p50|p90|eligible|feasible|zoning_low|zoning_high)$/.test(path) ||
        /^(derived|mix|components|csv|scenarios|coverage)\.|\.flip_share$|^monte_carlo\.\w+\.p\d+$/.test(path)) return "calculated";
    if (/^(by_name\.|anchors\.|parameters\.|completion_ratios\.|draws$|seed$|close_call_flip_share$|assumptions\.|monte_carlo\.\w+\.(seed|draws)$)/.test(path || derivedFrom)) return "assumed";
    if (/\.(core_fee|lab_fee|core_cap_rate|core_rent_ratio)$/.test(path)) return "assumed";
    if (nearTag === "observed" || nearTag === "assumed" || nearTag === "calculated") {
      return nearTag;
    }
    var p = String(path || derivedFrom || "");
    if (!p) return "calculated";
    if (/acs_moe|coverage\.|housing_units|permit_vintage/.test(p)) {
      return "observed";
    }
    return "calculated";
  }

  function number(value) {
    return value.toLocaleString("en-US", { maximumFractionDigits: 2 });
  }

  function settings(values) {
    return Object.keys(values || {}).map(function (key) { return key + "=" + values[key]; }).join(", ");
  }

  function screeningOrigin(path) {
    var doc = context.result;
    var meta = doc.meta;
    var permitFile = meta.permit_source.replace(/\\/g, "/").replace(/^.*\/data\/sample\//, "data/sample/");
    var source = doc.state + " · " + meta.permit_vintage + " (" + permitFile + " via src/model/permits.py)";
    var code = "src/model/engine.py";
    var inputs = context.inputs;
    var assumption = "config/assumptions.yaml";
    var lot = doc.lot_feasible_tag === "assumed" ? "imputed lot share " + number(doc.lot_feasible_share * 100) + "%" : doc.lot_feasible_note;
    if (path === "tier" || path === "completeness") {
      return { code: "src/data/adapters.py", data: "data/sample/fixtures.json · " + doc.state,
        assumption: "Coverage of survey, permit and parcel data.",
        formula: path === "tier" ? "Tier 1 for TIER1_STATES in src/data/schema.py; Tier 2 otherwise." :
          "completeness_score weights: ACS 35%, state BPS 20%, county reporting 15%, parcel evidence 20%, lot bins 10%." };
    }
    if (path === "lot_feasible_share") {
      return { code: code + " · lot_feasibility", data: "data/sample/fixtures.json", assumption: assumption,
        formula: doc.lot_feasible_tag === "assumed" ? "No parcel bins used: imputed_lot_feasible_share = " + number(doc.lot_feasible_share) : lot };
    }
    if (path === "walkshed_sqmi") {
      return { code: "src/model/equations.py · walkshed_sqmi", data: "data/sample/transit_inventory.json",
        assumption: assumption + " · station scale and buffers", formula: "(Station circles + bus corridor area) × (1 − overlap)." };
    }
    if (/^parameters\./.test(path)) {
      return { code: "src/model/assumptions.py", data: assumption, assumption: path.split(".")[1],
        formula: "Published central input unless replaced by a slider or preset." };
    }
    if (/^monte_carlo\./.test(path)) {
      return { code: "src/model/sensitivity.py · monte_carlo", data: source + "; data/sample/fixtures.json",
        assumption: assumption + " · seeded triangular draws; overrides set the mode.",
        formula: "Sort five-year outcomes and select index round(percentile × (draws − 1)). Seed and draw count are run settings." };
    }
    var county = /^counties\.(\d+)\.(\w+)(\.lift_pct)?$/.exec(path);
    var scenario = /^scenarios\.(\w+)\.(\w+)/.exec(path);
    var sid = county ? county[2] : scenario ? scenario[1] : "baseline";
    if (sid === "baseline_completions") sid = "baseline";
    var field = scenario ? scenario[2] : sid === "baseline" ? "completions_5yr" : "incremental_completions";
    if (county && /^(housing_units|median_value)$/.test(sid)) {
      var record = doc.counties.find(function (row) { return row.fips === county[1]; });
      var imputed = sid === "median_value" && record.value_imputed;
      return { code: code + " · simulate_state", data: "ACS · data/sample/fixtures.json · " + county[1],
        assumption: imputed ? "Imputed county value" : "Observed county input", formula: "Read " + sid + " from the county record; no scenario adjustment." };
    }
    var component = path.indexOf("components.combined_") === 0;
    if (component) sid = "combined";
    var baseline = sid === "baseline";
    var permits = field.indexOf("permits") !== -1;
    var formula;
    if (baseline) {
      code += " · _baseline";
      assumption += " · permit_growth_rate=" + inputs.permit_growth_rate;
      if (!permits) assumption += "; completion ratios (1 / 2–4 / 5+ units) " +
        [inputs.completion_ratio_sf, inputs.completion_ratio_small, inputs.completion_ratio_mf].join(" / ");
      formula = "Annual permits by segment × five-year growth factor (5 at zero trend)" + (permits ? "." : " × segment completion ratio.");
      if (/^incremental_|^annualized_increment$|^lift_pct$/.test(field)) formula = "Baseline minus itself = 0.";
    } else {
      source += "; ACS and cost inputs: data/sample/fixtures.json";
      code += " · evaluate_county";
      if (sid === "combined") {
        code += " → _combined_row";
        var mix = Object.keys(context.reforms).map(function (key) {
          var item = context.reforms[key];
          return key + " " + (item.on ? number(100 * item.weight) : 0) + "%";
        });
        assumption += " · " + lot + "; absorption_ratio=" + inputs.absorption_ratio + "; " + mix.join(", ");
        formula = "ADUs on remaining hosts + capped middle and TOD + non-overlapping parking + pipeline fees. Keep the higher-completion county plan with or without TOD.";
        if (component) formula += " Report only " + path.split("_").pop() + " within the package.";
      } else if (sid === "fees") {
        code += " · pipeline_increment / segment_fee_savings";
        assumption += " · fee_reduction_fraction=" + inputs.fee_reduction_fraction + " (default: half each segment’s own fee); supply_elasticity=" + inputs.supply_elasticity;
        var shock = doc.scenarios.fees.trace.find(function (step) { return step.title === "Challenge fee shock"; });
        if (shock) assumption += ". " + shock.substitution + " dollars per unit.";
        formula = "Baseline permits × elasticity × (segment fee × cut / non-land cost) × responsive window share" +
          (permits ? "." : " × segment completion ratio.") + " Fees: sf_fee_per_unit, mm_fee_per_unit, tod_fee_per_unit.";
      } else {
        assumption += " · " + ({ adu: lot, missing_middle: "conversion and teardown hazards, absorption cap",
          parking: "market parking, space costs and supply elasticity", tod: "station buffers, density and absorption cap" })[sid];
        formula = ({
          adu: "Eligible hosts × feasibility × adoption in the active window, subject to the stock ceiling.",
          missing_middle: "Feasible conversions and rebuilds × adoption in the active window, capped by absorption.",
          tod: "Walkshed redevelopment × feasible yield × adoption in the active window, capped by absorption.",
          parking: "Pipeline permits × (elasticity response to savings + space yield) × response window."
        })[sid];
        if (!permits) formula += " Apply completion ratios and net out any removals.";
      }
      if (field === "permits_5yr" || field === "completions_5yr" || field === "annualized_level") formula += " Add to baseline.";
      if (field === "lift_pct") formula += " Lift = 100 × net completions / baseline completions.";
      if (/^(capacity_completions|uncapped_potential)$/.test(field)) formula += " Report potential before ceilings.";
      if (field === "absorption_cap") formula = "Sum merchant ceilings only where the absorption cap binds.";
    }
    if (/^annualized_/.test(field)) formula += " Divide by five.";
    if (county) {
      formula += " Allocate by largest remainder to match the rounded state total.";
      if (county[3]) formula += " Lift = 100 × county increment / county baseline (0 for zero baseline).";
    } else if (field === "trace") {
      var step = doc.scenarios[sid].trace[Number(path.split(".")[3])];
      formula = step.equation + " · " + step.substitution;
    } else if (field !== "absorption_cap") {
      formula = "Aggregate across " + doc.counties.length + " counties before rounding. " + formula;
    }
    return { code: code, data: source, assumption: assumption, formula: formula };
  }

  function labOrigin(path) {
    var locked = context.locked;
    var quantile = /\.(p10|p50|p90)$/.exec(path);
    var match = /\.results\.(\w+)\.(\w+)/.exec(path);
    var sid = match && match[1];
    var field = match && match[2];
    var published = "data/sample/lab/results_" + locked.state + ".json";
    var source = "data/sample/lab/" + locked.state + ".json (ACS, BPS 2023-2025 and local rules)";
    var assumption = "config/lab/assumptions.yaml · config/lab/scenarios.yaml";
    var code = "src/lab/engine.py · evaluate_county → evaluate_state";
    var mix = path.indexOf("mix.") === 0;
    var live = context.result !== locked;
    if (/\.flip_share$|^close_call_flip_share$|^statewide\.what_would_change/.test(path)) {
      return { code: "src/lab/uncertainty.py · compare_pair / switching_value", data: published,
        assumption: assumption + " · close_call_flip_share sets the reversal threshold.",
        formula: /switches/.test(path) ? "Vary one input within its band until the two leading reforms tie." :
          "Reversal share = draws reversing the central ranking / total draws. Compare with the published threshold." };
    }
    if (/(^|\.)coverage\./.test(path)) {
      return { code: code, data: source, assumption: "Host counts weight local evidence.",
        formula: "Hosts with a known local rule / all hosts." };
    }
    if (quantile || /^(draws|seed)$/.test(path)) {
      var drivers = sid && context.drivers(sid).slice(0, 2).map(function (d) { return d.label; });
      return { code: "src/lab/uncertainty.py · run_envelope → summarize", data: published + "; " + source,
        assumption: assumption + " · " + number(locked.draws) + " triangular draws, seed " + locked.seed +
          (live ? ". Reference at defaults, not recomputed." : ". Published settings.") +
          (drivers && drivers.length ? " Largest statewide one-at-a-time swings: " + drivers.join("; ") + "." : ""),
        formula: quantile ? "Sort " + (path.indexOf("statewide.") === 0 ? "state totals" : "county outcomes") +
          " per draw; interpolate at " + quantile[1].slice(1) + "% × (draws − 1). Not a forecast probability." : "Published simulation setting, not an outcome." };
    }
    if (/^derived\.swing\.|^statewide\.one_at_a_time\./.test(path)) {
      return { code: "src/lab/uncertainty.py · one_at_a_time", data: published + " · statewide.one_at_a_time",
        assumption: assumption + " · hold other inputs at defaults.", formula: "Run at each end of the named input band. Swing = |high result − low result|." };
    }
    source += "; " + (mix ? "POST /api/lab/mix" : live ? "POST /api/lab/recompute" : published);
    if (live || mix) assumption += "; " + (settings(context.overrides) || "published inputs");
    if (sid === "package" || sid === "fees" || (mix && context.ids.indexOf("fees") !== -1)) assumption += "; 50% cut on $50,000 per unit.";
    var formula = "One best option per lot. Sum changes from current law: host_delta + pipeline_delta.";
    if (sid === "baseline") formula = "Pipeline baseline + pipeline adjustment + current-law host adjustment.";
    if (field === "funnel") {
      code = "src/lab/engine.py · resolve_hosts / _stages";
      formula = "Fits → pays → starts → finishes × homes per lot × completion = delivered. Gross is with reform; subtract baseline gross for changes. Other channels are the pipeline.";
    } else if (field === "central" && !mix) {
      var row = getValue(context.result, path.slice(0, -8));
      if (row && sid !== "baseline") formula += " Components: " + number(row.host_delta) + " + " + number(row.pipeline_delta) + " (rounded separately).";
      formula += live ? " Current settings, not the draw median." : " Central inputs, not the draw median.";
    } else if (field === "eligible" || field === "feasible" || field === "host_delta") {
      formula = "Change from current law in " + ({ eligible: "fitting capacity", feasible: "viable capacity weighted by feasibility", host_delta: "homes delivered on competing host lots" })[field] + ".";
    } else if (/\.zoning_(low|high)$|\.acs_moe$/.test(path)) {
      code = "src/lab/uncertainty.py · zoning_bounds / run_moe";
      formula = field === "acs_moe" ? "Root sum of squared half-differences when each ACS input moves by ± its survey margin of error." :
        "Lower / upper outcome from the low and high local-rule priors, not draw percentiles.";
    } else if (/^derived\.lift\./.test(path)) {
      formula = "100 × extra homes / baseline completions.";
    } else if (/\.package_decomposition\.|\.sum_of_separate$|\.interaction$/.test(path)) {
      code = "src/lab/engine.py · package_decomposition";
      formula = "Resolve competing legal options, then apply fees and parking in order. Interaction = joint result − sum of separate reforms.";
    }
    if (mix) { code = "src/lab/explain.py · evaluate_mix"; assumption += " Joint mix: " + context.ids.join(", "); }
    return { code: code, data: source, assumption: assumption, formula: formula };
  }

  function describeOrigin(path, derived, isLab) {
    var p = String(path || "");
    if (p.indexOf("csv.counties.") === 0) {
      return { code: "src/web/static/lab.js · buildCountyCsv", data: context.locked.state + " · counties by FIPS, current standalone results",
        assumption: "config/lab/assumptions.yaml · " + (settings(context.overrides) || "published inputs"),
        formula: context.ids.length ? "Sum " + context.ids.join(", ") + " separately. Lots may overlap; not the joint mix." : "No reforms selected: zero increment." };
    }
    if (p.indexOf("case.fields.") === 0 && context.caseStudy) {
      var field = context.caseStudy.fields[Number(p.split(".")[2])];
      return { code: "src/model/case_study.py", data: field.source, formula: field.plain };
    }
    if (context.result && !isLab && /^(scenarios\.|baseline_completions_5yr|components\.combined_|counties\.|parameters\.|lot_feasible_share|walkshed_sqmi|monte_carlo\.|tier$|completeness$)/.test(p)) return screeningOrigin(p);
    if (p === "statewide.results.baseline.host_adjustment" && context.comparison) {
      return { code: "src/lab/engine.py · evaluate_county", data: "data/sample/lab/results_" + context.comparison.state + ".json",
        assumption: "config/lab/assumptions.yaml · current law", formula: "Sum baseline host deliveries across counties, separate from the permit pipeline." };
    }
    if (context.locked && /^(mix\.|derived\.(lift|swing)\.|draws$|seed$|statewide\.|counties\.\d+\.|coverage\.|close_call_flip_share$)/.test(p)) return labOrigin(p);
    if (p === "assumptions.end_year") {
      return { code: "src/web/static/lab.js · endYearText", data: "config/lab/assumptions.yaml",
        assumption: "Five-year horizon", formula: "Start year + horizon years − 1 (inclusive)." };
    }
    if (derived) {
      return {
        code: "src/web/static/lab.js", data: derived,
        assumption: "config/lab/assumptions.yaml",
        formula: { "county-lift": "100 × selected increment / county baseline.", "kept-runs": "Round 5 × (1 − flip share), minimum one.",
          "uncertainty-span": "High minus low, or twice the ACS margin of error.", override: "Slider value replaces the published central input." }[derived.split(" ")[0]]
      };
    }
    if (p.indexOf("by_name.") === 0 || p.indexOf("anchors.") === 0) {
      return {
        code: "config/lab/assumptions.yaml",
        data: "Published assumption band with documented literature & statutory rationale.",
        assumption: p, formula: "Read the named input at the indicated point in its band."
      };
    }
    if (p.indexOf("completion_ratios.") === 0) {
      return {
        code: "config/assumptions.yaml",
        data: "Published permit-to-completion ratio shared across models.",
        assumption: p, formula: "Permits × segment completion ratio = expected completions."
      };
    }
    if (p.indexOf("display_numbers.") === 0) {
      var key = p.split(".")[2];
      var record = context.comparison && context.comparison.provenance && context.comparison.provenance[key];
      return {
        code: "src/adu_fee_note.py (comparison)",
        data: record ? record.source : "Lab / Screening comparison",
        assumption: "Published defaults, not live overrides. config/assumptions.yaml and config/lab/assumptions.yaml.",
        formula: {
          lab_package: "Sum county changes in host and pipeline deliveries, competing for lots.",
          core_package: "Sum county packages after overlap and caps (_combined_row).",
          lab_baseline: "Pipeline baseline + current-law pipeline and host adjustments.",
          core_baseline: "Sum county annual BPS 2023-2025 permits × five years × completion ratios (_baseline).",
          lab_adu: "ADU host and pipeline deliveries minus current law.",
          core_adu: "Eligible hosts × feasibility × adoption, capped and adjusted for completion.",
          close_share: "Absolute remaining ADU gap after lag changes / Screening ADUs."
        }[key] || (/^after_/.test(key) ? "Re-run Lab ADUs with cumulative substitutions: fee, then yield, then lags, stopping at this step." : "Read the named published input.")
      };
    }
    if (p.indexOf("crossval_tier1.") === 0) {
      return {
        code: "src/model/crossval.py",
        data: "data/sample/fixtures.json · CT, WI, UT, HI", assumption: "config/assumptions.yaml · compare parcel inputs to imputation.",
        formula: "Run with and without parcel data. Band width = p90 − p10; percentage error = 100 × (alternative − full) / full."
      };
    }
    if (p.indexOf("package_split.") === 0) {
      return {
        code: "src/model/engine.py · package_decomposition → src/model/audit.py · shapley_split",
        data: "POST /api/simulate · package_split",
        assumption: "config/assumptions.yaml · same inputs as the headline run",
        formula: "Average marginal contribution of each reform over all 32 on/off combinations; integers by largest remainder so they add to the rounded package."
      };
    }
    if (p.indexOf("fee_benchmark.") === 0) {
      return {
        code: "src/model/engine.py · simulate_state(fee_basis=\"handbook\") via src/model/audit.py · fee_benchmark",
        data: "POST /api/simulate · fee_benchmark",
        assumption: "config/assumptions.yaml · fee_challenge_baseline ($50,000) × fee_reduction_fraction in every segment; side check only",
        formula: "Baseline permits × elasticity × (uniform stack × cut / non-land cost). The published headline halves segment fees instead."
      };
    }
    return {
      code: "No specific equation linked",
      data: "Detailed lineage is not available for this field."
    };
  }

  // County paths use stable FIPS, never the position in a sorted table.
  function getValue(doc, path) {
    return path.split(".").reduce(function (node, key) {
      if (Array.isArray(node) && /^\d{5}$/.test(key)) return node.find(function (row) { return row.fips === key; });
      return node && node[key];
    }, doc);
  }

  function csvValue(path, value) {
    if (typeof value !== "number" || !/^scenarios\.\w+\.\w+$/.test(path)) return "";
    var digits = /\.lift_pct$/.test(path) ? 2 : 1;
    // Python round uses ties-to-even. Exact binary half steps at d decimals are odd multiples of 1/2^(d+1).
    var scaled = value * Math.pow(2, digits + 1);
    var text = value.toFixed(digits);
    if (Math.abs(scaled % 2) === 1 && Number(text.slice(-1)) % 2 === 1) {
      text = (Number(text) - Math.sign(value) / Math.pow(10, digits)).toFixed(digits);
    }
    return text;
  }

  function exportFields() {
    var doc = context.result;
    var rows = [];
    if (!doc) return rows;
    function add(path, value, name, alias) {
      if (typeof value !== "number") return;
      var csv = context.locked ? (Math.round(value * 10) / 10).toFixed(1) : csvValue(path, value);
      rows.push({ path: path, value: value, csv: csv, label: [doc.state, name, path, alias, value, csv, Math.round(value)].join(" ") });
    }
    if (!context.locked) {
      Object.keys(doc.scenarios).forEach(function (sid) {
        var row = doc.scenarios[sid];
        Object.keys(row).forEach(function (key) {
          if (key === "binding_amount" || key === "annualized_permits" || (key === "absorption_cap" && !row.absorption_cap_binding)) return;
          add("scenarios." + sid + "." + key, row[key], row.label);
        });
      });
      add("tier", doc.tier);
      add("completeness", doc.completeness);
      add("baseline_completions_5yr", doc.baseline_completions_5yr);
      doc.counties.forEach(function (county) {
        ["baseline_completions", "adu", "missing_middle", "tod", "parking", "fees", "combined", "housing_units", "median_value"].forEach(function (key) {
          add("counties." + county.fips + "." + key, county[key], county.name);
        });
      });
    } else {
      add("seed", context.locked.seed);
      function labRows(root, area) {
        Object.keys(area.results).forEach(function (sid) {
          var row = area.results[sid];
          ["central", "p10", "p50", "p90", "eligible", "feasible", "zoning_low", "zoning_high", "acs_moe"].forEach(function (key) {
            add(root + ".results." + sid + "." + key, row[key], area.name, /^p/.test(key) ? "envelope_" + key : "");
          });
        });
      }
      labRows("statewide", doc.statewide);
      doc.counties.forEach(function (county) {
        labRows("counties." + county.fips, county);
        if (context.ids.length === 1 || context.ids.length === 4) return;
        var keys = context.ids.length ? ["central", "eligible", "feasible"] : ["central"];
        keys.forEach(function (key) {
          var sum = context.ids.reduce(function (total, id) { return total + county.results[id][key]; }, 0);
          add("csv.counties." + county.fips + "." + (context.ids.length ? "selection" : "none") + "." + key,
            sum, county.name, key === "central" ? "" : key + "_sum_of_reforms");
        });
      });
    }
    return rows;
  }

  function lookupFields(query) {
    var terms = query.toLowerCase().replace(/[,+]/g, "").trim().split(/\s+/);
    if (!terms[0]) return [];
    return exportFields().filter(function (row) {
      var label = row.label.toLowerCase();
      return terms.every(function (term) { return label.indexOf(term) !== -1; });
    });
  }

  function mountLookup(bar) {
    var lookup = document.createElement("span");
    lookup.id = "lineage-lookup";
    lookup.hidden = true;
    lookup.innerHTML = ' <label>Look up a result or export (current run) <input id="lineage-search" type="search" placeholder="Value, scenario or FIPS"></label> <span aria-live="polite"></span>';
    bar.appendChild(lookup);
    var search = lookup.querySelector("input");
    var matches = lookup.querySelector("span");
    search.addEventListener("input", function () {
      matches.textContent = "";
      if (!search.value.trim()) return;
      var found = lookupFields(search.value);
      if (!found.length) matches.textContent = "No match. Check state and settings.";
      found.slice(0, 6).forEach(function (row) {
        var button = document.createElement("button");
        button.type = "button";
        button.setAttribute("data-bind", row.path);
        var displayed = number(Number(row.csv || row.value));
        button.style.color = "inherit";
        button.style.overflowWrap = "anywhere";
        button.setAttribute("data-value", displayed);
        button.textContent = row.path + ": " + displayed;
        matches.appendChild(button);
      });
      if (found.length > 6) matches.appendChild(document.createTextNode("More matches: add a column or FIPS."));
    });
  }

  function ensurePopover() {
    if (popover) return popover;
    popover = document.createElement("aside");
    popover.id = "lineage-popover";
    popover.className = "lineage-popover no-print";
    popover.setAttribute("role", "dialog");
    popover.setAttribute("aria-modal", "false");
    popover.setAttribute("aria-label", "Number provenance and equation lineage");
    popover.hidden = true;
    document.body.appendChild(popover);
    return popover;
  }

  function closePopover() {
    if (!popover || popover.hidden) return;
    popover.hidden = true;
    if (lastTrigger && typeof lastTrigger.focus === "function") {
      try {
        lastTrigger.focus({ preventScroll: true });
      } catch (_err) {
        lastTrigger.focus();
      }
    }
    lastTrigger = null;
  }

  function findBoundTarget(node) {
    if (!node || !node.closest) return null;
    return node.closest("[data-bind], [data-derived], .num");
  }

  function extractNearTag(target) {
    var abbr = target.querySelector && target.querySelector(".tag");
    if (!abbr && target.nextElementSibling && target.nextElementSibling.classList && target.nextElementSibling.classList.contains("tag")) {
      abbr = target.nextElementSibling;
    }
    if (!abbr && target.parentElement) {
      abbr = target.parentElement.querySelector(".tag");
    }
    if (!abbr) return "";
    var txt = String(abbr.textContent || "").trim().toLowerCase();
    return (txt === "observed" || txt === "assumed" || txt === "calculated") ? txt : "";
  }

  function cleanDisplayValue(target) {
    var clone = target.cloneNode(true);
    var tags = clone.querySelectorAll ? clone.querySelectorAll(".tag") : [];
    Array.prototype.forEach.call(tags, function (t) {
      if (t.parentNode) t.parentNode.removeChild(t);
    });
    return String(clone.textContent || "").replace(/\s+/g, " ").trim();
  }

  function showLineage(target, event) {
    var box = ensurePopover();
    var isLab = !!context.locked;
    var path = target.getAttribute("data-bind") || "";
    var derived = target.getAttribute("data-derived") || "";
    var derivedFrom = target.getAttribute("data-from") || "";
    var nearTag = extractNearTag(target);
    if (!isLab && /^counties\.\d+\.(housing_units|median_value)$/.test(path)) {
      nearTag = getValue(context.result, path.replace(/\.(\w+)$/, ".provenance.$1"));
    }
    var tag = classifyPath(path, derivedFrom, nearTag);
    var valueText = target.getAttribute("data-value") || cleanDisplayValue(target) || "—";
    var origin = describeOrigin(path, derived ? (derived + (derivedFrom ? " ← " + derivedFrom : "")) : "", isLab);
    var raw = getValue(context.result, path);
    var csv = !isLab && csvValue(path, raw);
    var jumpLabel = isLab ? "Open county Why drawer" : "Open Show the math";

    box.innerHTML =
      '<div class="lineage-head">' +
        '<strong>Number lineage</strong> ' +
        '<abbr class="tag ' + esc(tag) + '">' + esc(tag) + "</abbr>" +
      "</div>" +
      '<p class="lineage-val">' + esc(valueText) + "</p>" +
      (path ? '<p class="lineage-meta"><span>Binding path:</span> <code>' + esc(path) + "</code></p>" : "") +
      (csv ? '<p class="lineage-meta"><span>CSV (' + esc(context.result.state) + '):</span> ' +
        esc(number(Number(csv))) + " · src/export/report.py</p>" : "") +
      (derived ? '<p class="lineage-meta"><span>Derived rule:</span> <code>' + esc(derived + (derivedFrom ? " (" + derivedFrom + ")" : "")) + "</code></p>" : "") +
      '<p class="lineage-meta"><span>Engine module:</span> <code>' + esc(origin.code) + "</code></p>" +
      '<p class="lineage-meta"><span>Source:</span> ' + esc(origin.data) + "</p>" +
      (origin.assumption ? '<p class="lineage-meta"><span>Assumptions:</span> ' + esc(origin.assumption) + "</p>" : "") +
      (origin.formula ? '<p class="lineage-meta"><span>Formula:</span> ' + esc(origin.formula) + "</p>" : "") +
      '<div class="lineage-actions">' +
        '<button type="button" class="btn pri lineage-jump">' + esc(jumpLabel) + "</button>" +
        '<button type="button" class="lineage-close">Close (Esc)</button>' +
      "</div>";

    box.hidden = false;
    lastTrigger = target;

    var minTop = 16;
    var suiteBar = document.querySelector(".suite-bar");
    if (suiteBar && typeof suiteBar.getBoundingClientRect === "function") {
      var sbRect = suiteBar.getBoundingClientRect();
      if (sbRect.height > 4 && sbRect.bottom > 0) minTop = Math.max(minTop, Math.ceil(sbRect.bottom) + 10);
    }
    var miniBar = document.getElementById("mini-total");
    if (miniBar && !miniBar.hidden && typeof miniBar.getBoundingClientRect === "function") {
      var barRect = miniBar.getBoundingClientRect();
      if (barRect.height > 4) minTop = Math.max(minTop, Math.ceil(barRect.bottom) + 12);
    }
    var rect = target.getBoundingClientRect ? target.getBoundingClientRect() : { left: 24, bottom: 80 };
    box.style.maxHeight = Math.max(1, window.innerHeight - minTop - 12) + "px";
    box.style.overflowY = "auto";
    box.scrollTop = 0;
    var top = Math.max(minTop, Math.min(window.innerHeight - box.offsetHeight - 12, rect.bottom + 8));
    var left = Math.max(16, Math.min(window.innerWidth - box.offsetWidth - 16, rect.left));
    box.style.top = top + "px";
    box.style.left = left + "px";

    var jumpBtn = box.querySelector(".lineage-jump");
    if (jumpBtn) {
      jumpBtn.addEventListener("click", function () {
        closePopover();
        if (isLab) {
          var whyToggle = document.getElementById("why-toggle");
          var whyDrawer = document.getElementById("why");
          if (whyToggle && whyDrawer && whyDrawer.hidden) whyToggle.click();
          if (whyDrawer && whyDrawer.scrollIntoView) whyDrawer.scrollIntoView({ behavior: "smooth", block: "nearest" });
        } else {
          var mathTab = document.getElementById("tab-math");
          var mathPanel = document.getElementById("panel-math");
          if (mathTab) mathTab.click();
          if (mathPanel && mathPanel.scrollIntoView) mathPanel.scrollIntoView({ behavior: "smooth", block: "start" });
        }
      });
    }
    var closeBtn = box.querySelector(".lineage-close");
    if (closeBtn) {
      closeBtn.addEventListener("click", closePopover);
      try {
        closeBtn.focus({ preventScroll: true });
      } catch (_err) {
        closeBtn.focus();
      }
    }
    if (event) {
      event.preventDefault();
      event.stopPropagation();
    }
  }

  function setInspectMode(next) {
    active = !!next;
    if (document.body && document.body.classList) {
      document.body.classList.toggle("inspect-on", active);
    }
    var btn = document.getElementById("inspect-toggle");
    var lookup = document.getElementById("lineage-lookup");
    if (lookup) lookup.hidden = !active;
    if (btn) {
      btn.setAttribute("aria-pressed", active ? "true" : "false");
      btn.textContent = active ? "Inspect numbers: On (click any figure)" : "Inspect numbers: Off";
    }
    if (!active) closePopover();
  }

  function mountToggle() {
    if (!document || !document.querySelector) return;
    var bar = document.querySelector(".legend-bar");
    if (!bar || document.getElementById("inspect-toggle")) return;
    var btn = document.createElement("button");
    btn.type = "button";
    btn.id = "inspect-toggle";
    btn.className = "inspect-toggle";
    btn.setAttribute("aria-pressed", "false");
    btn.textContent = "Inspect numbers: Off";
    btn.addEventListener("click", function () {
      setInspectMode(!active);
    });
    bar.appendChild(document.createTextNode(" · "));
    bar.appendChild(btn);
    mountLookup(bar);
  }

  if (typeof document !== "undefined" && document.addEventListener) {
    mountToggle();
    document.addEventListener("click", function (event) {
      if (popover && !popover.hidden && popover.contains && popover.contains(event.target)) {
        return;
      }
      var target = findBoundTarget(event.target);
      if (target && (active || event.altKey)) {
        showLineage(target, event);
        return;
      }
      if (popover && !popover.hidden) {
        closePopover();
      }
    }, true);

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && popover && !popover.hidden) {
        event.preventDefault();
        closePopover();
      }
    });
  }

  root.StateframeInspector = {
    classifyPath: classifyPath,
    describeOrigin: describeOrigin,
    setContext: setContext,
    lookupFields: lookupFields,
    setInspectMode: setInspectMode,
    isActive: function () { return active; }
  };
})(typeof window !== "undefined" ? window : globalThis);

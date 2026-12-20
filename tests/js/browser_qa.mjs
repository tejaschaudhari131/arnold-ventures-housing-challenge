import { readFileSync } from "node:fs";
import { createContext, runInContext } from "node:vm";
import assert from "node:assert/strict";

function extractFunctions(source, names) {
  let out = "";
  for (const name of names) {
    const start = source.indexOf("function " + name + "(");
    if (start < 0) throw new Error("missing " + name);
    let i = source.indexOf("{", start);
    let depth = 0;
    for (; i < source.length; i++) {
      if (source[i] === "{") depth += 1;
      else if (source[i] === "}") {
        depth -= 1;
        if (depth === 0) {
          out += source.slice(start, i + 1) + "\n";
          break;
        }
      }
    }
  }
  return out;
}

function loadPage(script, search, fetch = () => Promise.reject(new Error("offline"))) {
  const location = new URL("http://127.0.0.1/" + search);
  const elements = new Map();
  function el() {
    const node = {
      hidden: true,
      textContent: "",
      innerHTML: "",
      value: "PA",
      className: "",
      style: {},
      dataset: {},
      classList: { toggle() {}, add() {}, remove() {} },
      setAttribute() {},
      removeAttribute() {},
      getAttribute() { return null; },
      addEventListener(type, handler) { this[type] = handler; },
      removeEventListener() {},
      appendChild() {},
      querySelectorAll() { return []; },
      querySelector() { return null; },
      focus() {},
      click() {},
      scrollIntoView() {},
    };
    return node;
  }
  const document = {
    getElementById(id) {
      if (!elements.has(id)) elements.set(id, el());
      return elements.get(id);
    },
    querySelectorAll() { return []; },
    querySelector() { return el(); },
    addEventListener() {},
    createElement() { return el(); },
    createTextNode(text) { return { textContent: String(text) }; },
    body: el(),
  };
  const sandbox = {
    window: {},
    StateframeInspector: { setContext() {} },
    document,
    location,
    history: { replaceState(_state, _title, next) { location.href = new URL(next, location); } },
    fetch,
    localStorage: { getItem() { return "1"; }, setItem() {} },
    URLSearchParams,
    Array,
    Set,
    Object,
    Number,
    Math,
    Promise,
    performance: { now() { return 0; } },
    requestAnimationFrame() {},
    console,
    setTimeout,
    clearTimeout,
    isFinite,
  };
  sandbox.window = sandbox;
  sandbox.globalThis = sandbox;
  sandbox.window.matchMedia = () => ({ matches: true });
  createContext(sandbox);
  for (const name of script === "brief" ? ["fmt", "frame", script] : [script]) {
    const source = readFileSync(new URL(`../../src/web/static/${name}.js`, import.meta.url), "utf8");
    runInContext(source, sandbox);
  }
  return sandbox;
}

function loadLab(search) {
  return loadPage("lab", search).StateframeLab;
}

const settle = () => new Promise(resolve => setImmediate(resolve));
const json = data => ({ ok: true, headers: { get: () => "application/json" }, json: async () => data });
const requests = [];
let releaseNH;
const studio = loadPage("app", "?st=ZZ&depth=audit&scenario=tod&on=mm,tod&weights=tod:0.5&ov=cost:7,other:2#main",
  async (url, options) => {
    if (url === "/api/states") return json({ states: [{ code: "PA" }, { code: "NH" }, { code: "CT" }] });
    if (url === "/api/assumptions?state=NH") await new Promise(resolve => { releaseNH = resolve; });
    if (url.startsWith("/api/assumptions")) return json({ completion_ratios: {}, parameters: [{ name: "cost", low: 0, high: 10, central: 5 }] });
    if (url === "/api/simulate") {
      requests.push(JSON.parse(options.body));
      return new Promise(() => {});
    }
    return json({});
  });
await settle();
assert.match(studio.document.getElementById("state-notice").textContent, /ZZ.*PA.*Valid states: PA, NH, CT/);
assert.equal(studio.location.searchParams.get("st"), "PA");
assert.equal(studio.location.hash, "#main");
assert.equal(studio.location.searchParams.get("scenario"), "tod");
assert.equal(studio.location.searchParams.get("depth"), "audit");
assert.equal(studio.location.searchParams.get("on"), "mm,tod");
assert.deepEqual(requests[0].reforms.tod, { on: true, weight: 0.5 });
assert.deepEqual(requests[0].overrides, { cost: 7 });
const picker = studio.document.getElementById("studio-state-select");
picker.value = "NH";
picker.change();
picker.value = "CT";
picker.change();
await settle();
releaseNH();
await settle();
assert.deepEqual(requests.map(r => r.state), ["PA", "CT"]);
assert.equal(studio.location.searchParams.get("st"), "CT");
assert.equal(studio.location.searchParams.has("ov"), false);

for (const [st, invalid, fallback] of [["PA", "99999", "42003"], ["NH", "42003", "33001"]]) {
  const data = JSON.parse(readFileSync(new URL(`../../data/sample/lab/results_${st}.json`, import.meta.url)));
  const lab = loadPage("lab", `?st=${st}&county=${invalid}&view=chart&depth=markup&on=none&metric=lift`,
    async url => json(url.startsWith("/api/lab/results") ? data : { parameters: [], counties: [] }));
  await settle();
  assert.equal(lab.location.searchParams.has("county"), false);
  assert.match(lab.document.getElementById("state-notice").textContent, new RegExp(`Unknown county ${invalid}`));
  assert.equal(lab.StateframeLab.whyRequest().county, fallback);
  assert.equal(lab.location.searchParams.get("metric"), "lift");
  assert.equal(lab.location.searchParams.get("depth"), "markup");
  assert.equal(lab.location.searchParams.get("on"), "none");
  const county = lab.document.getElementById("county-select");
  county.value = data.counties[2].fips;
  county.change();
  assert.equal(lab.location.searchParams.get("county"), county.value);
  assert.equal(lab.document.getElementById("state-notice").hidden, true);
}

const note = loadPage("brief", "?st=ZZ&on=none#answer", () => new Promise(() => {}));
assert.match(note.document.getElementById("state-notice").textContent, /ZZ.*Valid states:/);
assert.equal(note.location.search, "?st=PA&model=county&on=none");
assert.equal(note.location.hash, "#answer");

const unavailable = { ok: false, status: 503, json: async () => ({ error: "Temporarily unavailable" }) };
const catalog = { window_start: "2027-01-01", horizon_years: 5, parameters: [{ name: "cost" }] };
const estimated = (state, value) => ({
  state, scenarios: { combined: { incremental_completions: value } },
  counties: [{ name: `${state} County`, baseline_completions: 50, combined: value }],
});
const insights = state => ({ state, affordability_screen: {
  prototypes: [{ label: "ADU", metrics: { breakeven_rent_before: 500, breakeven_rent_after: 450 } }],
} });
const band = { monte_carlo: { p10: 6, p90: 12 }, tornado: { parameters: [{ label: "Cost", low: 6, high: 12 }] } };
function brief(search, respond) {
  const page = loadPage("brief", search, async (url, options) => {
    const body = options.body && JSON.parse(options.body);
    const response = respond(url, body);
    if (response) return response;
    if (url === "/api/lab/assumptions") return json(catalog);
    if (url === "/api/insights") return json(insights(body.state));
    throw new Error("Unexpected request: " + url);
  });
  return id => page.document.getElementById(id);
}

for (const [query, path, message] of [
  ["?st=CT&on=adu", "/api/simulate", /housing estimate/],
  ["?st=NH&on=adu,mm", "/api/lab/mix", /mix of bills/],
  ["?st=PA&on=fees", "/api/lab/results?state=PA", /housing estimate/],
]) {
  const el = brief(query, url => url === path && unavailable);
  await settle();
  assert.match(el("answer").innerHTML, /role="alert"/);
  assert.match(el("answer").innerHTML, message);
  assert.doesNotMatch(el("answer").innerHTML, /Pick/);
  assert.match(el("top-counties-body").innerHTML, /unavailable/);
  assert.equal(el("print-brief").disabled, true);
}
const noBills = brief("?st=VA&on=none", url => url === "/api/lab/assumptions" && unavailable);
await settle();
assert.match(noBills("answer").innerHTML, /Pick at least one/);
assert.match(noBills("assumptions-status").textContent, /Could not load/);
const badLink = brief("?st=VA&model=county&on=adu,bad", url =>
  url === "/api/simulate" && json(estimated("VA", null)));
await settle();
assert.match(badLink("state-notice").textContent, /model.*unknown bills: bad/);
assert.match(badLink("answer").innerHTML, /Could not load/);

let finishRange;
const briefRequests = [];
const pendingNote = brief("?st=VA&on=adu", (url, body) => {
  if (body) briefRequests.push({ url, body });
  if (url === "/api/simulate") return json(estimated(body.state, body.state === "VA" ? 9 : 0));
  if (url === "/api/sensitivity") {
    if (body.state === "VA") return new Promise(resolve => { finishRange = resolve; });
    return unavailable;
  }
});
await settle();
assert.equal(briefRequests.find(r => r.url === "/api/simulate").body.with_decomposition, false);
assert.equal(briefRequests.find(r => r.url === "/api/sensitivity").body.draws, 250);
assert.match(pendingNote("answer").innerHTML, /Calculating the likely range.*\+9.*Virginia/);
assert.match(pendingNote("top-counties-body").innerHTML, /VA County/);
assert.equal(pendingNote("print-brief").disabled, true);
const switchState = pendingNote("brief-state");
switchState.value = "CT";
switchState.change();
assert.doesNotMatch(pendingNote("top-counties-body").innerHTML, /VA County/);
assert.doesNotMatch(pendingNote("answer").innerHTML, /Virginia/);
await settle();
finishRange(json(band));
await settle();
assert.match(pendingNote("answer").innerHTML, /Likely range unavailable.*>0<.*Connecticut/);
assert.match(pendingNote("higher-list").innerHTML, /unavailable/);
assert.equal(pendingNote("print-brief").disabled, true);

let finishRent;
const completeNote = brief("?st=CT&on=adu", url => {
  if (url === "/api/insights") return new Promise(resolve => { finishRent = resolve; });
  if (url === "/api/simulate") return json(estimated("CT", 9));
  if (url === "/api/sensitivity") return json(band);
});
await settle();
assert.match(completeNote("answer").innerHTML, /band.low.*>6<.*band.high.*>12</);
assert.match(completeNote("rent-relief-body").textContent, /Loading/);
assert.equal(completeNote("print-brief").disabled, true);
finishRent(json(insights("CT")));
await settle();
assert.equal(completeNote("print-brief").disabled, false);
const missingRows = brief("?st=NH&on=adu,mm", url => {
  if (url === "/api/lab/mix") return json({ state: "NH", statewide: { central: 16, baseline: 80 }, counties: [] });
  if (url === "/api/insights") return json({ state: "NH", affordability_screen: { prototypes: [{}] } });
});
await settle();
assert.match(missingRows("answer").innerHTML, /mix.statewide.central.*\+16/);
assert.match(missingRows("top-counties-body").innerHTML, /unavailable/);
assert.match(missingRows("rent-relief-body").textContent, /unavailable/);
assert.equal(missingRows("print-brief").disabled, true);

const unknown = loadLab("?st=PA&on=not_a_reform&county=42001");
const unknownWhy = unknown.whyRequest();
if (unknownWhy.scenario !== "selection") throw new Error("scenario " + unknownWhy.scenario);
if (unknownWhy.reforms.join(",") !== "not_a_reform") throw new Error("reforms " + unknownWhy.reforms.join(","));
if (unknown.selection().length) throw new Error("unknown id was treated as a benchmark");

const mixed = loadLab("?st=PA&on=adu,approval").whyRequest();
if (mixed.scenario !== "selection") throw new Error("mixed scenario " + mixed.scenario);
if (mixed.reforms.join(",") !== "adu,approval") throw new Error("mixed reforms " + mixed.reforms.join(","));

const empty = loadLab("?st=PA&on=none").whyRequest();
if (empty.scenario !== "selection" || empty.reforms.length) throw new Error("empty selection changed");

const single = loadLab("?st=PA&on=adu").whyRequest();
if (single.scenario !== "adu" || single.reforms.join(",") !== "adu") throw new Error("single reform changed");

const cell = loadLab("?st=PA&on=none").funnelCell;
if (cell(null, "delivered") !== "—") throw new Error("missing stage");
if (cell({}, "delivered") !== "—") throw new Error("missing value");
if (cell({ delivered: NaN }, "delivered") !== "—") throw new Error("NaN count");
if (cell({ completion: NaN }, "completion") !== "—") throw new Error("NaN ratio");
if (cell({ completion: "nope" }, "completion") !== "—") throw new Error("non-numeric ratio");
if (cell({ go_ahead_share: Infinity }, "go_ahead_share") !== "—") throw new Error("infinite share");
if (cell({ delivered: 12.4 }, "delivered") !== "12") throw new Error("count " + cell({ delivered: 12.4 }, "delivered"));
if (cell({ completion: 0.9 }, "completion") !== "90.0%") throw new Error("ratio " + cell({ completion: 0.9 }, "completion"));

const labUsp = loadLab("?st=PA&on=adu,missing_middle,parking,fees&county=42003");
if (labUsp.countyBottleneck({
  results: { adu: { eligible: 1000, feasible: 350, central: 40 }, missing_middle: { eligible: 500, feasible: 100, central: 20 }, fees: { central: 10 }, package: { central: 55 } }
}).id !== "zoning") {
  throw new Error("expected zoning bottleneck");
}
if (labUsp.countyBottleneck({
  results: { adu: { eligible: 1000, feasible: 100, central: 12 }, missing_middle: { eligible: 800, feasible: 50, central: 10 }, fees: { central: 18 }, package: { central: 30 } }
}).id !== "fee") {
  throw new Error("expected fee bottleneck");
}
if (labUsp.countyBottleneck({
  results: { adu: { eligible: 1000, feasible: 20, central: 2 }, missing_middle: { eligible: 500, feasible: 10, central: 1 }, fees: { central: 1 }, package: { central: 4 } }
}).id !== "market") {
  throw new Error("expected market bottleneck");
}

const strictState = labUsp.applyPreset("strict");
if (strictState.preset !== "strict" || strictState.reforms.length !== 4 || !strictState.overrides.adoption_lag_years) {
  throw new Error("strict preset failed");
}
const pinnedA = labUsp.pinCurrent();
if (pinnedA.state !== "PA" || pinnedA.reforms.length !== 4 || pinnedA.label.indexOf("custom") < 0) {
  throw new Error("pinCurrent failed: " + JSON.stringify(pinnedA));
}
const compState = labUsp.applyPreset("compromise");
if (compState.reforms.join(",") !== "adu,fees" || Object.keys(compState.overrides).length !== 0) {
  throw new Error("compromise preset failed");
}
const defState = labUsp.applyPreset("default");
if (defState.reforms.length !== 4 || Object.keys(defState.overrides).length !== 0) {
  throw new Error("default preset failed");
}

const inspSandbox = { window: {}, document: { addEventListener() {}, querySelector() { return null; } }, String, Array };
inspSandbox.window = inspSandbox;
inspSandbox.globalThis = inspSandbox;
createContext(inspSandbox);
runInContext(readFileSync(new URL("../../src/web/static/inspector.js", import.meta.url), "utf8"), inspSandbox);
const insp = inspSandbox.StateframeInspector;
if (insp.classifyPath("counties.42003.results.adu.acs_moe", "", "") !== "observed") {
  throw new Error("inspector observed classification");
}
if (insp.classifyPath("by_name.fee_per_unit.central", "", "") !== "assumed") {
  throw new Error("inspector assumed classification");
}
if (insp.classifyPath("statewide.results.package.central", "", "") !== "calculated") {
  throw new Error("inspector calculated classification");
}
if (!insp.describeOrigin("display_numbers.PA.lab_adu", "", true).code.includes("adu_fee_note.py")) {
  throw new Error("inspector describeOrigin display_numbers");
}

const app = readFileSync(new URL("../../src/web/static/app.js", import.meta.url), "utf8");
const screening = {
  state: "PA", name: "Pennsylvania", tier: 2,
  meta: { permit_vintage: "BPS 2023-2025", permit_source: "data/sample/lab/PA.json" },
  lot_feasible_tag: "assumed", lot_feasible_share: 0.89, walkshed_sqmi: 1,
  baseline_completions_5yr: 113268.85,
  scenarios: {
    combined: { incremental_completions: 46219.038, lift_pct: 40.8047 },
    fees: { incremental_completions: 1523.79549, annualized_level: 10.25,
      trace: [{ title: "Challenge fee shock", substitution: "SF savings 7,500, 2–4 12,500, 5+ 20,000" }] },
  },
  counties: [{ fips: "42003", name: "Allegheny County", combined: 4081 }],
};
const coreContext = {
  result: screening, reforms: { fees: { on: true, weight: 1 } },
  inputs: { permit_growth_rate: 0, completion_ratio_sf: 0.93, completion_ratio_small: 0.9,
    completion_ratio_mf: 0.9, absorption_ratio: 0.75, fee_reduction_fraction: 0.5, supply_elasticity: 0.8 },
};
insp.setContext(coreContext);
const screen = { result: screening, headline: {}, window: {}, heroBand: null, heroBandLoading: false,
  LEGEND: {}, signedPercent: String, stateCode: "PA" };
createContext(screen);
runInContext(extractFunctions(app, ["renderHeadline", "card", "tagged", "bound", "tagOf", "badge",
  "escapeHtml", "integer", "oneDecimal", "scenarioNumber", "countyNumber"]) +
  "\nrenderHeadline(); this.county = countyNumber(result.counties[0], 'combined');", screen);
assert.match(screen.headline.innerHTML, /headline-answer[^]*?data-bind="scenarios\.combined\.incremental_completions">46,219/);
assert.match(screen.headline.innerHTML, /class="num" data-bind="baseline_completions_5yr">113,269/);
assert.match(screen.county, /data-bind="counties\.42003\.combined">4,081/);
const countyOrigin = insp.describeOrigin("counties.42003.combined", "", false);
assert.match(countyOrigin.code, /evaluate_county.*_combined_row/);
assert.match(countyOrigin.assumption, /imputed lot share 89%/);
assert.match(countyOrigin.formula, /largest remainder/);
const baseline = insp.describeOrigin("baseline_completions_5yr", "", false);
assert.match(baseline.code, /_baseline/);
assert.match(baseline.data, /BPS 2023-2025.*lab\/PA.json.*permits.py/);
assert.match(baseline.assumption, /0\.93 \/ 0\.9 \/ 0\.9/);
const fee = insp.lookupFields("PA fees 1,523.8")[0];
assert.equal(fee.path, "scenarios.fees.incremental_completions");
assert.match(insp.describeOrigin(fee.path, "", false).assumption, /half each segment/);
assert.match(insp.describeOrigin(fee.path, "", false).assumption, /7,500.*12,500.*20,000/);
assert.equal(insp.lookupFields("fees 10.2")[0].csv, "10.2");
assert.equal(insp.lookupFields("fees 10.3").length, 0);
insp.setContext({ ...coreContext, result: { ...screening, state: "CT",
  meta: { permit_vintage: "BPS 2022-2024", permit_source: "C:\\work\\data\\sample\\fixtures.json" } } });
const ct = insp.describeOrigin("baseline_completions_5yr", "", false);
assert.match(ct.data, /CT.*BPS 2022-2024.*data\/sample\/fixtures.json/);
assert.doesNotMatch(ct.data, /work|PA\.json/);

for (const state of ["PA", "NH"]) {
  const locked = JSON.parse(readFileSync(new URL(`../../data/sample/lab/results_${state}.json`, import.meta.url), "utf8"));
  const ctx = { locked, result: locked, ids: ["adu", "missing_middle", "fees", "parking"],
    drivers: () => [{ label: "Homeowner uptake" }] };
  insp.setContext(ctx);
  const path = "statewide.results.package.";
  for (const key of ["p10", "p50", "p90"]) {
    assert.equal(insp.classifyPath(path + key, "", "assumed"), "calculated");
    assert.equal(insp.classifyPath("counties.42003.results.adu." + key, "", ""), "calculated");
    const origin = insp.describeOrigin(path + key, "", true);
    assert.ok(origin.data.includes(`results_${state}.json`));
    assert.match(origin.assumption, /2,000 triangular draws.*Homeowner uptake/);
    assert.ok(origin.formula.includes(key.slice(1) + "%"));
  }
  const central = insp.describeOrigin(path + "central", "", true);
  assert.match(central.formula, /host_delta \+ pipeline_delta.*not the draw median/);
  assert.match(central.assumption, /\$50,000/);
  const row = locked.counties[0];
  assert.equal(insp.lookupFields(`${row.fips} package envelope_p10`)[0].value, row.results.package.p10);
  insp.setContext({ ...ctx, result: { ...locked }, overrides: { adoption_lag_years: 1.5 }, ids: ["adu", "fees"] });
  assert.match(insp.describeOrigin(path + "central", "", true).data, /recompute/);
  assert.match(insp.describeOrigin(path + "p90", "", true).assumption, /Reference at defaults, not recomputed/);
  const sum = insp.lookupFields(`${row.fips} selection central`)[0];
  assert.equal(sum.value, row.results.adu.central + row.results.fees.central);
  assert.match(insp.describeOrigin(sum.path, "", true).formula, /not the joint mix/);
}

const bandSandbox = { Number, Math, Object, isFinite };
createContext(bandSandbox);
runInContext(
  extractFunctions(app, ["oneDecimal", "permitVintageText", "formatBand"]) +
    "\nthis.formatBand = formatBand; this.permitVintageText = permitVintageText;",
  bandSandbox,
);
const trend = { name: "permit_growth_rate", label: "Annual permit trend", unit: "rate" };
if (bandSandbox.formatBand(-0.02, 0.03, trend) !== "0 (no trend)") {
  throw new Error("trend band " + bandSandbox.formatBand(-0.02, 0.03, trend));
}
if (bandSandbox.formatBand(-0, 0, trend) !== "0 (no trend)") throw new Error("signed zero trend");
if (bandSandbox.formatBand(0, 0, { name: "other", label: "Cap rate" }) !== "0") throw new Error("other zero band");
if (bandSandbox.formatBand(0.5, 1.5, { label: "Lag" }) !== "0.5 to 1.5") {
  throw new Error("wide band " + bandSandbox.formatBand(0.5, 1.5, { label: "Lag" }));
}
if (bandSandbox.permitVintageText(null) !== "—") throw new Error("missing vintage");
if (bandSandbox.permitVintageText({}) !== "—") throw new Error("blank vintage");
if (bandSandbox.permitVintageText({ permit_vintage: "BPS 2023-2025" }) !== "BPS 2023-2025") {
  throw new Error("vintage text");
}

console.log("browser qa ok");

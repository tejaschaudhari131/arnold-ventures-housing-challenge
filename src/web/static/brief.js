/* State Housing Impact Note. Numbers come from the Lab results or the screening API. */
(function () {
  "use strict";

  var COUNTY = { PA: "Pennsylvania", NH: "New Hampshire" };
  var SCREENING = {
    CT: "Connecticut", WI: "Wisconsin", UT: "Utah", OR: "Oregon", HI: "Hawaii",
    AZ: "Arizona", VA: "Virginia", TN: "Tennessee", RI: "Rhode Island"
  };
  var ALIAS = { mm: "missing_middle", adu: "adu", parking: "parking", fees: "fees" };
  var SHORT = { missing_middle: "mm", adu: "adu", parking: "parking", fees: "fees" };
  var BILL_NAMES = {
    adu: "ADUs",
    missing_middle: "2–6 unit homes",
    parking: "No parking rules",
    fees: "Fee cap"
  };
  var Frame = window.StateframeFrame;
  var Fmt = window.StateframeFmt;
  var stateCode = "PA";
  var model = "county";
  var selected = new Set(["adu", "missing_middle", "parking", "fees"]);
  var catalog;
  var requestId = 0;

  var stateSelect = document.getElementById("brief-state");
  var stateNotice = document.getElementById("state-notice");
  var assumptionsStatus = document.getElementById("assumptions-status");
  var printButton = document.getElementById("print-brief");
  var memoMeta = document.getElementById("memo-meta");
  var answer = document.getElementById("answer");
  var topCountiesBody = document.getElementById("top-counties-body");
  var rentReliefBody = document.getElementById("rent-relief-body");
  var higher = document.getElementById("higher-list");
  var limits = document.getElementById("limits");
  var statusEl = document.getElementById("status");
  var full = document.getElementById("full-model");

  function esc(text) {
    return String(text == null ? "" : text)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function fmtInt(n) {
    var v = Number(n);
    if (!isFinite(v)) return "—";
    return Math.round(v).toLocaleString("en-US");
  }

  function fmtSigned(n) {
    if (Fmt && Fmt.signedHomes) return Fmt.signedHomes(n);
    var v = Math.round(Number(n) || 0);
    return (v > 0 ? "+" : "") + v.toLocaleString("en-US");
  }

  function setStatus(text) { statusEl.textContent = text || ""; }

  function fillStates() {
    var html = "";
    Object.keys(COUNTY).forEach(function (code) {
      html += '<option value="' + code + '">' + COUNTY[code] + " (Step 2 Lot Lab)</option>";
    });
    Object.keys(SCREENING).forEach(function (code) {
      html += '<option value="' + code + '">' + SCREENING[code] + " (Step 1 Screen)</option>";
    });
    stateSelect.innerHTML = html;
  }

  function readUrl() {
    var q = new URLSearchParams(location.search);
    var notices = [];
    var st = q.has("st") ? q.get("st").trim().toUpperCase() : "PA";
    var states = Object.keys(COUNTY).concat(Object.keys(SCREENING));
    if (states.includes(st)) stateCode = st;
    else {
      notices.push("Unknown state " + (st || "(blank)") + ", showing PA. Valid states: " + states.join(", ") + ".");
    }
    model = q.get("model") === "screening" || SCREENING[stateCode] ? "screening" : "county";
    if (q.has("model") && q.get("model") !== model) {
      notices.push("That model is not available for " + stateCode + ". Showing the " + model + " model.");
    }
    if (q.has("on")) {
      selected = new Set();
      var raw = q.get("on");
      if (raw !== "none") {
        var unknown = [];
        raw.split(",").forEach(function (part) {
          var id = Object.hasOwn(ALIAS, part) ? ALIAS[part] : part;
          if (Object.hasOwn(SHORT, id)) selected.add(id);
          else unknown.push(part || "(blank)");
        });
        if (unknown.length) notices.push("Skipped unknown bills: " + unknown.join(", ") + ". Check the bills below.");
      }
    } else {
      selected = new Set(["adu", "missing_middle", "parking", "fees"]);
    }
    stateNotice.textContent = notices.join(" ");
    stateNotice.hidden = !notices.length;
    stateSelect.value = stateCode;
    document.querySelectorAll('#brief-form input[name="on"]').forEach(function (box) {
      box.checked = selected.has(box.value);
    });
  }

  function writeUrl() {
    var q = new URLSearchParams();
    q.set("st", stateCode);
    q.set("model", model);
    var ids = [];
    selected.forEach(function (id) { ids.push(SHORT[id] || id); });
    var onVal = ids.length ? ids.join(",") : "none";
    q.set("on", onVal);
    history.replaceState(null, "", "?" + q.toString() + location.hash);
    var target = model === "county" ? "/lab" : "/";
    full.href = target + "?" + q.toString() + "#results";
    var navScreen = document.getElementById("brief-nav-screener");
    if (navScreen) navScreen.href = "/?st=" + encodeURIComponent(stateCode) + "&on=" + encodeURIComponent(onVal);
    var navLab = document.getElementById("brief-nav-lab");
    if (navLab) {
      var labSt = COUNTY[stateCode] ? stateCode : "PA";
      navLab.href = "/lab?st=" + encodeURIComponent(labSt) + "&on=" + encodeURIComponent(onVal);
    }
  }

  function sid() {
    if (selected.size === 1) return Array.from(selected)[0];
    if (selected.size === 4) return "package";
    return "";
  }

  function endYear() {
    if (!catalog || !catalog.window_start) return "";
    var start = Number(String(catalog.window_start).slice(0, 4));
    return String(start + Number(catalog.horizon_years) - 1);
  }

  function activeBillsText() {
    if (!selected.size) return "None picked yet";
    if (selected.size === 4) return "All 4 core bills";
    var list = [];
    selected.forEach(function (k) {
      if (BILL_NAMES[k]) list.push(BILL_NAMES[k]);
    });
    return list.join(", ");
  }

  function renderMemoMeta() {
    if (!memoMeta) return;
    var stName = COUNTY[stateCode] || SCREENING[stateCode] || stateCode;
    var lensText = model === "county" ? "Step 2 Lot Lab" : "Step 1 Macro Screen";
    var yr = endYear();
    var winText = yr ? ("5 yrs · to " + yr) : "5-year view";
    memoMeta.innerHTML =
      '<div class="memo-cell"><span>To</span><strong>State Lawmakers</strong></div>' +
      '<div class="memo-cell"><span>State</span><strong>' + esc(stName + " (" + stateCode + ")") + "</strong></div>" +
      '<div class="memo-cell"><span>Model</span><strong>' + esc(lensText) + "</strong></div>" +
      '<div class="memo-cell"><span>Bills on (' + esc(winText) + ")</span><strong>" + esc(activeBillsText()) + "</strong></div>";
  }

  function renderTopCounties(rows) {
    if (!topCountiesBody) return;
    if (!selected.size) {
      topCountiesBody.innerHTML = '<p class="note-empty">Pick a bill above to see top counties.</p>';
      return;
    }
    if (!rows.length || rows.some(function (r) {
      return !r.name || !Number.isFinite(r.base) || !Number.isFinite(r.added);
    })) {
      topCountiesBody.innerHTML = '<p class="note-empty">County totals are unavailable.</p>';
      return false;
    }
    var sorted = rows.slice().sort(function (a, b) { return b.added - a.added; }).slice(0, 5);
    var body = sorted.map(function (r) {
      return "<tr><td>" + esc(r.name) + "</td><td>" + fmtInt(r.base) + "</td><td><strong>" +
        esc(fmtSigned(r.added)) + "</strong></td></tr>";
    }).join("");
    topCountiesBody.innerHTML =
      '<table class="note-table">' +
      "<thead><tr><th>County</th><th>5-yr base</th><th>Added</th></tr></thead>" +
      "<tbody>" + body + "</tbody></table>" +
      '<p class="note-foot">Top five counties by extra homes over five years.</p>';
    return true;
  }

  function renderRentRelief(ins) {
    if (!rentReliefBody) return;
    var aff = ins?.affordability_screen;
    var protos = Array.isArray(aff?.prototypes) ? aff.prototypes.slice(0, 2) : [];
    if (!protos.length || protos.some(function (p) {
      return !p?.label || !Number.isFinite(p.metrics?.breakeven_rent_before) ||
        !Number.isFinite(p.metrics?.breakeven_rent_after);
    })) {
      rentReliefBody.textContent = ins === undefined ? "Loading rent figures..." : "Rent figures are unavailable.";
      return false;
    }
    var obs = aff.observed_context || {};
    var rowsHtml = protos.map(function (p) {
      var m = p.metrics || {};
      var saved = Math.round((Number(m.breakeven_rent_before) || 0) - (Number(m.breakeven_rent_after) || 0));
      var savedTxt = saved > 0 ? ("-$" + fmtInt(saved) + "/mo") : "$0/mo";
      var shortName = /ADU/i.test(p.label) ? "Backyard ADU" : "Small 2–4 plex";
      return "<tr><td>" + esc(shortName) + "</td><td>$" + fmtInt(m.breakeven_rent_before) +
        "</td><td><strong>$" + fmtInt(m.breakeven_rent_after) + "</strong></td><td>" + esc(savedTxt) + "</td></tr>";
    }).join("");
    var context = Number.isFinite(obs.median_household_income) && Number.isFinite(obs.median_gross_rent)
      ? "Typical pay: <strong>$" + fmtInt(obs.median_household_income) +
        "/yr</strong> · Typical rent: <strong>$" + fmtInt(obs.median_gross_rent) + "/mo</strong>."
      : "Typical pay and rent are unavailable.";
    rentReliefBody.innerHTML =
      '<p class="note-sub">' + context + "</p>" +
      '<table class="note-table">' +
      "<thead><tr><th>New home</th><th>Old cost</th><th>With bill</th><th>Change</th></tr></thead>" +
      "<tbody>" + rowsHtml + "</tbody></table>" +
      '<p class="note-foot">Monthly rent needed to cover build costs, not a price quote.</p>';
    return true;
  }

  function screeningReforms() {
    return {
      adu: selected.has("adu") ? 1 : 0,
      missing_middle: selected.has("missing_middle") ? 1 : 0,
      tod: 0,
      parking: selected.has("parking") ? 1 : 0,
      fees: selected.has("fees") ? 1 : 0
    };
  }

  function countyRows(doc) {
    var id = sid();
    if (!Array.isArray(doc.counties)) return [];
    return doc.counties.map(function (c) {
      if (model === "screening") {
        return { name: c?.name, base: c?.baseline_completions, added: c?.combined };
      }
      // Joint mixes include their own baselines. Adding the separate bills would double-count lots.
      return {
        name: c?.name,
        base: id ? c?.results?.baseline?.central : c?.baseline,
        added: id ? c?.results?.[id]?.central : c?.central
      };
    });
  }

  function renderCounty(doc) {
    var id = sid();
    var sw = doc.statewide.results;
    var name = COUNTY[stateCode];
    if (!id) {
      var msw = doc.statewide;
      answer.innerHTML = Frame.briefAnswer({
        sid: "mix",
        status: "unavailable",
        stateName: name,
        endYear: endYear(),
        label: "Your mix",
        low: null,
        high: null,
        middle: msw.central,
        baseline: msw.baseline,
        draws: catalog?.draws,
        paths: {
          middle: "mix.statewide.central",
          baseline: "statewide.results.baseline.central",
          pct: "mix.statewide.lift",
          endYear: "assumptions.end_year"
        }
      });
      higher.innerHTML = "<li>Pick one change, or all four, to rank what moves the result most.</li>";
      limits.innerHTML = Frame.limitsHtml({ sid: "package", ratios: catalog?.completion_ratios });
      return true;
    }
    var row = sw[id];
    var opts = {
      sid: id,
      status: row.interval_status,
      stateName: name,
      endYear: endYear(),
      label: id,
      low: row.p10,
      high: row.p90,
      middle: row.central,
      baseline: sw.baseline.central,
      draws: doc.draws,
      paths: {
        low: "statewide.results." + id + ".p10",
        high: "statewide.results." + id + ".p90",
        middle: "statewide.results." + id + ".central",
        baseline: "statewide.results.baseline.central",
        pct: "statewide.results." + id + ".lift",
        endYear: "assumptions.end_year"
      }
    };
    answer.innerHTML = Frame.briefAnswer(opts);
    var drivers = Frame.rankDrivers(doc.statewide.one_at_a_time, id, catalog?.parameters || []);
    higher.innerHTML = drivers.length ? Frame.driverSentences(drivers, id) : catalog === undefined
      ? "<li>Loading the settings...</li>" : "<li>The ranking is unavailable.</li>";
    if (!catalog || !Number.isFinite(row.p10) || !Number.isFinite(row.p90)) {
      limits.innerHTML = "";
      return false;
    }
    limits.innerHTML = Frame.limitsHtml({
      sid: id,
      drivers: drivers,
      driverSid: id,
      ratios: catalog.completion_ratios,
      low: opts.low,
      high: opts.high,
      baseline: opts.baseline,
      lowPath: opts.paths.low,
      highPath: opts.paths.high,
      parkingText: parkingText(),
      parkingPath: "by_name.parking_market_urban.central"
    });
    return drivers.length > 0;
  }

  function parkingText() {
    var spec = null;
    (catalog.parameters || []).forEach(function (row) {
      if (row.name === "parking_market_urban") spec = row;
    });
    if (!spec) return "";
    return String(Math.round(Number(spec.central) * 100) / 100);
  }

  function renderScreening(payload, sens) {
    var name = SCREENING[stateCode] || COUNTY[stateCode] || stateCode;
    var mc = sens?.monte_carlo;
    var hasRange = Number.isFinite(mc?.p10) && Number.isFinite(mc?.p90);
    answer.innerHTML = Frame.briefAnswer({
      screening: true,
      screeningMiddle: payload.scenarios.combined.incremental_completions,
      rangePending: sens === undefined,
      low: hasRange ? mc.p10 : null,
      high: hasRange ? mc.p90 : null,
      stateName: name,
      endYear: endYear()
    });
    var params = sens?.tornado?.parameters;
    var topRows = Array.isArray(params) ? params.slice(0, 3) : [];
    var hasDrivers = topRows.length && topRows.every(function (row) {
      return (row?.label || row?.name) && Number.isFinite(row.low) && Number.isFinite(row.high);
    });
    if (hasDrivers) {
      higher.innerHTML = topRows.map(function (row) {
        var reach = Math.max(row.low, row.high);
        return "<li>Changing " + esc(String(row.label || row.name).toLowerCase()) +
          " within its tested range could push the total to about " +
          window.StateframeFmt.signedHomes(reach) + ".</li>";
      }).join("");
    } else {
      higher.innerHTML = sens === undefined ? "<li>Testing the settings...</li>" : "<li>Setting effects are unavailable.</li>";
    }
    limits.innerHTML = "<section class=\"limits\"><h3>What this can't tell you</h3><ul>" +
      "<li>These are estimates under stated assumptions, not predictions.</li>" +
      "<li>They say nothing about prices, rents, or who gets the homes.</li></ul>" +
      "<p>" + esc(Frame.FUNNEL_UNAVAILABLE) + "</p></section>";
    return hasRange && hasDrivers;
  }

  // Undefined means still loading. Null means this section must show its unavailable state.
  async function request(path, body) {
    var options = body ? {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    } : {};
    try {
      var res = await fetch(path, options);
      if (!res.ok) return null;
      var data = await res.json();
      return data && !data.error ? data : null;
    } catch (error) {
      if (error.name !== "TypeError" && error.name !== "SyntaxError" && error.name !== "AbortError") throw error;
      return null;
    }
  }

  function hasEstimate(doc) {
    if (doc?.state !== stateCode) return false;
    if (model === "screening") return Number.isFinite(doc.scenarios?.combined?.incremental_completions);
    var id = sid();
    var sw = doc.statewide;
    return id
      ? Number.isFinite(sw?.results?.[id]?.central) && Number.isFinite(sw?.results?.baseline?.central)
      : Number.isFinite(sw?.central) && Number.isFinite(sw?.baseline);
  }

  function load() {
    var id = ++requestId;
    var reforms = screeningReforms();
    var screening = model === "screening";
    var mix = !screening && selected.size > 0 && !sid();
    var result, sens, insights;
    if (!catalog) catalog = undefined;
    writeUrl();

    function render() {
      renderMemoMeta();
      assumptionsStatus.textContent = catalog ? "" : catalog === undefined
        ? "Loading model assumptions..." : "Could not load model assumptions. Reload the page to try again.";
      assumptionsStatus.hidden = !!catalog;
      var rentReady = renderRentRelief(insights);
      var pending = selected.size > 0 && result === undefined;
      answer.setAttribute("aria-busy", String(pending));
      printButton.disabled = true;
      document.getElementById("higher").hidden = !result;
      higher.innerHTML = "";
      limits.innerHTML = "";
      if (!selected.size) {
        answer.innerHTML = Frame.briefAnswer({ sid: "" });
        renderTopCounties([]);
        if (!screening && catalog) limits.innerHTML = Frame.limitsHtml({ sid: "", ratios: catalog.completion_ratios });
        setStatus("");
        return;
      }
      if (pending) {
        answer.innerHTML = "<p>Loading the estimate...</p>";
        topCountiesBody.innerHTML = '<p class="note-empty">Loading county totals...</p>';
        setStatus("Updating results");
        return;
      }
      if (!result) {
        var what = mix ? "the estimate for this mix of bills" : "the housing estimate";
        answer.innerHTML = '<p class="callout warn" role="alert">Could not load ' + what + ". Reload the page to try again.</p>";
        topCountiesBody.innerHTML = '<p class="note-empty">County totals are unavailable.</p>';
        setStatus("This note is incomplete and cannot be printed.");
        return;
      }
      var countiesReady = renderTopCounties(countyRows(result));
      var detailsReady = screening ? renderScreening(result, sens) : renderCounty(result);
      printButton.disabled = !(catalog && rentReady && countiesReady && detailsReady);
      var loading = catalog === undefined || insights === undefined || (screening && sens === undefined);
      setStatus(loading ? "Wait for the rest of the note before printing." :
        printButton.disabled ? "This note is incomplete. Reload the page to try again." : "");
    }

    function loadEstimate() {
      var primary = screening ? request("/api/simulate", { state: stateCode, reforms: reforms, with_decomposition: false })
        : mix ? request("/api/lab/mix", { state: stateCode, reforms: Array.from(selected) })
        : request("/api/lab/results?state=" + stateCode);
      primary.then(function (data) {
        if (id !== requestId) return;
        result = hasEstimate(data) ? data : null;
        render();
        if (!screening || !result) return;
        request("/api/sensitivity", {
          state: stateCode, scenario: "combined", draws: 80, reforms: reforms
        }).then(function (data) {
          if (id !== requestId) return;
          sens = data;
          render();
        });
      });
    }

    render();
    if (selected.size) loadEstimate();
    if (!catalog) {
      request("/api/lab/assumptions").then(function (data) {
        if (id !== requestId) return;
        catalog = /^\d{4}-/.test(data?.window_start) && Number.isFinite(data.horizon_years) &&
          Array.isArray(data.parameters) && data.parameters.length && data.parameters.every(function (p) { return p?.name; })
          ? data : null;
        render();
      });
    }
    request("/api/insights", { state: stateCode, reforms: reforms }).then(function (data) {
      if (id !== requestId) return;
      insights = data?.state === stateCode ? data : null;
      render();
    });
  }

  fillStates();
  readUrl();
  stateSelect.addEventListener("change", function () {
    stateNotice.hidden = true;
    stateCode = stateSelect.value;
    model = SCREENING[stateCode] ? "screening" : "county";
    load();
  });
  document.querySelectorAll('#brief-form input[name="on"]').forEach(function (box) {
    box.addEventListener("change", function () {
      stateNotice.hidden = true;
      if (box.checked) selected.add(box.value);
      else selected.delete(box.value);
      load();
    });
  });
  printButton.addEventListener("click", function () { window.print(); });
  document.getElementById("copy-link").addEventListener("click", function () {
    var url = location.href;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(url).then(function () { setStatus("Link copied"); }, function () {
        setStatus("Select and copy the page link.");
      });
    } else {
      setStatus("Select and copy the page link.");
    }
  });
  load();
})();

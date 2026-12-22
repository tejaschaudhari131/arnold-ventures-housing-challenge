# Copyright 2026 Tejas Chaudhari, Yoon Yik Ng, and Christopher Severns
# SPDX-License-Identifier: Apache-2.0
"""Takeaways, the Screening-to-Lab reconciliation, and the reproduce recipe.

These features only read existing outputs. The tests check that every number
they show equals the model or Lab value it cites, and that the locked
published numbers are untouched.
"""

from __future__ import annotations

import json
import re
import threading
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from src.cli import main as cli_main
from src.insight import reconcile, takeaways
from src.web.server import App, make_handler

APP = App()


def _value(doc, path):
    node = doc
    for part in path.split("."):
        node = node[part]
    return node


def _numbers(text):
    return [int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", text) if n.replace(",", "").isdigit()]


@pytest.mark.parametrize("state", ["PA", "NH", "CT", "AZ"])
def test_every_takeaway_number_comes_from_a_cited_value(state):
    result = APP.simulate({"state": state})
    items = takeaways(result)
    assert items, state
    for item in items:
        cited = [_value(result, path) for path in item["paths"]]
        allowed = {round(float(v)) for v in cited if isinstance(v, (int, float)) and not isinstance(v, bool)}
        numeric = [float(v) for v in cited if isinstance(v, (int, float)) and not isinstance(v, bool)]
        if item["id"] == "interaction":
            pack, singles = numeric[0], numeric[1:]
            allowed |= {round(sum(singles)), round(abs(pack - sum(singles))), len(singles)}
        if item["id"] == "lead":
            allowed.add(round(100 * numeric[0] / numeric[1]))
        for number in _numbers(item["text"]):
            assert number in allowed, (state, item["text"], number, allowed)
        assert "  " not in item["text"] and " ." not in item["text"]


def test_pennsylvania_takeaways_name_adus_and_the_package_gain():
    items = {item["id"]: item["text"] for item in takeaways(APP.simulate({"state": "PA"}))}
    assert items["lead"].startswith("ADUs drive most of the package in Pennsylvania: 30,448 of 46,219")
    assert "46,219 homes, 2,800 more than the 5 reforms run one at a time (43,419)" in items["interaction"]
    assert "Transit-oriented density adds the least" in items["least"]


def test_takeaways_follow_the_reform_mix():
    weights = {"adu": 0.0, "tod": 0.0}
    result = APP.simulate({"state": "PA", "reforms": weights})
    items = {item["id"]: item for item in takeaways(result, weights)}
    assert "3 reforms run one at a time" in items["interaction"]["text"]
    assert all("adu" not in path.split(".")[1] for path in items["interaction"]["paths"][1:])
    none = takeaways(APP.simulate({"state": "PA", "reforms": {k: 0.0 for k in ("adu", "missing_middle", "tod", "parking", "fees")}}),
                     {k: 0.0 for k in ("adu", "missing_middle", "tod", "parking", "fees")})
    assert [item["id"] for item in none] == ["none"]


@pytest.mark.parametrize("state", ["PA", "NH"])
def test_reconciliation_matches_both_published_engines(state):
    core = APP.simulate({"state": state})
    lab = APP.lab_results(state)
    doc = reconcile(core, lab)
    rows = {row["id"]: row for row in doc["rows"]}
    assert doc["lab_fingerprint"] == lab["fingerprint"]
    assert rows["package"]["screening"] == core["scenarios"]["combined"]["incremental_completions"]
    assert rows["package"]["lab"] == lab["statewide"]["results"]["package"]["central"]
    assert rows["tod"]["lab"] is None
    assert rows["baseline"]["screening"] == core["baseline_completions_5yr"]
    for row in doc["rows"]:
        assert row["reason"]


def test_locked_numbers_are_unchanged():
    pa = reconcile(APP.simulate({"state": "PA"}), APP.lab_results("PA"))
    nh = reconcile(APP.simulate({"state": "NH"}), APP.lab_results("NH"))
    pa_rows = {row["id"]: row for row in pa["rows"]}
    nh_rows = {row["id"]: row for row in nh["rows"]}
    assert round(pa_rows["package"]["screening"]) == 46219
    assert round(pa_rows["baseline"]["screening"]) == 113269
    assert round(pa_rows["package"]["lab"]) == 13285
    assert (round(pa_rows["package"]["lab_p10"]), round(pa_rows["package"]["lab_p90"])) == (6313, 17512)
    assert pa["lab_fingerprint"] == "ff74d3855bef642e"
    assert round(nh_rows["package"]["lab"]) == 1890
    assert (round(nh_rows["package"]["lab_p10"]), round(nh_rows["package"]["lab_p90"])) == (949, 2583)
    assert nh["lab_fingerprint"] == "34efe66165ffe25a"


def test_takeaways_endpoint_and_reproduce_recipe(tmp_path):
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(APP))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}"

    def post(payload):
        req = Request(base + "/api/takeaways", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=60) as resp:
            return resp.status, json.loads(resp.read())

    try:
        status, doc = post({"state": "PA", "reforms": {"tod": 0.5}})
        assert status == 200
        assert doc["reconciliation"]["rows"][0]["id"] == "baseline"
        recipe = doc["reproduce"]["recipe"]
        assert recipe == {"state": "PA", "reforms": {"tod": 0.5}}
        status, ct = post({"state": "CT"})
        assert ct["reconciliation"] is None and ct["takeaways"]
        with pytest.raises(HTTPError) as bad:
            post({"state": "ZZ"})
        assert bad.value.code == 400
    finally:
        server.shutdown()

    path = tmp_path / "stateframe-view.json"
    path.write_text(json.dumps(recipe), encoding="utf-8")
    assert cli_main(["view", "--recipe", str(path), "--out", str(tmp_path / "out")]) == 0
    rerun = json.loads((tmp_path / "out" / "view_PA.json").read_text(encoding="utf-8"))
    assert round(rerun["scenarios"]["combined"]["incremental_completions"]) == doc["reproduce"]["headline"]


def test_view_rejects_a_bad_recipe(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"state": "ZZ"}), encoding="utf-8")
    with pytest.raises(SystemExit):
        cli_main(["view", "--recipe", str(path), "--out", str(tmp_path)])
    path.write_text("[1, 2]", encoding="utf-8")
    with pytest.raises(SystemExit):
        cli_main(["view", "--recipe", str(path), "--out", str(tmp_path)])


def test_package_split_follows_partial_reform_weights():
    weights = {"adu": 0.5, "parking": 0.0}
    result = APP.simulate({"state": "PA", "reforms": weights})
    package = result["scenarios"]["combined"]["incremental_completions"]
    decomposition = result["decomposition"]
    assert decomposition["total"] == pytest.approx(package)
    assert sum(row["shapley"] for row in result["package_split"]["rows"]) == pytest.approx(package)
    assert decomposition["shapley"]["parking"] == pytest.approx(0.0)
    assert result["package_split"]["sum_of_homes"] == round(package)
    full = APP.simulate({"state": "PA"})["decomposition"]["shapley"]
    assert decomposition["shapley"]["adu"] < full["adu"]
    items = {item["id"]: item["text"] for item in takeaways(result, weights)}
    assert "below 100 percent" in items["interaction"]
    half = {"adu": 0.5}
    lead = takeaways(APP.simulate({"state": "PA", "reforms": half}), half)[0]["text"]
    assert lead.startswith("ADUs contribute the most to the package in Pennsylvania: 15,224 of 30,881 extra homes (49%)")

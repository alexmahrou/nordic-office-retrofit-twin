"""Test actual 2024 seasonal brightness and US-facing proposal units on the loopback app."""
import argparse
import csv
import io
import json
import math
from urllib.error import HTTPError
from urllib.request import ProxyHandler, build_opener

parser = argparse.ArgumentParser()
parser.add_argument("--port", type=int, default=8107)
url = f"http://127.0.0.1:{parser.parse_args().port}"
opener = build_opener(ProxyHandler({}))


def read(path):
    with opener.open(url + path, timeout=20) as r:
        return r.read()


def get(path):
    return json.loads(read(path))


def compare(scenario, season, expected_days):
    p = get("/api/plan?" + scenario)
    d = get("/api/timeseries?" + scenario + "&season=" + season)
    key = season + "Check"
    assert d["year"] == 2024 and d["timezone"] == "UTC" and d["unit"] == "kWh"
    assert d["season"] == season and len(d["dates"]) == expected_days
    assert len(d["dates"]) == len(set(d["dates"]))
    assert math.isclose(d["totalBlockedKwh"], p["metrics"][key], abs_tol=0.0001)
    assert math.isclose(d["totalBaselineKwh"], p["total"][key], abs_tol=0.0001)
    assert math.isclose(sum(d["blockedKwh"]), d["totalBlockedKwh"], abs_tol=.005)
    assert math.isclose(sum(d["baselineKwh"]), d["totalBaselineKwh"], abs_tol=.005)
    assert all(0 <= q <= b and math.isclose(b-q, v, abs_tol=.00011)
               for b, v, q in zip(d["baselineKwh"], d["blockedKwh"], d["proposedKwh"]))
    return d


summer = compare("budgetSqFt=861", "summer", 92)
winter = compare("budgetSqFt=861", "winter", 60)
unshaded = compare("budgetSqFt=0&scope=SE&level=Level_03", "summer", 92)
low = compare("budgetSqFt=269", "summer", 92)
assert summer["totalBlockedKwh"] > low["totalBlockedKwh"] > 0
assert summer["totalBaselineKwh"] == low["totalBaselineKwh"]
assert unshaded["baselineKwh"] == unshaded["proposedKwh"]
assert get("/api/plan?budgetSqFt=861") == get("/api/plan?budget=80")
assert get("/api/plan?budgetSqFt=269") == get("/api/plan?budget=25")
assert get("/api/plan?budgetSqFt=650")["budget"] < 650
cols = next(csv.DictReader(io.StringIO(read("/api/download?format=csv&budgetSqFt=861").decode("utf-8-sig"))))
assert "panel_sq_ft" in cols and "panel_m2" in cols and "depth_in" in cols
i = summer["dates"].index("2024-06-21")
day = get("/api/replay?budget=80&date=2024-06-21")
assert math.isclose(sum(day["baseline"]), summer["baselineKwh"][i], abs_tol=.02)
assert math.isclose(sum(day["blocked"]), summer["blockedKwh"][i], abs_tol=.02)
for path in ["/api/timeseries?season=unknown", "/api/plan?budget=80&budgetSqFt=861"]:
    try:
        get(path)
    except HTTPError as err:
        assert err.code == 400
    else:
        raise AssertionError("Invalid request wasn't rejected.")
assert b"Direct sun at windows" in read("/")
assert b"kBtu" in read("/solar-chart.js")
print("SERIES_PASS", len(summer["dates"]), len(winter["dates"]),
      round(low["totalBlockedKwh"], 3), round(summer["totalBlockedKwh"], 3))

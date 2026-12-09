"""Replay held-out daily energy at the studied apertures using hourly 2024 ERA5."""
import datetime as dt
import functools
import json
from pathlib import Path
import numpy as np
from precompute import incident, ray_weights, solar

ROOT = Path(__file__).resolve().parents[1]
MONTHS = {"summer": (6, 7, 8), "winter": (2, 3)}


@functools.lru_cache(maxsize=2)
def weather(season):
    if season not in MONTHS:
        raise ValueError("Choose summer or winter.")
    raw = json.loads((ROOT / "facade/era5-2024.json").read_text(encoding="utf-8-sig"))["hourly"]
    dates, s, dni, days = [], [], [], []
    for t, v in zip(raw["time"], raw["direct_normal_irradiance"]):
        midpoint = dt.datetime.fromisoformat(t) - dt.timedelta(minutes=30)
        if midpoint.year != 2024 or midpoint.month not in MONTHS[season]:
            continue
        day = midpoint.date().isoformat()
        if not dates or day != dates[-1]:
            dates.append(day)
        s.append(solar(midpoint))
        dni.append(max(0.0, v))
        days.append(len(dates) - 1)
    expected = {"summer": 92, "winter": 60}[season]
    if len(dates) != expected or len(days) != 24 * expected:
        raise ValueError("Incomplete held-out weather period.")
    return dates, np.array(s), np.array(dni), np.array(days)


class SeasonStudy:
    def __init__(self, windows):
        self.windows = windows

    @functools.lru_cache(maxsize=600)
    def base(self, season, tag):
        dates, s, dni, days = weather(season)
        w = self.windows[tag]
        n = s[:, :2] @ np.array(w["n"])
        wt = np.where((n > 0) & (s[:, 2] > 0), dni * n * w["w"] * w["h"] / 1000, 0)
        return np.bincount(days, weights=wt, minlength=len(dates))

    @functools.lru_cache(maxsize=800)
    def cut(self, season, tag, name, depth, tilt):
        dates, s, dni, days = weather(season)
        w = self.windows[tag]
        n = s[:, :2] @ np.array(w["n"])
        keep = (n > 0) & (s[:, 2] > 0) & (dni > 0)
        opt = next(o for o in w["options"] if (o["name"], o["depth"], o["tilt"]) == (name, depth, tilt))
        inc = incident(w, s, dni)
        return np.bincount(days[keep], weights=inc[-1] * ray_weights(w, opt, inc), minlength=len(dates))

    def run(self, season, plan):
        dates, _, _, _ = weather(season)
        selection = [w for w in self.windows.values()
                     if (plan["scope"] == "All" or plan["scope"] == w["aspect"])
                     and (plan["level"] == "All" or plan["level"] == w["level"])]
        existing = np.zeros(len(dates))
        blocked = np.zeros(len(dates))
        for w in selection:
            existing += self.base(season, w["tag"])
        for r in plan["rows"]:
            blocked += self.cut(season, r["tag"], r["name"], r["depth"], r["tilt"])
        if (len(selection) != plan["eligible"] or not np.isfinite(existing).all()
                or not np.isfinite(blocked).all() or np.any(blocked < 0) or np.any(blocked > existing + 1e-7)):
            raise ValueError("Daily energy validation failed.")
        key = season + "Check"
        if not (np.isclose(existing.sum(), plan["total"][key]) and
                np.isclose(blocked.sum(), plan["metrics"][key])):
            raise ValueError("Daily replay does not match the feasibility model.")
        # Normalize the payload once; derive proposed from the rounded series for exact browser parity.
        base, cut = existing.round(4), blocked.round(4)
        return dict(year=2024, timezone="UTC", season=season, unit="kWh",
                    source="ERA5 historical reanalysis via Open-Meteo",
                    dates=dates, baselineKwh=base.tolist(), blockedKwh=cut.tolist(),
                    proposedKwh=(base-cut).round(4).tolist(),
                    totalBaselineKwh=float(existing.sum()), totalBlockedKwh=float(blocked.sum()))

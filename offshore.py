# offshore wind in dk1 and germany, added to the results of capture.py and volume.py
# output and prices from entso-e, the same 12-month periods as the other two. weather years: hourly wind at 100 m
# at sea from open-meteo (era5), through the power curve of a vestas v164-8.0 mw. solar and onshore stay as they are

import os
import time

import numpy as np
import pandas as pd
import requests
from entsoe import EntsoePandasClient
from entsoe.exceptions import NoMatchingDataError

from areas import AREAS

SITES = {"DK1": [(55.50, 7.85), (56.35, 7.70)],                    # horns rev, thor
         "DE": [(54.00, 6.60), (54.50, 7.70), (54.80, 14.00)]}     # north sea (two), baltic
# kw at 3, 4, ..., 13 m/s, full power up to 25 m/s (open energy database turbine library, via windpowerlib)
SPEED = np.arange(3.0, 14.0)
POWER = np.array([91.8, 526.7, 1123.1, 2043.9, 3134.6, 4486.4, 6393.2, 7363.8, 7834.4, 8026.4, 8077.2]) / 8077.2
client = EntsoePandasClient(api_key=os.environ["ENTSOE_TOKEN"])

cols = ["offshore_rate", "offshore_rate_stop", "offshore_lost"]
windows = pd.read_csv("results/capture_windows.csv")
yearly = pd.read_csv("results/capture_yearly.csv")
START = pd.Timestamp("2019-01-01", tz="UTC")
END = pd.Timestamp(windows["end"].max(), tz="UTC") + pd.Timedelta(days=2)


def capture_offshore(g):
    # as in capture.py: output-weighted price over the average price, and with a stop at negative prices
    q = g["offshore"].dropna()
    if q.sum() <= 0 or len(q) < 0.95 * len(g):  # missing production
        return {c: np.nan for c in cols}
    p, on = g.loc[q.index, "price"], g.loc[q.index, "price"] >= 0
    return {"offshore_rate": (p * q).sum() / q.sum() / g["price"].mean(),
            "offshore_rate_stop": (p * q)[on].sum() / q[on].sum() / g["price"].mean(),
            "offshore_lost": q[~on].sum() / q.sum()}


def get(lat, lon, start, end, what):
    # open-meteo archive, as in get_weather.py
    params = {"latitude": lat, "longitude": lon, "start_date": start, "end_date": end,
              "wind_speed_unit": "ms", "timezone": "GMT", **what}
    for _ in range(80):
        try:
            r = requests.get("https://archive-api.open-meteo.com/v1/archive", params=params, timeout=300)
        except (requests.ConnectionError, requests.Timeout):  # open-meteo is sometimes slow
            time.sleep(60)
            continue
        if r.status_code == 429:  # free use is limited per minute, hour and day
            time.sleep(60)
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError("open-meteo: still not answering, run again later")


def actual(df):
    if isinstance(df, pd.DataFrame) and isinstance(df.columns, pd.MultiIndex):
        df = df.xs("Actual Aggregated", axis=1, level=-1)
    return df.squeeze("columns") if isinstance(df, pd.DataFrame) else df


def fetch(area):
    code = AREAS[area]["price"]
    p = pd.concat([client.query_day_ahead_prices(code, start=max(START, pd.Timestamp(f"{y}-01-01", tz="UTC")),
                                                 end=min(END, pd.Timestamp(f"{y + 1}-01-01", tz="UTC")))
                   for y in range(START.year, END.year + 1)])
    q = []
    for m in pd.date_range(START, END, freq="MS"):
        try:
            q.append(actual(client.query_generation(AREAS[area]["gen"], start=m, end=min(m + pd.offsets.MonthBegin(), END),
                                                    psr_type="B18")))
        except NoMatchingDataError:
            pass
    p, q = (x[~x.index.duplicated(keep="last")].resample("h").mean() for x in (p, pd.concat(q)))
    d = pd.DataFrame({"price": p, "offshore": q}).dropna(subset=["price"])
    d.index = d.index.tz_convert(AREAS[area]["tz"])
    return d


profile = pd.read_csv("results/capture_profile.csv", index_col="hour")
bins = pd.read_csv("results/capture_bins.csv")
for area in SITES:
    d = fetch(area)
    print(area, d["offshore"].count(), "hours of offshore output")
    for y, g in d.groupby(d.index.year):
        i = (yearly["area"] == area) & (yearly["year"] == y)
        yearly.loc[i, cols] = pd.Series(capture_offshore(g))[cols].to_numpy() if i.any() else np.nan
    for _, w in windows[windows["area"] == area].iterrows():
        g = d.loc[w["start"]:w["end"]]
        windows.loc[(windows["area"] == area) & (windows["window"] == w["window"]), cols] = \
            pd.Series(capture_offshore(g))[cols].to_numpy()
    if area == "DK1":  # the last 12 months, as for the other two
        w = windows[(windows["area"] == "DK1") & (windows["window"] == 1)].iloc[0]
        g = d.loc[w["start"]:w["end"]]
        profile["offshore"] = g.groupby(g.index.hour)["offshore"].mean().round(2)
        share = g["offshore"] / g["offshore"].max()
        b = g.groupby(pd.cut(share, [-0.01, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0]), observed=True)["price"]
        bins = pd.concat([bins[bins["tech"] != "offshore"], pd.DataFrame(
            [{"tech": "offshore", "output_from": k.left if k.left > 0 else 0, "output_to": k.right, "hours": len(v),
              "price": v.mean()} for k, v in b])])

# weather years
volume = pd.read_csv("results/volume_years.csv", index_col="year")
summary = pd.read_csv("results/volume_summary.csv", index_col="case")
for area, sites in SITES.items():
    power = []
    for lat, lon in sites:
        parts = [get(lat, lon, f"{y}-01-01", f"{min(y + 4, 2025)}-12-31", {"hourly": "wind_speed_100m"})["hourly"]
                 for y in range(1991, 2026, 5)]
        w = pd.concat([pd.DataFrame({"time": pd.to_datetime(j["time"]), "wind": j["wind_speed_100m"]}) for j in parts])
        v = w["wind"].to_numpy(dtype=float)
        power.append(pd.Series(np.where(v > 25, 0, np.interp(v, SPEED, POWER, left=0, right=1)),
                               index=w["time"]).groupby(w["time"].dt.year.to_numpy()).mean())
    y = pd.concat(power, axis=1).mean(axis=1)
    c = f"{area}_offshore"
    volume[c] = (y / y.mean()).round(4)
    summary.loc[c] = [volume[c].std(), volume[c].quantile(0.10), volume[c].median(), volume[c].min(), volume[c].max()]

windows.round(4).to_csv("results/capture_windows.csv", index=False)
yearly.round(4).to_csv("results/capture_yearly.csv", index=False)
profile.to_csv("results/capture_profile.csv")
bins.round(3).to_csv("results/capture_bins.csv", index=False)
volume.to_csv("results/volume_years.csv")
summary.round(4).to_csv("results/volume_summary.csv", index_label="case")
print(windows[["area", "window", "onshore_rate_stop", *cols]].round(3).to_string(index=False))
print(summary.round(3))

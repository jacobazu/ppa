# fair fixed price and risk of a 10-year ppa, 2027-2036, for a solar park and an onshore wind farm in each area,
# each producing 100 gwh in an average weather year. prices are nominal
# pay-as-produced: the buyer takes all output. baseload: the park delivers its average output every hour
# the park stops when the day-ahead price is negative, and the buyer doesn't pay for those hours
# selling ahead: a park without a ppa sells some mw as baseload for the coming years, at the expected price level

import itertools
import math
from pathlib import Path

import numpy as np
import pandas as pd

from areas import AREAS, TECH

VOLUME = 100_000                # mwh in an average weather year
YEARS = np.arange(2027, 2037)
INFLATION = 0.02                # the ecb's target
RATE = 1.035 * (1 + INFLATION) - 1  # finansministeriet's 3.5% real (noegletal, feb 2026) plus inflation
ALPHA = 0.05
N = 20_000
SEED = 1
# price level: settlement prices of baseload year futures, inputs/forwards.csv. dk1 also on energistyrelsen's
# outlook, soeb25 (final, 26 march 2026), table 7: kr/mwh in 2025 prices, 7.46 kr/eur
SOEB25 = np.array([580, 650, 570, 480, 460, 460, 440, 440, 440, 500]) / 7.46 * (1 + INFLATION) ** (YEARS - 2025)
SOURCES = ("price", "weather", "timing")    # what moves the income: price level, weather year, hourly pattern
T = len(YEARS)
LISTED = np.arange(T) < 3                   # 2027-2029, about as far as area forwards are listed
AHEAD = 3                                   # rolled: each year the year three ahead is sold, at the price expected then

forwards = pd.read_csv("inputs/forwards.csv")
windows = pd.read_csv("results/capture_windows.csv")
volume = pd.read_csv("results/volume_years.csv", index_col="year")
pl = pd.read_csv("results/price_level.csv", index_col="name")["value"]


def draws(seed):
    # the same random draws everywhere, so areas and cases can be compared
    rng = np.random.default_rng(seed)
    pick = rng.integers(3, size=(N, T))            # which 12-month period gives the hourly pattern
    weather = rng.integers(10 ** 6, size=(N, T))   # which weather year
    eps = np.zeros((N, T))
    u = np.zeros((N, T))                            # log price level around the expected level, ar(1)
    for k in range(T):
        eps[:, k] = rng.standard_normal(N)
        u[:, k] = (pl["phi"] * u[:, k - 1] if k else 0) + pl["sigma"] * eps[:, k]
    shock = np.exp(u - pl["sigma"] ** 2 * np.cumsum(pl["phi"] ** (2 * np.arange(T))) / 2)  # mean 1 every year
    return pick, weather, shock, eps


pick, weather, shock, eps = draws(SEED)
disc = (1 + RATE) ** -np.arange(1, T + 1)


def pv(x):
    return (x * disc).sum(axis=1)


def risk(x, **row):
    p5 = np.quantile(x, ALPHA)
    return {**row, "mean": x.mean(), "p5": p5, "var": x.mean() - p5, "es": x.mean() - x[x <= p5].mean()}


def simulate(level, pat, area, t, stop=True, trend=False, latest=False, on=SOURCES, d=None, wq=None):
    # one 10-year price, output and income path per row. on: the sources left to move, the others held at their
    # average. d: other random draws. wq: where in the weather years each year falls (0-1), for linked draws
    k0, wx, sh, _ = d or (pick, weather, shock, eps)
    w = volume[f"{area}_{t}"].dropna().to_numpy()
    rate = pat[f"{t}_rate_stop" if stop else f"{t}_rate"].to_numpy()
    kept = 1 - pat[f"{t}_lost"].to_numpy() if stop else np.ones(3)
    hours = pat["hours"].to_numpy()
    k = np.zeros_like(k0) if latest else k0
    if "timing" in on:
        r, kk, h = rate[k], kept[k], hours[k]
    else:  # the average of the three 12-month patterns
        r, kk, h = (np.full((N, T), x.mean()) for x in (rate, kept, hours))
    r = np.broadcast_to(r, (N, T)).copy()
    if trend:  # more cannibalisation: the capture rate falls 1 percentage point every year, my assumption
        r = r - 0.01 * np.arange(1, T + 1)
    price = level * sh if "price" in on else np.broadcast_to(level, (N, T))
    if "weather" not in on:
        wy = 1.0
    elif wq is not None:
        wy = np.sort(w)[np.minimum((wq * len(w)).astype(int), len(w) - 1)]
    else:
        wy = w[wx % len(w)]
    mwh = VOLUME * h / 8760 * wy * kk
    return price, h, mwh, price * r * mwh, VOLUME / 8760 * kept.mean()


def rolled(level, price):
    # the price each year is sold at when the year three ahead is sold every year: 2027-2029 at today's expected
    # level, a later year at its level expected three years before, from the ar(1) path so far
    phi, s2 = pl["phi"], pl["sigma"] ** 2
    c = s2 * np.cumsum(phi ** (2 * np.arange(T)))     # variance of u in each year
    u = np.log(price / level) + c / 2
    sold = np.broadcast_to(level, (N, T)).copy()
    for j in range(AHEAD, T):
        i = j - AHEAD
        sold[:, j] = level[j] * np.exp(phi ** AHEAD * u[:, i] - phi ** (2 * AHEAD) * c[i] / 2)  # mean is level[j]
    return sold


def incomes(level, pat, area, t, pap, mw=None, **kw):
    # the park's 10-year income, present value, million €, for each way of selling ahead. selling 1 mw baseload at
    # the expected level pays level - price in every hour, so it costs nothing on average. mw: the amounts sold,
    # worked out from these paths when not given (best amount: minimum variance, ederington 1979)
    price, h, mwh, merchant, flat = simulate(level, pat, area, t, **kw)
    m = pv(merchant)
    ahead = (level - price) * h
    f, f3 = pv(ahead), pv(ahead * LISTED)
    fr = pv((rolled(level, price) - price) * h) if "price" in kw.get("on", SOURCES) else np.zeros(N)
    if mw is None:
        mw = {"expected output": flat, "best amount": -np.cov(m, f)[0, 1] / f.var(ddof=1),
              "best amount 2027-2029": -np.cov(m, f3)[0, 1] / f3.var(ddof=1),
              "best amount rolled": -np.cov(m, fr)[0, 1] / fr.var(ddof=1),
              "capture rate rule": flat * pat[f"{t}_rate_stop"].mean()}  # known on day one, not fitted
    out = {"none": m, "expected output": m + mw["expected output"] * f, "best amount": m + mw["best amount"] * f,
           "best amount 2027-2029": m + mw["best amount 2027-2029"] * f3,
           "best amount rolled": m + mw["best amount rolled"] * fr,
           "capture rate rule": m + mw["capture rate rule"] * f, "ppa": pv(pap * mwh)}
    return {c: x / 1e6 for c, x in out.items()}, mw, flat


def shapley(v):
    # each source's part of the variance, from the variance with every combination of sources on. the parts add up
    out = {}
    for i in SOURCES:
        rest = [s for s in SOURCES if s != i]
        out[i] = sum(math.factorial(n) * math.factorial(len(rest) - n) / math.factorial(len(SOURCES))
                     * (v[frozenset(s) | {i}] - v[frozenset(s)])
                     for n in range(len(rest) + 1) for s in itertools.combinations(rest, n))
    return out


def linked(rho, seed):
    # weather years that go with the yearly price surprise: rho < 0 means windy or sunny years come with low prices
    z = rho * eps + np.sqrt(1 - rho ** 2) * np.random.default_rng(seed).standard_normal((N, T))
    return z.argsort(axis=0).argsort(axis=0) / N


cases = {a: forwards[forwards["area"] == a].set_index("year")["price"].reindex(YEARS).ffill().to_numpy()
         for a in AREAS}
cases["DK1 (SOEB25)"] = SOEB25
variants = {"keeps producing at negative prices": dict(stop=False),
            "capture rate 1 point lower each year": dict(trend=True),
            "only the last 12 months' pattern": dict(latest=True)}

# check: windy years with low prices. rho from dk1's yearly prices (residuals of the ar(1)) and the weather years'
# output in the same years
y = np.log(pd.read_csv("inputs/dk1_yearly.csv", index_col="year")["price"])
X = np.column_stack([np.ones(len(y) - 1), y.iloc[:-1].to_numpy()])
resid = pd.Series(y.iloc[1:].to_numpy() - X @ np.linalg.lstsq(X, y.iloc[1:].to_numpy(), rcond=None)[0], y.index[1:])
rho = {t: np.corrcoef(resid, volume.loc[resid.index, f"DK1_{t}"])[0, 1] for t in TECH}
other = draws(SEED + 1)

inputs, prices, risks, hedges, splits, sens, sample, checks, costs = [], [], [], [], [], [], {}, [], []
for case, level in cases.items():
    area = case.split()[0]
    pat = windows[windows["area"] == area].sort_values("window")
    for t in TECH:
        if f"{t}_rate_stop" not in pat or pat[f"{t}_rate_stop"].isna().any():
            print(f"{case} {t}: no production data, skipped")
            continue
        price, h, mwh, merchant, flat = simulate(level, pat, area, t)
        pap = pv(merchant).mean() / pv(mwh).mean()
        base = pv(price * flat * h).mean() / pv(flat * h).mean()
        # split as in chatziandreou and karbach (2026): price level + profile + price-volume covariance
        q = mwh.mean(axis=0)
        level_part = (disc * level * q).sum() / (disc * q).sum()
        profile_part = (disc * level * (merchant / price).mean(axis=0)).sum() / (disc * q).sum() - level_part
        inputs.append({"case": case, "tech": t, "price_level": level.mean(),
                       "capture_rate": pat[f"{t}_rate_stop"].mean(), "output_lost_negative": pat[f"{t}_lost"].mean()})
        prices.append({"case": case, "tech": t, "baseload_price": base, "pap_price": pap, "pap_share": pap / base,
                       "level_part": level_part, "profile_part": profile_part,
                       "covariance_part": pap - level_part - profile_part})

        m = 1e6
        park = {"merchant": pv(merchant), "pay-as-produced": pv(pap * mwh),
                "baseload": pv(base * flat * h + merchant - price * flat * h)}
        buyer = {"pay-as-produced": pv(merchant - pap * mwh), "baseload": pv((price - base) * flat * h)}
        risks += [risk(v / m, case=case, tech=t, contract=c, side="park") for c, v in park.items()]
        risks += [risk(v / m, case=case, tech=t, contract=c, side="buyer") for c, v in buyer.items()]
        if case == "DK1":
            sample.update({f"{t}_{c}": v[:4000] / m for c, v in park.items()})

        # selling ahead, and what is left: each source switched off in all 8 combinations, shared out by shapley
        full, mw, _ = incomes(level, pat, area, t, pap)
        sd0 = full["none"].std()
        var = {frozenset(s): {c: x.var() for c, x in incomes(level, pat, area, t, pap, mw, on=s)[0].items()}
               for n in range(len(SOURCES) + 1) for s in itertools.combinations(SOURCES, n)}
        for c, x in full.items():
            hedges.append({**risk(x, case=case, tech=t, hedge=c), "mw": mw.get(c, np.nan), "output_mw": flat,
                           "std": x.std(), "cut": 1 - x.std() / sd0})
            part = shapley({s: v[c] for s, v in var.items()})
            splits.append({"case": case, "tech": t, "hedge": c, **{s: part[s] / x.var() for s in SOURCES}})
        # a forward below the expected price: each €/mwh below costs the mw sold times the hours, in the years sold.
        # shortfall: how far a bad case falls below doing nothing's average; break-even: the discount where
        # selling ahead stops doing better than nothing in a bad case
        _, h, _, _, _ = simulate(level, pat, area, t)
        unit = {c: mw[c] * pv(h * (LISTED if c == "best amount 2027-2029" else 1)) / 1e6 for c in mw}
        short = {c: lambda d, c=c: full["none"].mean() - np.quantile(full[c] - d * unit[c], ALPHA) for c in mw}
        for c in mw:
            grid = np.arange(0, 60.01, 0.5)
            gap = np.array([short[c](d) for d in grid]) - risk(full["none"])["var"]
            even = np.interp(0, gap, grid) if gap[-1] > 0 else np.nan
            costs += [{"case": case, "tech": t, "hedge": c, "discount": d, "shortfall": short[c](d),
                       "cost": d * unit[c].mean(), "break_even": even} for d in range(0, 41, 2)]
        # checks: another seed, and for dk1 windy years linked with low prices
        alt, _, _ = incomes(level, pat, area, t, pap, d=other)
        checks += [{"case": case, "tech": t, "check": "other seed", "hedge": c, "bad": risk(x)["var"],
                    "cut": 1 - x.std() / alt["none"].std()} for c, x in alt.items()]
        if case == "DK1":
            lk, lk_mw, _ = incomes(level, pat, area, t, pap, wq=linked(rho[t], SEED + 2))
            checks += [{"case": case, "tech": t, "check": "linked", "hedge": c, "bad": risk(x)["var"],
                        "cut": 1 - x.std() / lk["none"].std(), "mw": lk_mw.get(c, np.nan), "rho": rho[t],
                        "years": len(resid)} for c, x in lk.items()]

        sens.append({"case": case, "tech": t, "variant": "main case", "pap_price": pap})
        for name, kw in variants.items():
            _, _, mwh_v, merchant_v, _ = simulate(level, pat, area, t, **kw)
            sens.append({"case": case, "tech": t, "variant": name, "pap_price": pv(merchant_v).mean() / pv(mwh_v).mean()})

Path("results").mkdir(exist_ok=True)
pd.DataFrame([{"case": c, "year": y, "price": x} for c, lv in cases.items() for y, x in zip(YEARS, lv)]).round(2).to_csv(
    "results/ppa_levels.csv", index=False)
for name, rows in [("inputs", inputs), ("prices", prices), ("risk", risks), ("hedge", hedges),
                   ("hedge_split", splits), ("hedge_checks", checks), ("hedge_cost", costs), ("sensitivity", sens)]:
    pd.DataFrame(rows).round(4).to_csv(f"results/ppa_{name}.csv", index=False)
pd.DataFrame(sample).round(3).to_csv("results/ppa_dk1_sample.csv", index=False)
print(pd.DataFrame(prices).round(2).to_string(index=False))
print(pd.DataFrame(sens).pivot_table(index=["case", "tech"], columns="variant", values="pap_price").round(1))
hd = pd.DataFrame(hedges)
print(hd.pivot_table(index=["case", "tech"], columns="hedge", values="var", sort=False).round(2).to_string())
print(hd.pivot_table(index=["case", "tech"], columns="hedge", values="cut", sort=False).round(3).to_string())
ck = pd.DataFrame(checks).merge(hd[["case", "tech", "hedge", "cut"]], on=["case", "tech", "hedge"], suffixes=("", "_main"))
print("largest change in a cut with another seed, points:",
      round(100 * (ck[ck["check"] == "other seed"]["cut"] - ck[ck["check"] == "other seed"]["cut_main"]).abs().max(), 2))
print(ck[ck["check"] == "linked"][["tech", "hedge", "rho", "cut", "cut_main", "mw"]].round(3).to_string(index=False))
print(pd.DataFrame(splits).query("case == 'DK1'").round(3).to_string(index=False))
print(pd.DataFrame(costs).query("discount == 0").pivot_table(index=["case", "tech"], columns="hedge", values="break_even", sort=False).round(1).to_string())

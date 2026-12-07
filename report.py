# the case study as one static page: docs/index.html, built from the files in results/ and inputs/

import shutil
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from areas import AREAS

INK, GREY, LINE, GRID = "#1f2328", "#6b7280", "#e5ddd3", "#f1ebe4"
SOLAR, WIND, OFFSHORE = "#f59e0b", "#0ea5e9", "#1e3a8a"
AREA_COLOR = {"DK1": "#c2410c", "SE3": "#0ea5e9", "FI": "#16a34a", "DE": "#6b7280"}
NAME = {"DK1": "DK1", "SE3": "SE3", "FI": "Finland", "DE": "Germany", "DK1 (SOEB25)": "DK1, Energistyrelsen's outlook"}
TECH = {"solar": "Solar", "onshore": "Onshore wind", "offshore": "Offshore wind"}
PANELS = ["onshore", "offshore", "solar"]  # dk1 charts
# selling ahead: the six choices, and what causes the risk that is left
HOW = {"none": "Do nothing", "expected output": "Sell all", "best amount": "Best amount",
       "best amount 2027-2029": "2027-2029 only", "best amount rolled": "3 years ahead, every year", "ppa": "PPA"}
AXIS = {"none": "Do<br>nothing", "expected output": "Sell all<br>ahead", "best amount": "Best<br>amount",
        "best amount 2027-2029": "Best amount,<br>2027-2029", "best amount rolled": "3 years ahead,<br>every year",
        "ppa": "PPA"}
SOURCE = {"price": ("Price level", "#9a3412"), "weather": ("Weather", "#0f766e"), "timing": ("Timing", "#a8a29e")}
FONT = "system-ui, -apple-system, Segoe UI, Roboto, Helvetica Neue, Arial, sans-serif"
PLOTLY_JS = "https://cdn.jsdelivr.net/npm/plotly.js-dist-min@4.1.1/plotly.min.js"

prices = pd.read_csv("results/ppa_prices.csv")
inputs = pd.read_csv("results/ppa_inputs.csv")
risk = pd.read_csv("results/ppa_risk.csv")
hedge = pd.read_csv("results/ppa_hedge.csv")
split = pd.read_csv("results/ppa_hedge_split.csv")
checks = pd.read_csv("results/ppa_hedge_checks.csv")
cost = pd.read_csv("results/ppa_hedge_cost.csv")
sens = pd.read_csv("results/ppa_sensitivity.csv")
sample = pd.read_csv("results/ppa_dk1_sample.csv")
yearly = pd.read_csv("results/capture_yearly.csv")
windows = pd.read_csv("results/capture_windows.csv")
profile = pd.read_csv("results/capture_profile.csv")
bins = pd.read_csv("results/capture_bins.csv")
volume = pd.read_csv("results/volume_summary.csv", index_col="case")
pl = pd.read_csv("results/price_level.csv", index_col="name")["value"]
levels = pd.read_csv("results/ppa_levels.csv")
data_to = windows["end"].max()
fwd_date = pd.read_csv("inputs/forwards.csv")["trade_date"].iloc[0]
cases = list(prices["case"].unique())


def chart(fig, height=340, top=10, legend=-0.18):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=top, b=10), font=dict(family=FONT, color=GREY, size=12),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", hovermode="x unified",
                      legend=dict(orientation="h", x=0, y=legend, font=dict(color=INK)))
    fig.update_xaxes(showgrid=False, linecolor=LINE)
    fig.update_yaxes(gridcolor=GRID, zerolinecolor=LINE)
    return fig.to_html(full_html=False, include_plotlyjs=False, config=dict(displayModeBar=False, responsive=True))


def table(head, rows, left=1):
    h = "".join(f"<th{' class=n' if i >= left else ''}>{x}</th>" for i, x in enumerate(head))
    b = "".join("<tr>" + "".join(f"<td{' class=n' if i >= left else ''}>{x}</td>" for i, x in enumerate(r)) + "</tr>"
                for r in rows)
    return f"<div class='scroll'><table><tr>{h}</tr>{b}</table></div>"


def lv(case, year):
    return levels[(levels["case"] == case) & (levels["year"] == year)]["price"].iloc[0]


def where(x, lo, hi):
    return "below" if x < lo else "above" if x > hi else "inside"


def p(case, tech, col="pap_price"):
    r = prices[(prices["case"] == case) & (prices["tech"] == tech)]
    return r[col].iloc[0] if len(r) else float("nan")


def v(case, tech, contract, side, col="var"):
    r = risk[(risk["case"] == case) & (risk["tech"] == tech) & (risk["contract"] == contract) & (risk["side"] == side)]
    return r[col].iloc[0]


def win(area, k, col):
    return windows[(windows["area"] == area) & (windows["window"] == k)][col].iloc[0]


def cap(area, year, col):
    r = yearly[(yearly["area"] == area) & (yearly["year"] == year)]
    return r[col].iloc[0] if len(r) else float("nan")


def h(case, tech, how, col="var"):
    return hedge[(hedge["case"] == case) & (hedge["tech"] == tech) & (hedge["hedge"] == how)][col].iloc[0]


def part(case, tech, how, source):
    return split[(split["case"] == case) & (split["tech"] == tech) & (split["hedge"] == how)][source].iloc[0]


# charts
fig = go.Figure()
for t, color in [("solar", SOLAR), ("onshore", WIND), ("offshore", OFFSHORE)]:
    fig.add_trace(go.Bar(x=[NAME[c] for c in cases], y=[p(c, t) for c in cases], name=f"{TECH[t]}, pay-as-produced",
                         marker=dict(color=color, cornerradius=4)))
fig.add_trace(go.Scatter(x=[NAME[c] for c in cases], y=[p(c, "onshore", "baseload_price") for c in cases],
                         name="Baseload", mode="markers",
                         marker=dict(color=INK, symbol="line-ew-open", size=40, line=dict(width=3))))
fig.update_yaxes(ticksuffix=" €")
price_chart = chart(fig, 360)

fig = go.Figure()
for c in [*AREAS, "DK1 (SOEB25)"]:
    f = levels[levels["case"] == c]
    fig.add_trace(go.Scatter(x=f["year"], y=f["price"], name=NAME[c], mode="lines+markers",
                             line=dict(color=AREA_COLOR[c.split()[0]], width=2.5, dash="dash" if c not in AREAS else None)))
fig.update_yaxes(ticksuffix=" €", rangemode="tozero")
level_chart = chart(fig)

# dk1, last 12 months: an average day, and the price by how much solar or wind was producing
fig = go.Figure()
fig.add_trace(go.Scatter(x=profile["hour"], y=profile["solar"], name="Solar output", yaxis="y2", mode="lines",
                         line=dict(color=SOLAR, width=0, shape="spline"), fill="tozeroy",
                         fillcolor="rgba(245,158,11,0.3)", hovertemplate="%{y:.0f} MW"))
fig.add_trace(go.Scatter(x=profile["hour"], y=profile["onshore"], name="Onshore wind output", yaxis="y2",
                         mode="lines", line=dict(color=WIND, width=2.5, shape="spline", dash="dot"),
                         hovertemplate="%{y:.0f} MW"))
fig.add_trace(go.Scatter(x=profile["hour"], y=profile["offshore"], name="Offshore wind output", yaxis="y2",
                         mode="lines", line=dict(color=OFFSHORE, width=2.5, shape="spline", dash="dash"),
                         hovertemplate="%{y:.0f} MW"))
fig.add_trace(go.Scatter(x=profile["hour"], y=profile["price"], name="Price", mode="lines",
                         line=dict(color=INK, width=3, shape="spline"), hovertemplate="%{y:.0f} €/MWh"))
fig.update_layout(yaxis=dict(ticksuffix=" €", rangemode="tozero"),
                  yaxis2=dict(overlaying="y", side="right", showgrid=False, ticksuffix=" MW", rangemode="tozero",
                              tickmode="auto", nticks=4))
fig.update_xaxes(tickvals=list(range(0, 24, 3)), ticktext=[f"{x:02d}:00" for x in range(0, 24, 3)])
day_chart = chart(fig, 320)

fig = go.Figure()
for t, color in [("solar", SOLAR), ("onshore", WIND), ("offshore", OFFSHORE)]:
    b = bins[bins["tech"] == t]
    fig.add_trace(go.Scatter(x=[f"{100 * a:.0f}-{z:.0%}" for a, z in zip(b["output_from"], b["output_to"])], y=b["price"],
                             name=TECH[t], mode="lines+markers", line=dict(color=color, width=3),
                             hovertemplate="%{y:.0f} €/MWh"))
fig.add_hline(y=win("DK1", 1, "baseload"), line=dict(color=GREY, dash="dot"))
fig.update_yaxes(ticksuffix=" €", rangemode="tozero")
bin_chart = chart(fig, 320)

cap_charts = {}
for t in TECH:
    fig = go.Figure()
    for a in AREAS:
        c = yearly[(yearly["area"] == a) & (yearly["hours"] > 8700)].dropna(subset=[f"{t}_rate"])
        c = c.iloc[1:] if len(c) and c["year"].iloc[0] > yearly["year"].min() else c  # a fleet's first year is tiny
        fig.add_trace(go.Scatter(x=c["year"], y=100 * c[f"{t}_rate"], name=NAME[a], mode="lines+markers",
                                 line=dict(color=AREA_COLOR[a], width=2.5)))
    fig.add_hline(y=100, line=dict(color=LINE))
    fig.update_yaxes(ticksuffix="%")
    cap_charts[t] = chart(fig, 300)

fig = go.Figure()
for a in AREAS:
    c = yearly[(yearly["area"] == a) & (yearly["hours"] > 8700)]
    fig.add_trace(go.Bar(x=c["year"], y=100 * c["negative_hours"], name=NAME[a], marker=dict(color=AREA_COLOR[a])))
fig.update_yaxes(ticksuffix="%")
negative_chart = chart(fig, 300)

fig = go.Figure()
for c, color, name in [("merchant", "#9ca3af", "No PPA"), ("pay-as-produced", WIND, "Pay-as-produced"),
                       ("baseload", "#c2410c", "Baseload")]:
    fig.add_trace(go.Histogram(x=sample[f"onshore_{c}"], name=name, marker=dict(color=color), opacity=0.6,
                               nbinsx=80, histnorm="probability"))
fig.update_layout(barmode="overlay", hovermode=False)
fig.update_xaxes(title_text="What the onshore wind farm earns over 10 years, million €, present value")
fig.update_yaxes(showticklabels=False)
risk_hist = chart(fig, 340)

# selling ahead, dk1: how bad a bad case is for each choice, split by what causes it
fig = make_subplots(rows=1, cols=3, shared_yaxes=True, horizontal_spacing=0.03,
                    subplot_titles=[TECH[t] for t in PANELS])
for i, t in enumerate(PANELS, start=1):
    for s, (name, color) in SOURCE.items():
        fig.add_trace(go.Bar(x=[AXIS[k] for k in HOW], y=[h("DK1", t, k) * part("DK1", t, k, s) for k in HOW],
                             name=name, legendgroup=s, showlegend=i == 1,
                             marker=dict(color=color, line=dict(color="#ffffff", width=1)),
                             hovertemplate=f"{name}: %{{y:.1f}} million €<extra></extra>"), row=1, col=i)
    fig.add_trace(go.Scatter(x=[AXIS[k] for k in HOW], y=[h("DK1", t, k) for k in HOW], mode="text",
                             text=[f"{h('DK1', t, k):.1f}" for k in HOW], textposition="top center",
                             textfont=dict(color=INK), showlegend=False, hoverinfo="skip"), row=1, col=i)
fig.update_layout(barmode="stack")
fig.update_yaxes(range=[0, 1.15 * max(h("DK1", t, "none") for t in TECH)])
fig.update_yaxes(title_text="million €", row=1, col=1)
ahead_chart = chart(fig, 440, top=36, legend=-0.4)  # room for the titles and the turned labels

# selling ahead below the expected price, dk1: the bad case as the discount grows
SOLD = {"expected output": "#a8a29e", "best amount": "#9a3412", "best amount 2027-2029": "#0f766e",
        "best amount rolled": "#1d4ed8"}
fig = make_subplots(rows=1, cols=3, shared_yaxes=True, horizontal_spacing=0.06,
                    subplot_titles=[TECH[t] for t in PANELS])
for i, t in enumerate(PANELS, start=1):
    for k, color in SOLD.items():
        c = cost[(cost["case"] == "DK1") & (cost["tech"] == t) & (cost["hedge"] == k)]
        fig.add_trace(go.Scatter(x=c["discount"], y=c["shortfall"], name=HOW[k], legendgroup=k, showlegend=i == 1,
                                 mode="lines", line=dict(color=color, width=2.5),
                                 hovertemplate=f"{HOW[k]}: %{{y:.1f}} million €<extra></extra>"), row=1, col=i)
    fig.add_hline(y=h("DK1", t, "none"), line=dict(color=GREY, dash="dot"), row=1, col=i)
fig.update_xaxes(title_text="discount, €/MWh")
fig.update_yaxes(title_text="million €", rangemode="tozero", row=1, col=1)
cost_chart = chart(fig, 380, top=36)


def ce(case, tech, how, col="break_even"):
    r = cost[(cost["case"] == case) & (cost["tech"] == tech) & (cost["hedge"] == how) & (cost["discount"] == 2)]
    return r[col].iloc[0]


# tables
def pp(c, t):
    return f"{p(c, t):.1f} ({p(c, t, 'pap_share'):.0%})" if p(c, t) == p(c, t) else "-"


def pc(x, f=".0%"):
    return f"{x:{f}}" if x == x else "-"


price_table = table(["", "Price level", "Baseload", "Solar", "Onshore wind", "Offshore wind"], [
    [NAME[c], f"{inputs[inputs['case'] == c]['price_level'].iloc[0]:.1f}", f"{p(c, 'onshore', 'baseload_price'):.1f}",
     pp(c, "solar"), pp(c, "onshore"), pp(c, "offshore")] for c in cases])
window_table = table(["", "Negative hours", "Solar", "Onshore wind", "Offshore wind", "Output at negative prices: solar",
                      "onshore", "offshore"], [
    [NAME[a], f"{win(a, 1, 'negative_hours'):.1%}", *[pc(win(a, 1, f"{t}_rate_stop")) for t in TECH],
     *[pc(win(a, 1, f"{t}_lost")) for t in TECH]] for a in AREAS])
split_table = table(["", "Technology", "Forward", "Profile", "Covariance", "Fair price"], [
    [NAME[r.case], TECH[r.tech], f"{r.level_part:.1f}", f"{r.profile_part:.1f}", f"{r.covariance_part:.1f}",
     f"{r.pap_price:.1f}"] for r in prices.itertuples() if r.case in AREAS], left=2)
variants = ["main case", "only the last 12 months' pattern", "keeps producing at negative prices",
            "capture rate 1 point lower each year"]
s = sens.pivot_table(index=["case", "tech"], columns="variant", values="pap_price")
sens_table = table(["", "Technology", "Main case", "Last 12 months only", "No stop at negative prices",
                    "1 point lower a year"], [
    [NAME[c], TECH[t]] + [f"{s.loc[(c, t), x]:.1f}" for x in variants]
    for c in cases for t in TECH if (c, t) in s.index], left=2)
risk_table = table(["", "Technology", "Park, no PPA", "Park, pay-as-produced", "Park, baseload",
                    "Buyer, pay-as-produced", "Buyer, baseload"], [
    [NAME[a], TECH[t], f"{v(a, t, 'merchant', 'park'):.1f}", f"{v(a, t, 'pay-as-produced', 'park'):.1f}",
     f"{v(a, t, 'baseload', 'park'):.1f}", f"{v(a, t, 'pay-as-produced', 'buyer'):.1f}",
     f"{v(a, t, 'baseload', 'buyer'):.1f}"]
    for a in AREAS for t in TECH if ((risk["case"] == a) & (risk["tech"] == t)).any()], left=2)
ahead_table = table(["", "Technology", *HOW.values(), "Best amount sold"], [
    [NAME[a], TECH[t], *[f"{h(a, t, k):.1f}" for k in HOW],
     f"{h(a, t, 'best amount', 'mw'):.1f} of {h(a, t, 'none', 'output_mw'):.1f} MW"]
    for a in AREAS for t in TECH if ((hedge["case"] == a) & (hedge["tech"] == t)).any()], left=2)
volume_table = table(["", "Technology", "Year-to-year spread", "P90 year", "Worst of 35"], [
    [NAME[a], TECH[t], f"{volume.loc[f'{a}_{t}', 'std']:.1%}", f"{volume.loc[f'{a}_{t}', 'p90']:.0%}",
     f"{volume.loc[f'{a}_{t}', 'worst']:.0%}"] for t in PANELS for a in AREAS if f"{a}_{t}" in volume.index], left=2)

def spread(t):
    # the year-to-year spread across the four areas, from volume_summary.csv
    x = volume.loc[[f"{a}_{t}" for a in AREAS if f"{a}_{t}" in volume.index], "std"]
    return f"{100 * x.min():.1f}-{100 * x.max():.1f}%"


dk = {t: p("DK1", t) for t in TECH}
mw = {t: h("DK1", t, "best amount", "mw") for t in TECH}
out = {t: h("DK1", t, "none", "output_mw") for t in TECH}
capture = {t: inputs[(inputs["case"] == "DK1") & (inputs["tech"] == t)]["capture_rate"].iloc[0] for t in TECH}
left = part("DK1", "onshore", "best amount", "weather") + part("DK1", "onshore", "best amount", "timing")
ppa_left = "the weather" if part("DK1", "onshore", "ppa", "weather") > 0.5 else "the weather and the timing"
lk = checks[(checks["check"] == "linked") & (checks["tech"] == "onshore")].set_index("hedge")
link = {"rho": lk.loc["best amount", "rho"], "years": lk.loc["best amount", "years"],
        "cut": 1 - lk.loc["best amount", "bad"] / lk.loc["none", "bad"]}
cut_best = 1 - h("DK1", "onshore", "best amount") / h("DK1", "onshore", "none")
rule = {"mw": h("DK1", "onshore", "capture rate rule", "mw"), "bad": h("DK1", "onshore", "capture rate rule"),
        "link": lk.loc["capture rate rule", "bad"], "link_best": lk.loc["best amount", "bad"],
        "link_mw": lk.loc["best amount", "mw"]}
alt = {t: p("DK1 (SOEB25)", t) for t in TECH}
level = {c: inputs[inputs["case"] == c]["price_level"].iloc[0] for c in inputs["case"].unique()}
nordic = levels[levels["case"].isin(["SE3", "FI"])]["price"]
neg_share = {a: win(a, 1, "negative_hours") for a in AREAS}
# sources: a small number in the text, the list at the end, numbered in the order they first come up
SOURCES = {
    "soeb25": "Energistyrelsen (2026). <i>Samfundsøkonomiske beregningsforudsætninger for energipriser og "
              "emissioner 2025</i> (SØB25), table 7.",
    "euronext": f"Euronext. Nordic power futures, system price and EPADs, settlement prices on {fwd_date}.",
    "eex": f"EEX. German power futures, settlement prices on {fwd_date}.",
    "hirth": "Hirth, L. (2013). The market value of variable renewables. <i>Energy Economics</i>, 38.",
    "entsoe": '<a href="https://transparency.entsoe.eu">ENTSO-E Transparency Platform</a>: day-ahead prices and '
              "production.",
    "eds": '<a href="https://www.energidataservice.dk">Energi Data Service</a> (Energinet): DK1 prices 2000-2018.',
    "lucia": "Lucia, J. J. and Schwartz, E. S. (2002). Electricity prices and power derivatives: evidence from the "
             "Nordic Power Exchange. <i>Review of Derivatives Research</i>.",
    "chatzi": "Chatziandreou, K. and Karbach, S. (2026). Pricing and semi-static hedging of green pay-as-produced power "
              'purchase agreements. <a href="https://arxiv.org/abs/2607.27814">arXiv:2607.27814</a>.',
    "ederington": "Ederington, L. H. (1979). The hedging performance of the new futures markets. "
                  "<i>Journal of Finance</i>.",
    "shapley": "Shapley, L. S. (1953). A value for n-person games. In <i>Contributions to the Theory of Games II</i>.",
    "era5": "Hersbach, H. et al. (2020). The ERA5 global reanalysis. <i>Quarterly Journal of the Royal "
            'Meteorological Society</i>. Through <a href="https://open-meteo.com">Open-Meteo</a>, CC BY 4.0.',
    "staffell": "Staffell, I. and Pfenninger, S. (2016). Using bias-corrected reanalysis to simulate current and "
                "future wind power output. <i>Energy</i>.",
    "pexapark": 'Pexapark (April 2025). <a href="https://pexapark.com/blog/prmc-denmark-shows-widening-gap-between-'
                'bid-prices/">PRMC Denmark shows widening gap between bid prices</a>.',
    "qorbanian": "Qorbanian, R., Löhndorf, N. and Wozabal, D. (2024). Valuation of power purchase agreements for "
                 'corporate renewable energy procurement. <a href="https://arxiv.org/abs/2403.08846">'
                 "arXiv:2403.08846</a>.",
    "fm": "Finansministeriet (2026). <i>Nøgletal</i>, February 2026.",
    "ens_offshore": 'Energistyrelsen (2025). <a href="https://ens.dk/en/press/danish-energy-agency-opens-tenders-three-'
                    'new-danish-offshore-wind-farms">Danish Energy Agency opens tenders for three new Danish offshore '
                    "wind farms</a>.",
}
order = []


def ref(*keys):
    for k in keys:
        if k not in order:
            order.append(k)
    links = ",".join(f'<a href="#r{order.index(k) + 1}">{order.index(k) + 1}</a>' for k in keys)
    return f"<sup>{links}</sup>"


HOW_ORDER = ["fair", "level", "capture", "paths", "bad", "best", "cost", "weather"]  # the order they come up on the page


def how(k):
    # a letter, so it isn't mistaken for a source number
    return f'<sup><a href="#how-{k}">{"abcdefgh"[HOW_ORDER.index(k)]}</a></sup>'


def ref_list():
    return "\n".join(f'<li id="r{i}">{SOURCES[k]}</li>' for i, k in enumerate(order, 1))


html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PPA pricing in four areas</title>
<script src="{PLOTLY_JS}"></script>
<style>
  body {{ margin: 0; background: #ffffff; color: {INK}; font: 16px/1.65 {FONT}; }}
  header {{ border-bottom: 1px solid #e7e5e4; padding: 12px 20px; display: flex; flex-wrap: wrap; gap: 8px 22px;
           font-size: 14px; }}
  header a {{ color: {GREY}; text-decoration: none; }}
  header a:hover {{ color: {INK}; }}
  main {{ max-width: 860px; margin: 0 auto; padding: 24px 16px 48px; }}
  h1 {{ font-size: 28px; font-weight: 600; line-height: 1.25; margin: 8px 0 4px; }}
  h2 {{ font-size: 20px; font-weight: 600; margin: 44px 0 6px; }}
  .by {{ color: {GREY}; font-size: 14px; margin-bottom: 20px; }}
  .card {{ margin: 14px 0 26px; }}
  .scroll {{ overflow-x: auto; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 14px; }}
  th, td {{ text-align: left; padding: 6px 10px 6px 0; border-bottom: 1px solid #e7e5e4; white-space: nowrap; }}
  th {{ color: {GREY}; font-weight: 500; font-size: 13px; }}
  .n {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .note {{ color: {GREY}; font-size: 14px; margin: 6px 0 2px; }}
  a {{ color: #9a5b06; text-underline-offset: 2px; }}
  ul {{ padding-left: 20px; }}
  li {{ margin-bottom: 4px; }}
  sup {{ font-size: 11px; line-height: 0; }}
  sup a {{ text-decoration: none; }}
  .refs {{ color: {GREY}; font-size: 14px; }}
  .note a {{ white-space: nowrap; }}
</style>
</head>
<body>
<header><a href="https://jacobazu.github.io/">jacobazu.github.io</a><a href="https://github.com/jacobazu/ppa">Code</a>
<a href="method.pdf">Methods (PDF)</a></header>
<main>
<h1>What is a fair price for a 10-year solar or wind PPA?</h1>
<div class="by">DK1, SE3, Finland and Germany. Jacob Qazizada, {date.today():%B %Y}. Prices and production up to
{data_to}, forward prices from {fwd_date}.</div>

<p>Most new wind and solar in the Nordics is built on a power purchase agreement, a PPA. The park sells its power to a
buyer at a fixed price for ten years or more, so it has a known income to borrow against. The buyer, often a large
company or a utility, gets power at a known price.</p>
<p>I wanted to know what a fair fixed price is, and what each side is really taking on. The setup:</p>
<ul>
<li>A solar park, an onshore wind farm and, in DK1 and Germany, an offshore wind farm, each producing 100 GWh in an
average year. That is roughly 29 MW of wind or
69 MW of solar in Denmark.</li>
<li>A 10-year contract, 2027 to 2036, priced in four bidding zones: DK1 (western Denmark), SE3 (Stockholm), Finland and
Germany.</li>
<li>Two contract types. Pay-as-produced: the buyer takes whatever the park produces. Baseload: the park delivers the
same amount every hour and buys at the day-ahead price whenever it produces less.</li>
<li>Fair means both sides expect to come out even. Real contracts add a risk premium, balancing costs and the value of
guarantees of origin. I leave those out, so real prices should be somewhat lower than mine.</li>
</ul>

<h2>The answer</h2>
<div class="card">{price_table}<p class="note">€/MWh, nominal, averaged over 2027-2036. In brackets: the share of the
baseload price. Price level: the yearly level shown below, averaged over the same years.{how('fair')}</p></div>
<div class="card">{price_chart}</div>
<p>In DK1 a fair pay-as-produced price{how('fair')} is {dk['onshore']:.0f} €/MWh for wind and {dk['solar']:.0f} €/MWh for solar.
A baseload contract would be {p('DK1', 'onshore', 'baseload_price'):.0f}. The gap is what the park's timing costs:
it produces when everyone like it produces, and those hours are cheap. Solar loses more than wind everywhere except
Finland, where years of fast wind building have made wind the cheap kind of power.</p>
<p>Offshore wind gets {dk['offshore']:.0f} €/MWh in DK1 and {p('DE', 'offshore'):.0f} in Germany. It produces more
evenly than the onshore fleet, so less of its output falls in the cheapest hours. New Danish offshore farms get their
fixed price from the state instead, through a two-sided contract for difference{ref('ens_offshore')}. The offshore
column shows what the same output would be worth in a PPA.</p>
<p>The price level matters a lot. With Energistyrelsen's official outlook{ref('soeb25')} instead of the forward prices, DK1's
fair prices would be {alt['onshore']:.0f} €/MWh for wind and {alt['solar']:.0f} €/MWh for solar.</p>

<h2>The price level: forward prices</h2>
<div class="card">{level_chart}<p class="note">€/MWh, nominal. Settlement prices of baseload year futures on
{fwd_date}. DK1, SE3 and Finland: Euronext's Nordic system price plus the area's EPAD{ref('euronext')} (the price difference to the
system price). Germany: EEX{ref('eex')}. Dashed: Energistyrelsen's outlook for DK1.{how('level')}</p></div>
<p>A PPA is priced on what power will be worth over the ten years of the contract. Forward prices are the market's
answer: the price at which power for a later year can be sold today. DK1 trades at {lv('DK1', 2027):.0f} €/MWh{how('level')} for
2027 and falls to {lv('DK1', 2036):.0f} by 2036. Germany follows almost the same path. SE3 and Finland sit at
{nordic.min():.0f}-{nordic.max():.0f} €/MWh, held down by hydro and nuclear.</p>
<p>Two practical problems. The futures beyond about 2030 hardly trade, so those prices are thin. And the EPADs, which
turn the Nordic system price into an area price, only go to 2029 for DK1 and 2030 for SE3 and Finland. After that I
keep the last EPAD for SE3 and Finland. For DK1 I follow the German curve instead, with the 2029 gap between the two,
because DK1 and German prices moved with a correlation of 0.93-0.96 in 2024-2026. Keeping DK1's last EPAD would have
put DK1 above Germany for the whole 2030s, which I don't believe.</p>
<p>Energistyrelsen's own outlook for DK1 (SØB25) averages {level['DK1 (SOEB25)']:.0f} €/MWh in nominal terms,
{'below' if level['DK1 (SOEB25)'] < level['DK1'] else 'above'} the forwards' {level['DK1']:.0f}, so I run DK1 with
both.</p>

<h2>Why a park gets less than the average price</h2>
<p>Say power costs 100 €/MWh on average over a year in DK1. A solar park would have earned about
{100 * inputs[(inputs['case'] == 'DK1') & (inputs['tech'] == 'solar')]['capture_rate'].iloc[0]:.0f} € for each MWh it
sold, and a wind farm about
{100 * inputs[(inputs['case'] == 'DK1') & (inputs['tech'] == 'onshore')]['capture_rate'].iloc[0]:.0f} €. That share is
the capture rate{how('capture')}. The average counts every hour the same, but a park only sells in the hours it produces.</p>
<div class="card"><b>An average day in DK1, the last 12 months</b>{ref('entsoe')}{day_chart}</div>
<p>Solar produces in the middle of the day, when every solar park in Denmark and Germany produces at once, and that is
when power is cheapest: about {profile['price'].iloc[11:16].mean():.0f} €/MWh from 11 to 16, against
{profile['price'].iloc[17:22].mean():.0f} in the evening. Wind blows day and night, so over the day it doesn't stand out.
It is cheap in a different way: when it is windy, it is windy at every wind farm at once.</p>
<div class="card"><b>The price by how much was produced, DK1, the last 12 months</b>{bin_chart}<p class="note">The average price in
hours when output was 0-10%, 10-20% and so on of the year's highest hour. The dotted line is the average over all hours.{how('capture')}</p></div>
<p>The more solar or wind there is in an hour, the lower the price. That is why the capture rate is below 100%, and why
it falls as more of the same is built:</p>
<div class="card"><b>Solar</b>{cap_charts['solar']}</div>
<div class="card"><b>Onshore wind</b>{cap_charts['onshore']}</div>
<div class="card"><b>Offshore wind</b>{cap_charts['offshore']}</div>
<p>The capture rate is the price a park actually got, weighted by when it produced, as a share of the average price. It
falls as more of the same technology is built, because all of it produces in the same hours. DK1 solar went from
{cap('DK1', 2019, 'solar_rate'):.0%} in 2019 to {cap('DK1', 2025, 'solar_rate'):.0%} in 2025, and German solar to
{cap('DE', 2025, 'solar_rate'):.0%}. Finnish wind fell to {cap('FI', 2025, 'onshore_rate'):.0%} as Finland's wind fleet
grew several times over. 2022 stands out for solar: gas set the price most of the time, so sunny hours were not much cheaper than the rest.</p>
<div class="card"><b>Share of hours with negative prices</b>{negative_chart}</div>
<p>Negative prices are part of the same story. In the last 12 months prices were below zero in
{neg_share['DE']:.1%} of hours in Germany and {neg_share['DK1']:.1%} in DK1. A park without subsidies loses money
producing then, so in the model it stops, and the buyer doesn't pay for those hours.</p>
<div class="card">{window_table}<p class="note">The last 12 months, {win('DK1', 1, 'start')} to {data_to}. Capture rates
when the park stops at negative prices.{how('capture')}</p></div>
<p>The model draws each year's hourly pattern from one of the last three 12-month periods. That keeps the real link
between when a park produces and what power is worth in those hours, including the bad hours.</p>

<h2>From forward price to fair price</h2>
<div class="card">{split_table}<p class="note">€/MWh. The forward price, then what the production profile costs, then the covariance of price
and volume across years{ref('chatzi')}.{how('fair')}</p></div>
<p>The profile is the whole story here. The covariance part is close to zero because I draw the yearly price level and
the weather separately, so a windy year doesn't come with lower prices in the model. Inside each year that link is
there, through the hourly patterns. Across years it isn't, and that is one of the weaker points of the model.</p>

<h2>What moves the price</h2>
<div class="card">{sens_table}<p class="note">Fair pay-as-produced price, €/MWh, when one thing is changed.{how('fair')}</p></div>
<ul>
<li><b>Only the last 12 months' pattern.</b> Uses the newest year instead of three. It moves DK1 wind up to
{s.loc[('DK1', 'onshore'), variants[1]]:.0f}, because the last year was a better one for wind.</li>
<li><b>No stop at negative prices.</b> If the park keeps producing and the buyer pays for those hours too, the fair price
falls, most of all for German solar ({s.loc[('DE', 'solar'), variants[2]]:.0f} instead of
{s.loc[('DE', 'solar'), variants[0]]:.0f}). Stopping is worth a lot where negative hours are common.</li>
<li><b>More cannibalisation.</b> If capture rates fall one percentage point a year from here, DK1 solar ends at
{s.loc[('DK1', 'solar'), variants[3]]:.0f} and DK1 wind at {s.loc[('DK1', 'onshore'), variants[3]]:.0f}. That rate is my
assumption, not an estimate.</li>
</ul>

<h2>Who carries the risk</h2>
<div class="card">{risk_hist}<p class="note">DK1 onshore wind farm, 20,000 simulated 10-year paths.{how('paths')}</p></div>
<p>Without a PPA the park's income spreads widely{how('paths')}. Prices can stay high or low for years: the yearly DK1 price moves by
about {pl['sigma']:.0%} a year and a high or low year tends to be followed by another (AR(1){ref('lucia')} on 26 years of prices{ref('eds', 'entsoe')},
phi {pl['phi']:.2f}). A pay-as-produced PPA moves almost all of that to the buyer. The park is left with the weather.
A baseload PPA sits in between: the park has promised a fixed amount every hour, so when it produces less it has to buy
the rest, and that tends to happen when prices are high.</p>
<div class="card">{risk_table}<p class="note">How far the 1 in 20 worst outcome over the 10 years is below the average,
million €, present value at 5.6%.{how('bad')}</p></div>
<p>For DK1 wind the 1 in 20 bad case{how('bad')} is {v('DK1', 'onshore', 'merchant', 'park'):.0f} million € below average without a
PPA and {v('DK1', 'onshore', 'pay-as-produced', 'park'):.0f} million € with one. The buyer of the pay-as-produced PPA
takes on {v('DK1', 'onshore', 'pay-as-produced', 'buyer'):.0f} million €. The buyer of a baseload PPA takes on even
more, because it gets power at a fixed price in every hour, including the cheap ones.</p>

<h2>Without a PPA: selling power ahead</h2>
<p>A park without a PPA sells at the day-ahead price, the price set the day before for each hour, so its income goes up
and down with that price. It can also agree today to sell a fixed amount every hour for the coming years, at a price
set now. How much of the risk does that take away, and how close does it get to a PPA?</p>
<p>Three things move the park's income over the ten years: the price level (power can be expensive or cheap for years),
the weather (a calm or dark year produces less) and the timing (parks like it all produce in the same hours, and those
hours pay less). Selling a fixed amount ahead only helps with the first.</p>
<div class="card">{ahead_chart}<p class="note">DK1. A bad ten years: one that only happens 1 time in 20. The bars show
how far below normal the park's income falls then, in million € in today's money, split by cause{ref('shapley')}. Selling ahead is at
the forward price, which the model takes as the expected price, so on average it costs nothing.{how('best')}</p></div>
<p>In a bad ten years the DK1 onshore wind farm earns {h('DK1', 'onshore', 'none'):.1f} million € less than normal. Selling
all the power it expects to produce ahead brings that to {h('DK1', 'onshore', 'expected output'):.1f} million €.
Selling less does better: the best amount{how('best')} is {mw['onshore']:.1f} MW, out of an average output of
{out['onshore']:.1f} MW, and it brings the loss to {h('DK1', 'onshore', 'best amount'):.1f} million €. A PPA brings
it to {h('DK1', 'onshore', 'ppa'):.1f} million €.</p>
<p>Why less than all of it: wind produces when prices are low, so it sells at only {capture['onshore']:.0%} of the
average price (its capture rate). When prices rise, its income rises like {mw['onshore'] / out['onshore']:.0%} of its
output, not all of it. Selling all of it ahead overdoes it: then the park loses when prices rise. Solar is the same:
the best amount is {mw['solar']:.1f} MW out of {out['solar']:.1f}. Offshore wind sells at
{capture['offshore']:.0%} of the average price, so its best amount is closer to its output, {mw['offshore']:.1f} MW out of
{out['offshore']:.1f}, and it takes the loss from {h('DK1', 'offshore', 'none'):.1f} to
{h('DK1', 'offshore', 'best amount'):.1f} million €.</p>
<p>What is left after selling the best amount is {'mostly' if left > 0.5 else 'partly'} weather and timing
({left:.0%} of it for wind), which a fixed amount every hour can't fix. A PPA also removes the timing risk, because the
buyer takes the power whenever it comes. What a PPA leaves a wind farm is mainly {ppa_left}.</p>
<p>The catch: this needs selling ahead for all ten years, and contracts to sell power ahead in the area are only
offered about three years out. Selling the best amount for 2027-2029 only brings the wind farm's loss to
{h('DK1', 'onshore', 'best amount 2027-2029'):.1f} million €, from {h('DK1', 'onshore', 'none'):.1f}. On paper,
selling ahead does almost what a PPA does. With what can actually be sold, it takes away
{1 - h('DK1', 'onshore', 'best amount 2027-2029') / h('DK1', 'onshore', 'none'):.0%} of the loss.</p>
<p>A new year is offered each year, so the park can keep selling the year three ahead, at that year's expected
price. With the best amount ({h('DK1', 'onshore', 'best amount rolled', 'mw'):.1f} MW) the wind farm's loss falls to
{h('DK1', 'onshore', 'best amount rolled'):.1f} million €, close to the {h('DK1', 'onshore', 'best amount'):.1f} from
selling all ten years at once. This rests on one assumption: a jump in the price level fades
{1 - pl['phi']:.0%} a year, as in DK1's prices since {pl['first_year']:.0f}, so little of it is left three years on. If high or low prices lasted longer,
selling three years ahead would do less.</p>
<div class="card">{ahead_table}<p class="note">How much less than normal the park earns in a bad ten years (1 in 20),
million € in today's money. Last column: MW sold ahead, out of the park's average output.{how('best')}</p></div>
<p>A check: the model picks the weather and the price level independently each year, but in DK1 prices have been
lower in windy years (correlation {link['rho']:.2f} over {link['years']:.0f} years). With that link built in, selling
the best amount still cuts the wind farm's bad-case loss by {link['cut']:.0%}
{'either way' if round(100 * link['cut']) == round(100 * cut_best) else f"(against {cut_best:.0%} without it)"}, so
the result {"doesn't" if abs(link['cut'] - cut_best) < 0.05 else 'partly does'} depend on picking them independently.</p>
<p>The best amount comes from the same simulated paths it is tested on. A park can work it out without them: its
average output times its capture rate, {rule['mw']:.1f} MW for the wind farm, known on the first day. That gives
{f"the same {rule['bad']:.1f}" if round(rule['bad'], 1) == round(h('DK1', 'onshore', 'best amount'), 1) else f"{rule['bad']:.1f} against {h('DK1', 'onshore', 'best amount'):.1f}"} million €. With windy years tied to low prices the best amount falls
to {rule['link_mw']:.1f} MW, and the simple amount does a little worse: {rule['link']:.1f} million € against
{rule['link_best']:.1f}.</p>
<p>All of this assumes the park sells ahead at the price the market expects, so it costs nothing on average. A buyer
may ask for a lower price than that. For the DK1 onshore wind farm selling the best amount for all ten years, each €/MWh
below the expected price costs {ce('DK1', 'onshore', 'best amount', 'cost') / 2:.1f} million € on average, and the bad
case gets worse by about the same. Selling ahead stops beating doing nothing in a bad case once the discount reaches
{ce('DK1', 'onshore', 'best amount'):.0f} €/MWh{how('cost')}, about {ce('DK1', 'onshore', 'best amount') / level['DK1']:.0%} of
the price level. Below that it gives up some average income for a better bad case.</p>
<div class="card">{cost_chart}<p class="note">DK1. How far the park's income falls below doing nothing's average in a
bad ten years (1 in 20), million € in today's money, for each discount. Dotted: doing nothing.{how('cost')}</p></div>

<h2>How much the weather matters</h2>
<div class="card">{volume_table}<p class="note">Production in each of 35 weather years, 1991-2025, as a share of an
average year. P90: a year so poor that 9 in 10 years are better.{how('weather')}</p></div>
<p>Onshore wind output{how('weather')} moves by {spread('onshore')} from one year to the next, solar by
{spread('solar')}. Wind is computed from hourly ERA5 wind{ref('era5')} at
100 m through a Vestas V126 power curve{ref('staffell')} at a few sites per area, solar from yearly radiation. The last years have been
sunnier than the 35-year average, so part of the solar spread is a trend rather than chance.</p>
<p>Offshore wind, from wind at sea through a Vestas V164 power curve, moves by about
{volume.loc['DK1_offshore', 'std']:.1%} a year in DK1. That rests on one assumption: the farm has no losses between
turbines, so it runs at full power more often than a real one does, which makes the spread smaller.</p>

<h2>Compared with the market</h2>
<p>Pexapark reported{ref('pexapark')} 10-year pay-as-produced prices in DK1 of 31-55 €/MWh for solar and 33-65 €/MWh for wind in April
2025. On the forward prices DK1 wind lands at {dk['onshore']:.0f}, {where(dk['onshore'], 33, 65)} its range, and solar
at {dk['solar']:.0f}, {where(dk['solar'], 31, 55)} its range. Real buyers take a risk premium and charge for balancing,
which I don't. And my profiles are for the whole fleet; a new park with bigger turbines produces more evenly and would
do a little better. With Energistyrelsen's outlook DK1 wind lands at {alt['onshore']:.0f} and solar at
{alt['solar']:.0f}.</p>

<h2>What I would add</h2>
<ul>
<li>Balancing costs, from the area's imbalance prices and forecast errors.</li>
<li>A link between windy years and low prices across years, not only within them.</li>
<li>A risk premium, for example a price that compensates the buyer for its 1 in 20 loss at a cost of capital.</li>
<li>Production profiles for a single new park instead of the fleet, and a separate price model for SE3 and Finland,
where hydro drives prices.</li>
</ul>

<h2>How it's calculated</h2>
<p id="how-fair"><b>a. Fair price.</b> Pay-as-produced: the expected present value of what the output earns at the
day-ahead price, divided by the expected present value of the output{ref('qorbanian')}. Present values at 5.6% a year
(3.5% real{ref('fm')} plus 2% inflation), so near years count more. Baseload: the same with the same output every hour.
The split: the forward price, then the profile (a capture rate below 100%), then what is left, the covariance of price
and volume across years{ref('chatzi')}.</p>
<p id="how-level"><b>b. Price level.</b> The settlement price of each year's baseload future on {fwd_date}. DK1, SE3 and
Finland: the Nordic system price plus the area's EPAD{ref('euronext')}. The EPADs end in 2029 for DK1 and 2030 for SE3
and Finland. After that DK1 follows the German curve{ref('eex')} with its 2029 gap, and SE3 and Finland keep their last
EPAD.</p>
<p id="how-capture"><b>c. Capture rate.</b> Over 12 months: the sum of price times output, divided by total output,
divided by the average price{ref('hirth')}. The park stops when the price is negative, so those hours earn nothing.</p>
<p id="how-paths"><b>d. Simulated paths.</b> 20,000 ten-year paths, the same in every area. Each year gets a price level,
a weather year and an hourly pattern. The price level is the forward price times a shock. The log of the shock follows
an AR(1){ref('lucia')}, phi {pl['phi']:.2f} and sigma {pl['sigma']:.2f}, estimated on DK1's yearly prices
{pl['first_year']:.0f}-{pl['last_year']:.0f}{ref('eds', 'entsoe')}, and scaled so it averages 1. The weather year is one
of 35, 1991-2025. The hourly pattern is one of the last three 12-month periods of prices and output.</p>
<p id="how-bad"><b>e. Bad case.</b> On each path, the ten-year income in today's money. The bad case is the average minus
the 1 in 20 worst. For the buyer, the same on the value of the power minus what it pays.</p>
<p id="how-best"><b>f. Selling ahead.</b> Selling 1 MW baseload at the expected price pays the expected price minus the
day-ahead price in every hour. The best amount is the MW that makes the ten-year income move least: minus the
covariance of income and that payment, over the payment's variance{ref('ederington')}. 3 years ahead: each year the
year three ahead is sold, at its price expected then from the AR(1). The split by cause switches price, weather and
timing off in all 8 combinations and shares out the variance by Shapley values{ref('shapley')}.</p>
<p id="how-cost"><b>g. Discount.</b> A forward d €/MWh below the expected price costs d times the MW sold times the hours,
in today's money. Break-even: the d where the bad case, measured from doing nothing's average, equals doing nothing's
bad case.</p>
<p id="how-weather"><b>h. Weather.</b> Hourly wind at 100 m from ERA5{ref('era5')} at a few sites per area, through a
Vestas V126 power curve{ref('staffell')} on land and a V164-8.0 at sea. Solar from yearly radiation. Each year's output
over the 35-year average.</p>
<p>All assumptions and their sources are in the <a href="https://github.com/jacobazu/ppa#assumptions">README</a>, the
method on <a href="method.pdf">one page</a>.</p>
<ol class="refs">
{ref_list()}
</ol>
<p class="note">Not trading advice.</p>
</main>
</body>
</html>
"""

Path("docs").mkdir(exist_ok=True)
Path("docs/index.html").write_text(html, encoding="utf-8")
shutil.copy("notes/method.pdf", "docs/method.pdf")
print("docs/index.html")

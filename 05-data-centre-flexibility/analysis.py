"""05 · Data centre flexibility in Germany.

If a 10 MW data centre can move part of its daily computing (backups, AI training, batch jobs)
to other hours of the same day, how much does it save on power and how much greener does its
electricity get?

Data: German day-ahead prices and the forecast load, wind and solar from project 02
(Energy-Charts, Fraunhofer ISE), hourly, calendar year 2025.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).parent
RAW = HERE.parent / "02-german-price-forecast" / "data" / "raw.csv"

SIZE_MW = 10.0          # average IT plus cooling load
EXTRA_MW = 4.0          # how far above average the site can run in a given hour
SHARES = [0.1, 0.2, 0.3, 0.4]
MAIN_SHARE = 0.2


def load_year():
    d = pd.read_csv(RAW, parse_dates=["time_utc"])
    d["time"] = d.time_utc.dt.tz_convert("Europe/Berlin")
    d = d[d.time.dt.year == 2025].copy()
    d["green"] = ((d.wind_on_fc + d.wind_off_fc + d.solar_fc) / d.load_fc).clip(upper=1)
    d["day"] = d.time.dt.date
    return d.reset_index(drop=True)


def shift(d, share, by):
    """Each day, move `share` of the energy into the hours that rank best by `by`.

    The firm part runs flat at (1 - share) x SIZE_MW. The flexible energy fills the best hours
    of the day at up to share x SIZE_MW + EXTRA_MW, so the site never exceeds SIZE_MW + EXTRA_MW.
    """
    firm = (1 - share) * SIZE_MW
    cap = share * SIZE_MW + EXTRA_MW
    mw = np.full(len(d), firm)
    for _, g in d.groupby("day"):
        left = share * SIZE_MW * len(g)              # MWh to place today
        order = g[by].sort_values(ascending=(by == "price")).index
        for i in order:
            put = min(cap, left)
            mw[i] += put
            left -= put
            if left <= 0:
                break
    return mw


def score(d, mw):
    return {
        "cost_eur": float((mw * d.price).sum()),
        "avg_price": float((mw * d.price).sum() / mw.sum()),
        "green_share": float((mw * d.green).sum() / mw.sum()),
    }


def main():
    d = load_year()
    flat = score(d, np.full(len(d), SIZE_MW))
    rows = [{"case": "Flat, no flexibility", "share": 0.0, **flat}]
    for s in SHARES:
        for by, name in (("price", "cheapest hours"), ("green", "greenest hours")):
            rows.append({"case": f"Shift {s:.0%} to {name}", "share": s, "by": by, **score(d, shift(d, s, by))})
    r = pd.DataFrame(rows)
    r["saving_eur"] = flat["cost_eur"] - r.cost_eur
    r["saving_pct"] = 100 * r.saving_eur / flat["cost_eur"]
    r.round(3).to_csv(HERE / "results.csv", index=False)

    print(f"{len(d)} hours, {d.time.min():%d %b %Y} to {d.time.max():%d %b %Y}")
    print(r[["case", "avg_price", "saving_eur", "saving_pct", "green_share"]].round(3).to_string(index=False))

    # chart: one week at 20% shift, plus savings by share
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, (a, b) = plt.subplots(1, 2, figsize=(12, 4.2), gridspec_kw={"width_ratios": [1.6, 1]})
    mw = shift(d, MAIN_SHARE, "price")
    wk = d.time.dt.isocalendar().week.eq(15).values   # a spring week with solar and wind
    t = d.time[wk].dt.tz_localize(None)
    a.step(t, np.full(wk.sum(), SIZE_MW), where="post", color="#888", lw=1.5, label="Flat 10 MW")
    a.step(t, mw[wk], where="post", color="#1b7f4b", lw=1.8, label="20% shifted to cheapest hours")
    a.set_ylabel("Data centre load, MW")
    a.set_ylim(0, SIZE_MW + EXTRA_MW + 3)
    a2 = a.twinx()
    a2.plot(t, d.price[wk], color="#d9822b", lw=1, alpha=0.8)
    a2.set_ylabel("Day-ahead price, €/MWh", color="#d9822b")
    a2.spines["top"].set_visible(False)
    a.set_title("One week in April 2025: load follows cheap hours", loc="left")
    a.legend(frameon=False, loc="lower left", fontsize=8)
    a.tick_params(axis="x", labelrotation=30)

    p = r[r.get("by").eq("price")]
    b.bar([f"{s:.0%}" for s in p.share], p.saving_eur / 1000, color="#1b7f4b")
    for x, (v, pc) in enumerate(zip(p.saving_eur / 1000, p.saving_pct)):
        b.text(x, v, f"{v:.0f}k €\n({pc:.0f}%)", ha="center", va="bottom", fontsize=8)
    b.set_xlabel("Share of daily computing that can move")
    b.set_ylabel("Power cost saving, k€ per year")
    b.set_title("Saving for a 10 MW site, 2025", loc="left")
    b.set_ylim(0, p.saving_eur.max() / 1000 * 1.25)
    fig.tight_layout()
    fig.savefig(HERE / "data_centre_flexibility.png", dpi=140)


if __name__ == "__main__":
    main()

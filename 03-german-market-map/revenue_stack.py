"""What could a battery earn in each German market in 2026?

Compares the revenue of a 1 MW / 2 MWh battery, per year, in five uses:
  - day-ahead arbitrage, perfect foresight (upper bound)
  - day-ahead arbitrage driven by the project 02 price forecast (realistic)
  - FCR capacity (frequency containment reserve)
  - aFRR capacity, positive and negative (automatic frequency restoration reserve)
and a 'switch daily' case that picks the best market each day.

Run fetch_data.py first. Writes revenue.json and two charts.
"""
import json
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from scipy.optimize import linprog

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).parent
POWER_MW, ENERGY_MWH = 1.0, 2.0
EFF = 0.88 ** 0.5           # 88% round trip, split evenly over charge and discharge
CYCLES_PER_DAY = 1.5        # cap on discharged energy, protects the battery warranty
COMMUNITY_MW = 0.125        # the community battery of the market map: 250 kWh / 125 kW


def arbitrage_day(price, dt):
    """Best charge/discharge schedule for one day, as a linear programme. Returns profit in EUR.

    Variables: charge c_t and discharge d_t in MW for each step of length dt hours.
    State of charge starts and ends half full, so days are independent.
    """
    n = len(price)
    if n < 4 or np.isnan(price).any():
        return np.nan
    # minimise cost = sum(price * (c - d) * dt)
    cost = np.concatenate([price * dt, -price * dt])
    soc0 = ENERGY_MWH / 2
    tri = np.tril(np.ones((n, n)))
    # soc_t = soc0 + cumsum(EFF*c*dt - d*dt/EFF), must stay in [0, E]
    a_soc = np.hstack([tri * EFF * dt, -tri * dt / EFF])
    a_ub = np.vstack([a_soc, -a_soc, np.concatenate([np.zeros(n), np.ones(n) * dt])[None, :]])
    b_ub = np.concatenate([np.full(n, ENERGY_MWH - soc0), np.full(n, soc0), [CYCLES_PER_DAY * ENERGY_MWH]])
    a_eq = a_soc[-1:]                      # end of day back to half full
    res = linprog(cost, A_ub=a_ub, b_ub=b_ub, A_eq=a_eq, b_eq=[0], bounds=[(0, POWER_MW)] * (2 * n), method="highs")
    return -res.fun if res.success else np.nan


def schedule_day(signal, dt):
    """Same optimisation, but return the schedule (c - d) rather than the profit."""
    n = len(signal)
    cost = np.concatenate([signal * dt, -signal * dt])
    soc0 = ENERGY_MWH / 2
    tri = np.tril(np.ones((n, n)))
    a_soc = np.hstack([tri * EFF * dt, -tri * dt / EFF])
    a_ub = np.vstack([a_soc, -a_soc, np.concatenate([np.zeros(n), np.ones(n) * dt])[None, :]])
    b_ub = np.concatenate([np.full(n, ENERGY_MWH - soc0), np.full(n, soc0), [CYCLES_PER_DAY * ENERGY_MWH]])
    res = linprog(cost, A_ub=a_ub, b_ub=b_ub, A_eq=a_soc[-1:], b_eq=[0], bounds=[(0, POWER_MW)] * (2 * n), method="highs")
    return res.x[:n] - res.x[n:]


def daily_arbitrage(series, dt):
    out = {}
    for day, s in series.groupby(series.index.date):
        out[pd.Timestamp(day)] = arbitrage_day(s.values, dt)
    return pd.Series(out)


def forecast_capture():
    """Schedule on the project 02 forecast, settle at actual prices (hourly, June to December 2026)."""
    f = HERE.parent / "02-german-price-forecast" / "results.csv"
    if not f.exists():
        return None
    r = pd.read_csv(f, index_col=0)
    r.index = pd.to_datetime(r.index, utc=True).tz_convert("Europe/Berlin")
    perfect, fc = {}, {}
    for day, s in r.groupby(r.index.date):
        if len(s) != 24:
            continue
        perfect[day] = arbitrage_day(s.price.values, 1.0)
        net = schedule_day(s.forecast.values, 1.0)
        fc[day] = -float((s.price.values * net).sum())
    p, q = pd.Series(perfect), pd.Series(fc)
    return {"period": [str(min(p.index)), str(max(p.index))], "days": len(p),
            "perfect_eur": float(p.sum()), "forecast_eur": float(q.sum()), "capture": float(q.sum() / p.sum())}


def main():
    prices = pd.read_csv(HERE / "data" / "prices.csv", index_col=0)
    prices.index = pd.to_datetime(prices.index, utc=True).tz_convert("Europe/Berlin")
    bal = pd.read_csv(HERE / "data" / "balancing.csv", parse_dates=["date"])

    days = pd.Series(sorted(set(prices.index.date))).map(pd.Timestamp)
    n_days = len(days)
    scale = 365 / n_days
    print(f"{n_days} days, annualising by {scale:.3f}")

    daily = pd.DataFrame(index=days)
    daily["day_ahead"] = daily_arbitrage(prices.day_ahead.dropna(), 0.25)
    b = bal.pivot_table(index="date", columns="product", values="eur_per_mw_block", aggfunc="sum") * POWER_MW
    daily["fcr"] = b["FCR"]
    daily["afrr"] = b["aFRR_POS"] + b["aFRR_NEG"]   # a battery can offer both directions at once
    daily["best_daily"] = daily[["day_ahead", "fcr", "afrr"]].max(axis=1)

    cap = forecast_capture()
    totals = (daily.sum() * scale).round(0)
    result = {
        "battery": {"power_mw": POWER_MW, "energy_mwh": ENERGY_MWH, "round_trip": 0.88, "cycles_per_day": CYCLES_PER_DAY},
        "period": [str(days.min().date()), str(days.max().date())], "days": n_days,
        "annual_eur_per_mw": {k: float(v) for k, v in totals.items()},
        "forecast_capture": cap,
        "community_factor": COMMUNITY_MW,
        "monthly_eur_per_mw": daily.groupby(daily.index.strftime("%Y-%m")).sum().round(0).reset_index(names="month").to_dict("records"),
        "best_daily_share": daily[["day_ahead", "fcr", "afrr"]].idxmax(axis=1).value_counts(normalize=True).round(3).to_dict(),
    }
    if cap:
        result["annual_eur_per_mw"]["day_ahead_forecast"] = float(round(totals["day_ahead"] * cap["capture"]))
    (HERE / "revenue.json").write_text(json.dumps(result, indent=2))
    print(json.dumps({k: v for k, v in result.items() if k != "monthly_eur_per_mw"}, indent=2))
    charts(result)


LABELS = {"day_ahead_forecast": "Day-ahead, with forecast", "day_ahead": "Day-ahead, perfect foresight",
          "fcr": "FCR capacity", "afrr": "aFRR capacity (up + down)",
          "best_daily": "Switch to the best of day-ahead, FCR, aFRR each day"}


def charts(r):
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    a = r["annual_eur_per_mw"]
    keys = [k for k in ["day_ahead_forecast", "day_ahead", "fcr", "afrr", "best_daily"] if k in a]
    vals = [a[k] / 1000 for k in keys]
    colors = ["#d95f0e" if k == "day_ahead_forecast" else "#2b6a99" if k in ("fcr", "afrr") else "#7a7a7a" if k != "best_daily" else "#1b1f24" for k in keys]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    y = np.arange(len(keys))[::-1]
    ax.barh(y, vals, color=colors)
    for yi, v in zip(y, vals):
        ax.text(v + max(vals) * 0.01, yi, f"{v:,.0f}k", va="center")
    ax.set_yticks(y, [LABELS[k] for k in keys])
    ax.set_xlabel("Revenue per MW of battery, thousand EUR per year (2026, annualised)")
    ax.set_title("1 MW / 2 MWh battery: revenue by market, 2026", loc="left")
    fig.tight_layout()
    fig.savefig(HERE / "revenue_stack.png", dpi=140)
    plt.close(fig)

    m = pd.DataFrame(r["monthly_eur_per_mw"]).set_index("month")
    fig, ax = plt.subplots(figsize=(9, 3.4))
    for k, c in [("day_ahead", "#7a7a7a"), ("fcr", "#9ecae1"), ("afrr", "#2b6a99")]:
        ax.plot(m.index, m[k] / 1000, marker="o", color=c, lw=2, label=LABELS[k])
    ax.set_ylabel("Thousand EUR per MW")
    ax.set_title("Monthly revenue by market")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(HERE / "revenue_monthly.png", dpi=140)
    plt.close(fig)


if __name__ == "__main__":
    main()

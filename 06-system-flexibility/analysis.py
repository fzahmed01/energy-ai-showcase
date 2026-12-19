"""06 · What is flexible demand worth to the German power system?

A small PyPSA model: Germany as one point, one year, hour by hour. PyPSA builds the cheapest mix of
wind, solar, batteries and gas that meets demand, with gas limited to 20% of it. We solve it with
0, 5, 10 and 20% of demand able to move by a few hours, and compare the cost.

Run:  python analysis.py            full year (writes results.csv and the chart)
      python analysis.py --month    quick test on January only, prints the table
"""
import logging
import sys
from pathlib import Path

import matplotlib
import pandas as pd
import pypsa

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

pypsa.options.api.legacy_string_dtype = False
HERE = Path(__file__).parent
RAW = HERE.parent / "02-german-price-forecast" / "data" / "raw.csv"

GAS_SHARE = 0.20            # gas may cover at most 20% of demand (80% renewables)
FLEX_SHARES = [0.0, 0.05, 0.10, 0.20]
SHIFT_HOURS = 6             # flexible demand can be served up to about 6 hours early
FLEX_PEAK = 3               # flexible devices can draw up to 3x their average demand
BATTERY_HOURS = 4
DISCOUNT = 0.07
# Average installed capacity in 2025, MW (Energy-Charts, mean of end 2024 and end 2025; solar in DC)
INSTALLED = {"solar": 109_567, "onshore wind": 65_884, "offshore wind": 9_474}
COLUMN = {"solar": "solar_fc", "onshore wind": "wind_on_fc", "offshore wind": "wind_off_fc"}


def load_data():
    d = pd.read_csv(RAW, parse_dates=["time_utc"])
    d = d[d.time_utc.dt.tz_convert("Europe/Berlin").dt.year == 2025]
    return d.set_index(d.time_utc.dt.tz_localize(None))


def annual_cost(c, tech, share_of_year):
    """Yearly cost of one MW (or MWh): investment as an annuity plus fixed operation."""
    inv, fom, life = c.loc[tech, ["investment_eur_per_kw", "fom_pct_per_year", "lifetime_years"]]
    annuity = DISCOUNT / (1 - (1 + DISCOUNT) ** -life)
    return inv * 1000 * (annuity + fom / 100) * share_of_year


def build(d, flex, shift_hours=SHIFT_HOURS, flex_peak=FLEX_PEAK):
    c = pd.read_csv(HERE / "costs.csv", index_col="technology")
    part = len(d) / 8760
    demand = d.load_fc
    n = pypsa.Network()
    n.set_snapshots(d.index)
    n.add("Carrier", ["electricity", "flexible demand", "battery", "gas", *INSTALLED])
    n.add("Bus", "DE", carrier="electricity")
    n.add("Load", "fixed demand", bus="DE", p_set=(1 - flex) * demand)

    for tech, mw in INSTALLED.items():
        n.add("Generator", tech, bus="DE", carrier=tech, p_nom_extendable=True,
              p_max_pu=d[COLUMN[tech]] / mw, capital_cost=annual_cost(c, tech, part),
              marginal_cost=c.vom_eur_per_mwh[tech])
    fuel = c.vom_eur_per_mwh["gas fuel"]
    for tech in ("gas, combined cycle", "gas, open cycle"):
        n.add("Generator", tech, bus="DE", carrier="gas", p_nom_extendable=True,
              capital_cost=annual_cost(c, tech, part),
              marginal_cost=fuel / c.efficiency[tech] + c.vom_eur_per_mwh[tech])
    eff = c.efficiency["battery inverter"] ** 0.5
    n.add("StorageUnit", "battery", bus="DE", carrier="battery", p_nom_extendable=True,
          max_hours=BATTERY_HOURS, cyclic_state_of_charge=True,
          efficiency_store=eff, efficiency_dispatch=eff,
          capital_cost=annual_cost(c, "battery inverter", part)
          + BATTERY_HOURS * annual_cost(c, "battery storage", part))
    n.add("GlobalConstraint", "gas limit", type="operational_limit", carrier_attribute="gas",
          sense="<=", constant=GAS_SHARE * demand.sum())

    if flex:  # flexible demand sits behind a buffer, which lets it draw power at other hours
        mean = flex * demand.mean()
        n.add("Bus", "flex", carrier="flexible demand")
        n.add("Link", "to flex", bus0="DE", bus1="flex", carrier="flexible demand", p_nom=flex_peak * mean)
        n.add("Load", "flexible demand", bus="flex", p_set=flex * demand)
        n.add("Store", "shift", bus="flex", carrier="flexible demand",
              e_nom=shift_hours * mean, e_cyclic=True)
    return n


def solve(d, flex, **kw):
    n = build(d, flex, **kw)
    status, condition = n.optimize(solver_name="highs", include_objective_constant=False,
                                   solver_options={"solver": "ipm", "output_flag": False})
    if condition != "optimal":
        raise RuntimeError(f"flex {flex:.0%}: {status}, {condition}")
    g, made = n.generators.p_nom_opt / 1000, n.generators_t.p.sum() / 1e6
    demand = d.load_fc.sum() / 1e6
    possible = (n.generators_t.p_max_pu * n.generators.p_nom_opt[list(INSTALLED)]).sum().sum() / 1e6
    gas = made.filter(like="gas").sum()
    row = {"flexible_share": flex, "cost_bn_eur": n.objective / 1e9, "cost_eur_per_mwh": n.objective / demand / 1e6,
           "battery_gw": n.storage_units.p_nom_opt["battery"] / 1000,
           "gas_gw": g.filter(like="gas").sum(), "solar_gw": g["solar"],
           "onshore_gw": g["onshore wind"], "offshore_gw": g["offshore wind"],
           "gas_share": gas / demand, "curtailed_twh": possible - made[list(INSTALLED)].sum()}
    print(f"solved {flex:.0%}: {row['cost_bn_eur']:.2f} bn EUR", flush=True)
    return row, n


def chart(r):
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    x = [f"{s:.0%}" for s in r.flexible_share]
    fig, axes = plt.subplots(1, 3, figsize=(12, 4))
    for ax, col, title, unit, color in [
            (axes[0], "cost_bn_eur", "System cost", "billion € per year", "#1b1f24"),
            (axes[1], "battery_gw", "Batteries needed", f"GW ({BATTERY_HOURS}-hour batteries)", "#2b6a99"),
            (axes[2], "gas_gw", "Gas plants needed", "GW", "#d95f0e")]:
        bars = ax.bar(x, r[col], color=color)
        ax.bar_label(bars, fmt="%.1f", padding=2)
        ax.set_title(title, loc="left", fontweight="bold")
        ax.set_ylabel(unit)
        ax.set_xlabel("Share of demand that is flexible")
        ax.set_ylim(0, r[col].max() * 1.15)
    fig.tight_layout()
    fig.savefig(HERE / "system_flexibility.png", dpi=140)


def main():
    logging.getLogger("linopy").setLevel(logging.WARNING)
    logging.getLogger("pypsa").setLevel(logging.WARNING)
    d = load_data()
    month = "--month" in sys.argv
    if month:
        d = d.iloc[:744]
    r = pd.DataFrame([solve(d, f)[0] for f in FLEX_SHARES])
    print(r.round(3).to_string(index=False))
    if not month:
        r.round(3).to_csv(HERE / "results.csv", index=False)
        chart(r)


if __name__ == "__main__":
    main()

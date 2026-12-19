"""01 · What does energy sharing really save a neighbourhood in Cologne?

Four apartment buildings with 8 flats each. One has a 30 kWp solar roof. Three options:
  1. No sharing         - all solar power is sold to the grid at the full feed-in tariff
  2. Inside the building - the 8 flats use it directly (§42b EnWG), the rest earns the feed-in tariff
  3. Between buildings   - the neighbours also get a share through the public grid (§42c EnWG)

Run:  python analysis.py   (needs pandas, numpy, matplotlib, simbench)
"""
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).parent
FLATS = 8                 # per building
NEIGHBOURS = 3            # buildings without solar
KWH_PER_FLAT = 2500
KWP = 30
VAT = 1.19
CT = pd.read_csv(HERE / "prices.csv", index_col="item").ct_per_kwh


def by_size(kind):
    """Feed-in tariff of the whole roof: the first 10 kWp earn more than the rest."""
    return (10 * CT[f"{kind} feed-in up to 10 kWp"] + (KWP - 10) * CT[f"{kind} feed-in 10 to 40 kWp"]) / KWP


def load_profiles():
    """15-minute energy in kWh: one row per flat, and the solar roof."""
    import simbench as sb
    net = sb.get_simbench_net("1-LV-rural2--0-sw")
    prof = net.profiles["load"]
    local = pd.to_datetime(prof["time"], format="%d.%m.%Y %H:%M")
    local = pd.DatetimeIndex(local).tz_localize("Europe/Berlin", ambiguous="infer")
    shapes = [prof[c].to_numpy() for c in sorted(prof.columns) if c.startswith("H0") and c.endswith("_pload")]
    flats = np.array([shapes[i % len(shapes)] for i in range(FLATS * (1 + NEIGHBOURS))])
    flats = flats / flats.sum(axis=1, keepdims=True) * KWH_PER_FLAT

    s = pd.read_csv(HERE / "solar_cologne_2016.csv")
    utc = pd.to_datetime(s.time_utc, format="%Y%m%d:%H%M", utc=True)
    seconds = lambda t: (t - pd.Timestamp("2016-01-01", tz="UTC")).total_seconds().to_numpy()  # noqa: E731
    middle = local + pd.Timedelta(minutes=7.5)
    solar = np.interp(seconds(middle), seconds(pd.DatetimeIndex(utc)), s.watt_per_kwp) / 1000 * KWP / 4
    return flats, solar


def energy(flats, solar, neighbours=NEIGHBOURS):
    """kWh used in the solar building, shared with neighbours, and left over."""
    own, others = flats[:FLATS].sum(axis=0), flats[FLATS:FLATS * (1 + neighbours)].sum(axis=0)
    inside = np.minimum(solar, own)
    shared = np.minimum(solar - inside, others)
    return inside.sum(), shared.sum(), (solar - inside - shared).sum(), others.sum()


def money(e, retail=CT["retail price"], rest_value=CT["solar market value"], tax=0.0, grid_fee=CT["grid fee"], neighbours=NEIGHBOURS):
    """Yearly gain in € compared with option 1."""
    inside, shared, rest, others = e
    solar = inside + shared + rest
    grid = (grid_fee + CT["levies"] + CT["concession fee"] + tax) * VAT
    full = solar * by_size("full") / 100
    option2 = (inside * retail + (shared + rest) * by_size("surplus")) / 100 - full
    option3 = (inside * retail + shared * (retail - grid) + rest * rest_value) / 100 - full
    lowest = ((shared + rest) * by_size("surplus") - rest * rest_value) / shared
    return {"option2": option2, "option3": option3, "extra": option3 - option2,
            "extra_per_neighbour_flat": (option3 - option2) / (neighbours * FLATS), "grid_ct": grid,
            "price_low": lowest, "price_high": retail - grid,
            "supplier_markup_limit": (option3 - option2) * 100 / (others - shared)}


def chart(m):
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, (a, b) = plt.subplots(1, 2, figsize=(12, 4.3))
    retail = CT["retail price"]
    parts = [("Grid fee", CT["grid fee"] * VAT, "#2b6a99"), ("Levies", CT["levies"] * VAT, "#6fa3c7"),
             ("Concession fee", CT["concession fee"] * VAT, "#b5cfe1")]
    a.bar(["Supplier price\n(everything included)", "Charges: shared\ninside the building"], [retail, 0], color="#9aa1a9", width=0.6)
    a.text(0, retail + 0.5, f"{retail:.1f} ct", ha="center")
    a.text(1, 0.5, "0 ct", ha="center")
    base = 0
    for name, v, color in parts:
        a.bar("Charges: shared\nbetween buildings", v, bottom=base, color=color, width=0.6, label=f"{name}: {v:.1f} ct")
        base += v
    a.text(2, base + 0.5, f"{base:.1f} ct", ha="center")
    a.set_ylabel("ct per kWh, including VAT")
    a.set_ylim(0, retail * 1.15)
    a.set_title("Supplier price, and the charges added\nto each kWh of shared solar power", loc="left", fontweight="bold")
    a.legend(frameon=False, fontsize=9)

    v = [0, m["option2"], m["option3"]]
    bars = b.bar(["1. No sharing", "2. Inside the\nbuilding (§42b)", "3. Also between\nbuildings (§42c)"], v,
                 color=["#9aa1a9", "#1a7f4b", "#d95f0e"], width=0.6)
    b.bar_label(bars, labels=[f"{x:,.0f} €" for x in v], padding=3)
    b.set_ylabel("€ per year, all households together")
    b.set_ylim(0, max(v) * 1.18)
    b.set_title("Yearly gain compared with selling all solar\npower to the grid, before running costs", loc="left", fontweight="bold")
    fig.tight_layout()
    fig.savefig(HERE / "energy_sharing.png", dpi=140)


def main():
    flats, solar = load_profiles()
    e = energy(flats, solar)
    m = money(e)
    print(f"solar {solar.sum():,.0f} kWh: inside {e[0]:,.0f}, shared {e[1]:,.0f}, left over {e[2]:,.0f}")
    premium = by_size("surplus") + 0.4
    cases = {"Main case": m,
             "Cheaper supplier (27 ct)": money(e, retail=27),
             "Electricity tax charged on shared power": money(e, tax=CT["electricity tax"]),
             "Left-over power also gets the market premium": money(e, rest_value=premium),
             "Only 1 neighbouring building": money(energy(flats, solar, 1), neighbours=1),
             "Grid fee 9 ct (about the German average), same retail price": money(e, grid_fee=9),
             "Flats use 2,000 kWh": money(energy(flats * 0.8, solar)),
             "Flats use 3,000 kWh": money(energy(flats * 1.2, solar)),
             "All flats use power at the same average times": money(energy(np.tile(flats.mean(axis=0), (len(flats), 1)), solar))}
    r = pd.DataFrame(cases).T.rename_axis("case")
    print(r.round(1).to_string())
    r.round(2).to_csv(HERE / "results.csv")
    chart(m)


if __name__ == "__main__":
    main()

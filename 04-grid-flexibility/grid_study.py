"""Can flexibility postpone grid reinforcement in German low-voltage grids?

Two open SimBench grids (German reference grids, 2034 scenario), one year of hourly power flows:
  - a suburb (1-LV-semiurb4) where heat pumps and EVs keep arriving: load-driven stress in winter
  - a village (1-LV-rural1) with a lot of rooftop solar: generation-driven stress at summer noon
Each grid is run without control, then with flexibility options alone and combined:
  - §14a EnWG dimming: heat pumps and wallboxes capped at 4.2 kW in congested hours
  - smart EV charging: each day's charging moved to the hours with the most grid headroom
  - a community battery at the transformer (125 kW / 250 kWh, as in project 03) shaving peaks
  - a 60% feed-in cap on rooftop solar (the rule for new small PV without a smart meter since 2025)

Writes results.json and congestion_hours.png. Takes about 3 minutes on a laptop.
"""
import json
import os
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
HERE = Path(__file__).parent
STEP = 4                       # SimBench is 15-minute; average to hourly for speed
DIM_KW = 4.2                   # §14a: the grid operator must leave at least 4.2 kW per device
BATTERY_KW, BATTERY_KWH, BATTERY_EFF = 125.0, 250.0, 0.92 ** 0.5
FEED_IN_CAP = 0.6
HP_SCALE = 1.8                 # 2040: SimBench heat pumps use ~2,400 kWh/yr; typical German homes ~4,300
EV_CHARGER_KW = 11.0           # 2040: home chargers at 11 kW instead of SimBench's ~7 kW
V_PLAN = (0.95, 1.05)          # planning band used here for the LV share of the voltage budget
V_LIMIT = (0.90, 1.10)         # EN 50160 limits at the customer connection
TOP_HOURS = 1500               # AC power flows only for the hours with the largest transformer flow
WORKERS = 4                    # each worker holds a grid and its profiles in memory

GRIDS = {
    "suburb": {"today": "1-LV-semiurb4--0-sw", "future": "1-LV-semiurb4--2-sw", "electrify": True},
    "village": {"today": "1-LV-rural1--0-sw", "future": "1-LV-rural1--2-sw", "electrify": False},
}
CASES = {
    "suburb": ["today", "2034", "2040", "2040_dim14a", "2040_smart_ev", "2040_battery", "2040_all"],
    "village": ["today", "2034", "2034_dim14a", "2034_smart_ev", "2034_battery", "2034_feed_cap", "2034_all"],
}


# ---------------------------------------------------------------- building a case
def load_grid(code):
    import simbench as sb
    net = sb.get_simbench_net(code)
    prof = sb.get_absolute_values(net, profiles_instead_of_study_cases=True)

    def hourly(df):
        return df.groupby(np.arange(len(df)) // STEP).mean()

    p = {k: hourly(v) for k, v in prof.items() if not v.empty}
    net.load["kind"] = net.load.profile.str.split("_").str[0]
    return net, p


def electrify(net, p):
    """2040 for the suburb: every household without one gets an air heat pump and a home charger.

    Uses SimBench's own heat-pump (Air) and home-charger (HLS) profiles, then sizes every heat pump
    and home charger to typical German values: heat pump consumption x1.8 (about 4,300 kWh a year)
    and 11 kW chargers (charging profile scaled to 11 kW, so about 1.5x the energy).
    """
    import pandapower as pp
    hh = net.load[net.load.kind.str.startswith("H0")]
    templates = {}
    for kind in ("Air", "HLS"):
        rows = net.load[net.load.kind == kind]
        i = rows.p_mw.sub(rows.p_mw.median()).abs().idxmin()     # the most typical device
        templates[kind] = (net.load.loc[i], p[("load", "p_mw")][i] / net.load.p_mw[i], p[("load", "q_mvar")][i] / max(net.load.p_mw[i], 1e-9))
    for bus in hh.bus.unique():
        have = set(net.load[net.load.bus == bus].kind)
        for kind in ("Air", "HLS"):
            if kind in have:
                continue
            row, shape_p, shape_q = templates[kind]
            idx = pp.create_load(net, bus, p_mw=row.p_mw, q_mvar=0, name=f"added {kind}", profile=row.profile)
            net.load.loc[idx, "kind"] = kind
            p[("load", "p_mw")][idx] = shape_p * row.p_mw
            p[("load", "q_mvar")][idx] = shape_q * row.p_mw
    for kinds, factor in ((["Air", "Soil"], HP_SCALE), (["HLS"], None)):
        for i in net.load.index[net.load.kind.isin(kinds)]:
            f = factor if factor else EV_CHARGER_KW / 1000 / net.load.p_mw[i]
            net.load.loc[i, "p_mw"] *= f
            p[("load", "p_mw")][i] *= f
            p[("load", "q_mvar")][i] *= f
    return net, p


def net_flow(net, p):
    """Active power through the transformer, MW (positive = from the MV grid), before losses."""
    flow = p[("load", "p_mw")].sum(axis=1)
    if ("sgen", "p_mw") in p:
        flow = flow - p[("sgen", "p_mw")].sum(axis=1)
    if ("storage", "p_mw") in p:
        flow = flow + p[("storage", "p_mw")].sum(axis=1)
    return flow.values


def dim14a(net, p, congested):
    """Cap heat pumps and wallboxes at 4.2 kW in congested hours. Returns curtailed energy, kWh."""
    P = p[("load", "p_mw")]
    cols = net.load.index[net.load.kind.isin(["Air", "Soil", "HLS", "APLS"])]
    before = P.loc[congested, cols].sum().sum()
    P.loc[congested, cols] = P.loc[congested, cols].clip(upper=DIM_KW / 1000)
    return (before - P.loc[congested, cols].sum().sum()) * 1000


def smart_ev(net, p):
    """Move each day's EV charging energy into the hours with the lowest other net load (water filling)."""
    P = p[("load", "p_mw")]
    ev = net.load.index[net.load.kind.isin(["HLS", "APLS"])]
    if not len(ev):
        return
    cap = net.load.p_mw[ev].sum()
    share = P[ev].sum() / P[ev].sum().sum()
    other = net_flow(net, p) - P[ev].sum(axis=1).values
    for d in range(len(P) // 24):
        h = slice(d * 24, d * 24 + 24)
        energy = P[ev].iloc[h].sum().sum()
        if energy <= 0:
            continue
        base = other[h]
        # find level L so that sum(clip(L - base, 0, cap)) = energy
        lo, hi = base.min(), base.max() + energy + cap
        for _ in range(50):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if np.clip(mid - base, 0, cap).sum() < energy else (lo, mid)
        charge = np.clip(hi - base, 0, cap)
        charge *= energy / charge.sum()
        P.iloc[h, P.columns.get_indexer(ev)] = np.outer(charge, share.values)


def battery(net, p, limit_mw, rest_soc):
    """Rule-based community battery at the transformer: shave import and export above `limit_mw`,
    then drift back to `rest_soc` (share of capacity) when there is headroom: nearly full where the
    grid's problem is evening import peaks, nearly empty where it is midday solar export.
    Adds a storage element; returns its series."""
    import pandapower as pp
    flow = net_flow(net, p)
    e_max, p_max = BATTERY_KWH / 1000, BATTERY_KW / 1000
    soc, out = e_max * rest_soc, np.zeros(len(flow))
    for t, f in enumerate(flow):
        if f > limit_mw:                       # import peak: discharge
            x = -min(p_max, f - limit_mw, soc * BATTERY_EFF)
        elif f < -limit_mw:                    # export peak: charge
            x = min(p_max, -limit_mw - f, (e_max - soc) / BATTERY_EFF)
        else:                                  # recover towards half full within the headroom
            target = e_max * rest_soc - soc
            if target > 0:
                x = min(p_max, target / BATTERY_EFF, limit_mw - f)
            else:
                x = -min(p_max, -target * BATTERY_EFF, f + limit_mw)
            x = max(x, 0) if target > 0 else min(x, 0)
        soc += x * BATTERY_EFF if x > 0 else x / BATTERY_EFF
        out[t] = x                             # pandapower storage: positive = charging
    lv_bus = net.trafo.lv_bus.iloc[0]
    idx = pp.create_storage(net, lv_bus, p_mw=0, max_e_mwh=e_max, name="community battery")
    if ("storage", "p_mw") not in p:
        p[("storage", "p_mw")] = pd.DataFrame(index=range(len(flow)))
    p[("storage", "p_mw")][idx] = out
    return out


# ---------------------------------------------------------------- running a case
def power_flows(net, p):
    import pandapower as pp
    L, Q = p[("load", "p_mw")][net.load.index].values, p[("load", "q_mvar")].reindex(columns=net.load.index, fill_value=0).values
    S = p[("sgen", "p_mw")][net.sgen.index].values if len(net.sgen) else None
    ST = p[("storage", "p_mw")][net.storage.index].values if len(net.storage) else None
    n = len(L)
    # Overloads and voltage problems only occur when a lot of power flows through the grid, so the
    # full AC power flow runs for the TOP_HOURS hours with the largest flow (either direction).
    # The other hours stay empty (NaN) and count as problem-free.
    hours = np.sort(np.argsort(-np.abs(net_flow(net, p)))[:TOP_HOURS])
    res = {k: np.full(n, np.nan) for k in ("trafo", "line", "vmin", "vmax")}
    line_max = np.zeros(len(net.line))
    for j, i in enumerate(hours):
        net.load.p_mw, net.load.q_mvar = L[i], Q[i]
        if S is not None:
            net.sgen.p_mw = S[i]
        if ST is not None:
            net.storage.p_mw = ST[i]
        pp.runpp(net, init="results" if j else "auto", numba=True)
        res["trafo"][i] = net.res_trafo.loading_percent.max()
        lp = net.res_line.loading_percent.values
        res["line"][i] = lp.max()
        line_max = np.maximum(line_max, lp)
        res["vmin"][i], res["vmax"][i] = net.res_bus.vm_pu.min(), net.res_bus.vm_pu.max()
    return pd.DataFrame(res), line_max


def congested_hours(h):
    return ((h.trafo > 100) | (h.line > 100) | (h.vmin < V_PLAN[0]) | (h.vmax > V_PLAN[1])).values


def run_case(grid, case):
    cfg = GRIDS[grid]
    year = case.split("_")[0]
    net, p = load_grid(cfg["today"] if year == "today" else cfg["future"])
    if year == "2040":
        net, p = electrify(net, p)
    flex = case.split("_", 1)[1] if "_" in case else ""
    info = {"grid": grid, "case": case, "curtailed_hp_ev_kwh": 0.0, "curtailed_pv_kwh": 0.0}
    sn = net.trafo.sn_mva.iloc[0]

    if flex in ("feed_cap", "all") and len(net.sgen) and grid == "village":
        S = p[("sgen", "p_mw")]
        rated = net.sgen.p_mw[S.columns].values
        capped = S.clip(upper=FEED_IN_CAP * rated, axis=1)
        info["curtailed_pv_kwh"] = float((S - capped).sum().sum() * 1000)
        p[("sgen", "p_mw")] = capped
    if flex in ("smart_ev", "all"):
        smart_ev(net, p)
    if flex in ("battery", "all"):
        battery(net, p, limit_mw=0.95 * sn, rest_soc=0.1 if grid == "village" else 0.9)
    if flex in ("dim14a", "all"):
        # the DSO dims in the hours its uncontrolled forecast shows congestion
        h0, _ = power_flows(net, {k: v.copy() for k, v in p.items()})
        # dimming only helps against overloads and low voltage, not against voltage rise from solar
        load_driven = ((h0.trafo > 100) | (h0.line > 100) | (h0.vmin < V_PLAN[0])).values & (net_flow(net, p) > 0)
        info["curtailed_hp_ev_kwh"] = dim14a(net, p, load_driven)

    if not flex and year != "today":
        # battery a grid would need at the transformer to keep it below 95% all year, by daily energy
        flow, lim = net_flow(net, p), 0.95 * sn
        excess = np.maximum(flow - lim, 0) + np.maximum(-flow - lim, 0)
        info["battery_needed_kw"] = float(excess.max() * 1000)
        info["battery_needed_kwh"] = float(excess[: len(excess) // 24 * 24].reshape(-1, 24).sum(axis=1).max() * 1000 / BATTERY_EFF)
        info["pv_profile_max_share"] = float((p[("sgen", "p_mw")].max() / net.sgen.p_mw[p[("sgen", "p_mw")].columns]).max()) if len(net.sgen) else None
    h, line_max = power_flows(net, p)
    over = line_max > 100
    info.update({
        "trafo_kva": sn * 1000,
        "trafo_max_pct": float(h.trafo.max()), "trafo_hours_over": int((h.trafo > 100).sum()),
        "line_max_pct": float(h.line.max()), "line_hours_over": int((h.line > 100).sum()),
        "km_lines_over": float(net.line.length_km[over].sum()), "km_lines_total": float(net.line.length_km.sum()),
        "vmin": float(h.vmin.min()), "vmax": float(h.vmax.max()),
        "hours_outside_plan_band": int(((h.vmin < V_PLAN[0]) | (h.vmax > V_PLAN[1])).sum()),
        "hours_outside_en50160": int(((h.vmin < V_LIMIT[0]) | (h.vmax > V_LIMIT[1])).sum()),
        "congested_hours": int(congested_hours(h).sum()),
        "devices": net.load.kind.value_counts().reindex(["Air", "Soil", "HLS", "APLS"], fill_value=0).to_dict(),
        "pv_kw": float(net.sgen.p_mw.sum() * 1000) if len(net.sgen) else 0.0,
        "hp_ev_kwh": float(p[("load", "p_mw")][net.load.index[net.load.kind.isin(["Air", "Soil", "HLS", "APLS"])]].sum().sum() * 1000),
        "overload_hours": int(((h.trafo > 100) | (h.line > 100)).sum()),
        "voltage_rise_hours": int((h.vmax > V_PLAN[1]).sum()),
        "low_voltage_hours": int((h.vmin < V_PLAN[0]).sum()),
    })
    print(f"{grid:8s} {case:16s} trafo {info['trafo_max_pct']:5.0f}% ({info['trafo_hours_over']:4d} h)  "
          f"lines {info['line_max_pct']:5.0f}% ({info['line_hours_over']:4d} h)  "
          f"V {info['vmin']:.3f}-{info['vmax']:.3f} ({info['hours_outside_plan_band']:4d} h)", flush=True)
    return info


LABEL = {"today": "Today", "2034": "2034, no control", "2040": "2040, no control",
         "dim14a": "+ §14a dimming", "smart_ev": "+ smart EV charging", "battery": "+ community battery",
         "feed_cap": "+ 60% solar feed-in cap", "all": "+ all options together"}
COLOR = {"today": "#9aa1a9", "none": "#1b1f24", "dim14a": "#8a4fbf", "smart_ev": "#1a7f4b",
         "battery": "#2b6a99", "feed_cap": "#d9a40e", "all": "#d95f0e"}


def label(case):
    if "_" in case:
        return LABEL[case.split("_", 1)[1]]
    return LABEL[case]


def color(case):
    if case == "today":
        return COLOR["today"]
    return COLOR[case.split("_", 1)[1]] if "_" in case else COLOR["none"]


def chart(summary):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    for ax, grid, title in zip(axes, ["suburb", "village"], ["Suburb: heat pumps and EVs", "Village: rooftop solar"]):
        rows = [r for r in summary if r["grid"] == grid]
        y = np.arange(len(rows))[::-1]
        ax.barh(y, [r["congested_hours"] for r in rows], color=[color(r["case"]) for r in rows])
        for yi, r in zip(y, rows):
            ax.text(r["congested_hours"] + 5, yi, f"{r['congested_hours']:,}", va="center", fontsize=9)
        ax.set_yticks(y, [label(r["case"]) for r in rows])
        ax.set_xlabel("Hours a year with an overload or voltage problem")
        ax.set_title(title, loc="left")
    fig.tight_layout()
    fig.savefig(HERE / "congestion_hours.png", dpi=140)
    plt.close(fig)


def main():
    jobs = [(g, c) for g, cs in CASES.items() for c in cs]
    with ProcessPoolExecutor(max_workers=min(len(jobs), WORKERS, os.cpu_count() or 4)) as ex:
        results = list(ex.map(run_case, *zip(*jobs)))
    (HERE / "results.json").write_text(json.dumps(results, indent=2))
    chart(results)


if __name__ == "__main__":
    main()

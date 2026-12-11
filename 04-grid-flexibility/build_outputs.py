"""Charts and the self-contained page (grid_flexibility.html) from the results of grid_study.py."""
import json
from datetime import datetime
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).parent
RES = HERE / "results"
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


def duration_curve(grid, case, col="trafo", points=200):
    h = pd.read_csv(RES / f"hourly_{grid}_{case}.csv")
    s = np.sort(h[col].dropna().values)[::-1]
    idx = np.unique(np.concatenate([np.arange(0, 400, 2), np.linspace(0, len(s) - 1, points).astype(int)]))
    return {"x": idx.tolist(), "y": s[idx].round(1).tolist()}


def charts(summary):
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

    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    for ax, grid, col, ttl in [(axes[0], "suburb", "line", "Suburb: most loaded cable"),
                               (axes[1], "village", "trafo", "Village: transformer")]:
        for r in [r for r in summary if r["grid"] == grid]:
            h = pd.read_csv(RES / f"hourly_{grid}_{r['case']}.csv")
            s = np.sort(h[col].dropna().values)[::-1][:1500]
            ax.plot(s, color=color(r["case"]), lw=1.6, label=label(r["case"]))
        ax.axhline(100, color="#c00", lw=1, ls="--")
        ax.set_xlabel("Hours of the year, sorted from most to least loaded")
        ax.set_ylabel("Loading, % of rating")
        ax.set_title(ttl, loc="left")
        ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(HERE / "duration_curves.png", dpi=140)
    plt.close(fig)


def main():
    summary = json.loads((RES / "summary.json").read_text())
    charts(summary)
    curves = {}
    for r in summary:
        col = "line" if r["grid"] == "suburb" else "trafo"
        curves[f"{r['grid']}/{r['case']}"] = duration_curve(r["grid"], r["case"], col)
    data = {"generated": datetime.now().strftime("%Y-%m-%d %H:%M"), "summary": summary, "curves": curves,
            "labels": {r["case"]: label(r["case"]) for r in summary},
            "colors": {r["case"]: color(r["case"]) for r in summary}}
    html = (HERE / "page_template.html").read_text(encoding="utf-8")
    (HERE / "grid_flexibility.html").write_text(html.replace("__DATA__", json.dumps(data)), encoding="utf-8")
    print("wrote charts and grid_flexibility.html")


if __name__ == "__main__":
    main()

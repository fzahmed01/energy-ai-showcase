"""German day-ahead price forecaster: model, walk-forward backtest and chart.

Run fetch_data.py first (writes data/raw.csv), then:  python forecast.py
Outputs: results.csv (hourly backtest, also used by project 03) and backtest_week.png
"""
import json
from pathlib import Path

import holidays
import matplotlib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor as HGB
from sklearn.inspection import permutation_importance

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).parent
TZ = "Europe/Berlin"
TEST_DAYS = 180      # length of the walk-forward backtest
BLOCK_DAYS = 30      # the model is retrained every 30 days, on data before the block only
FEATURES = ["load_fc", "wind_on_fc", "wind_off_fc", "solar_fc", "residual_load",
            "hour", "dow", "month", "holiday",
            "lag24", "lag168", "prev_day_mean", "prev_7d_mean"]
LABELS = {"load_fc": "Load forecast", "wind_on_fc": "Onshore wind forecast",
          "wind_off_fc": "Offshore wind forecast", "solar_fc": "Solar forecast",
          "residual_load": "Residual load (load minus wind and solar)", "hour": "Hour of day",
          "dow": "Day of week", "month": "Month", "holiday": "Public holiday",
          "lag24": "Price, same hour yesterday", "lag168": "Price, same hour last week",
          "prev_day_mean": "Yesterday's mean price", "prev_7d_mean": "Last 7 days' mean price"}


def load_features():
    df = pd.read_csv(HERE / "data" / "raw.csv", index_col=0, parse_dates=True)
    df.index = df.index.tz_convert(TZ)
    df = df[~df.index.duplicated()]
    df["residual_load"] = df.load_fc - df.wind_on_fc.fillna(0) - df.wind_off_fc.fillna(0) - df.solar_fc.fillna(0)
    df["hour"] = df.index.hour
    df["dow"] = df.index.day_of_week
    df["month"] = df.index.month
    de = holidays.Germany(years=range(df.index.year.min(), df.index.year.max() + 2))
    df["holiday"] = [int(d in de) for d in df.index.date]
    # Everything below only uses prices that are published before the day-ahead auction of day D.
    df["lag24"] = df.price.shift(24, freq="h").reindex(df.index)
    df["lag168"] = df.price.shift(168, freq="h").reindex(df.index)
    daily = df.price.resample("D").mean()
    prev_day = daily.shift(1)
    prev_7d = daily.shift(1).rolling(7, min_periods=4).mean()
    day = df.index.normalize()
    df["prev_day_mean"] = prev_day.reindex(day).values
    df["prev_7d_mean"] = prev_7d.reindex(day).values
    return df


class Model:
    """Gradient boosting point forecast plus a conformal 80% band.

    The band uses split-conformal calibration: a model trained without the last 60 days
    is scored on those 60 days, and the 10th/90th percentiles of its errors, per 6-hour
    block of the day, are added to the forecast. In the backtest the band is then
    recalibrated every day from the model's own errors over the previous 30 days (see
    rolling_band), which is what an operator running it daily would do.
    """
    CAL_DAYS = 60

    @staticmethod
    def _hgb(train):
        return HGB(max_iter=300, learning_rate=0.06, max_leaf_nodes=24, min_samples_leaf=30,
                   l2_regularization=1.0, random_state=0).fit(train[FEATURES], train.price)

    def __init__(self, train):
        train = train.dropna(subset=["prev_7d_mean"])
        self.m = self._hgb(train)
        cut = train.index.max() - pd.Timedelta(days=self.CAL_DAYS)
        early, cal = train[train.index <= cut], train[train.index > cut]
        err = cal.price - self._hgb(early).predict(cal[FEATURES])
        grp = cal.hour // 6
        self.q = err.groupby(grp).quantile([0.1, 0.9]).unstack()

    def predict(self, X):
        f = self.m.predict(X[FEATURES])
        q = self.q.reindex(X.hour.values // 6).values
        return pd.DataFrame({"forecast": f, "p10": f + q[:, 0], "p90": f + q[:, 1]}, index=X.index)


def rolling_band(res, window_days=30):
    """Recalibrate the 80% band each day from the out-of-sample errors of the previous days.

    Uses only errors from days that have already been settled, so nothing leaks from the future.
    The first `window_days` keep the band from the model's own calibration window.
    """
    res = res.copy()
    err = res.price - res.forecast
    days = res.index.normalize()
    block = res.index.hour // 6
    for d in days.unique()[window_days:]:
        past = (days < d) & (days >= d - pd.Timedelta(days=window_days))
        today = days == d
        q = err[past].groupby(block[past]).quantile([0.1, 0.9]).unstack()
        qq = q.reindex(block[today]).values
        res.loc[today, "p10"] = res.forecast[today] + qq[:, 0]
        res.loc[today, "p90"] = res.forecast[today] + qq[:, 1]
    return res


def backtest(df):
    labelled = df.dropna(subset=["price", "lag168", "load_fc"])
    last_day = labelled.index.normalize().max()
    test_start = last_day - pd.Timedelta(days=TEST_DAYS - 1)
    out = []
    for b0 in pd.date_range(test_start, last_day, freq=f"{BLOCK_DAYS}D"):
        b1 = min(b0 + pd.Timedelta(days=BLOCK_DAYS), last_day + pd.Timedelta(days=1))
        train, test = labelled[labelled.index < b0], labelled[(labelled.index >= b0) & (labelled.index < b1)]
        res = test[["price", "lag24", "lag168"]].join(Model(train).predict(test))
        out.append(res)
        print(f"block {b0.date()} .. {b1.date()}: trained on {len(train)} h, tested on {len(test)} h")
    res = rolling_band(pd.concat(out))
    return res, labelled


def metrics(res):
    def block(pred):
        e = res.price - pred
        return {"mae": float(e.abs().mean()), "rmse": float(np.sqrt((e ** 2).mean()))}
    m = {"model": block(res.forecast), "naive_yesterday": block(res.lag24), "naive_last_week": block(res.lag168)}
    m["coverage_80"] = float(((res.price >= res.p10) & (res.price <= res.p90)).mean())
    m["mean_price"] = float(res.price.mean())
    m["hours"] = int(len(res))
    m["period"] = [str(res.index.min().date()), str(res.index.max().date())]
    m["mae_gain_vs_best_naive"] = 1 - m["model"]["mae"] / min(m["naive_yesterday"]["mae"], m["naive_last_week"]["mae"])
    # a month-by-month view shows whether the edge is stable
    mon = res.assign(e_m=(res.price - res.forecast).abs(), e_n=(res.price - res.lag24).abs()).groupby(res.index.strftime("%Y-%m"))
    m["by_month"] = [{"month": k, "model": float(g.e_m.mean()), "naive": float(g.e_n.mean())} for k, g in mon]
    byh = res.assign(e_m=(res.price - res.forecast).abs(), e_n=(res.price - res.lag24).abs()).groupby(res.index.hour)
    m["by_hour"] = [{"hour": int(h), "model": float(g.e_m.mean()), "naive": float(g.e_n.mean())} for h, g in byh]
    return m


def importance(df, labelled):
    cut = labelled.index.max() - pd.Timedelta(days=60)
    train, test = labelled[labelled.index < cut], labelled[labelled.index >= cut]
    train = train.dropna(subset=["prev_7d_mean"])
    model = Model._hgb(train)
    r = permutation_importance(model, test[FEATURES], test.price, n_repeats=5,
                               random_state=0, scoring="neg_mean_absolute_error")
    imp = pd.Series(r.importances_mean, index=FEATURES).sort_values(ascending=False)
    return [{"feature": LABELS[k], "mae_increase": float(v)} for k, v in imp.items()]


def charts(res):
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    # biggest-spread week in the backtest
    wk = res.price.resample("7D").agg(lambda s: s.max() - s.min()).idxmax()
    w = res[(res.index >= wk) & (res.index < wk + pd.Timedelta(days=7))]
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.fill_between(w.index, w.p10, w.p90, color="#9ecae1", alpha=0.5, label="80% band")
    ax.plot(w.index, w.price, color="#222", lw=1.6, label="Actual day-ahead price")
    ax.plot(w.index, w.forecast, color="#d95f0e", lw=1.4, label="Forecast")
    ax.set_ylabel("EUR/MWh")
    ax.set_title("Hardest week of the backtest: forecast against actual price")
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.1))
    fig.tight_layout()
    fig.savefig(HERE / "backtest_week.png", dpi=140)
    plt.close(fig)



def main():
    df = load_features()
    res, labelled = backtest(df)
    m = metrics(res)
    imp = importance(df, labelled)
    res.round(2).to_csv(HERE / "results.csv", index_label="time_local")
    charts(res)

    print(json.dumps({k: v for k, v in m.items() if k not in ("by_hour", "by_month")}, indent=2))
    print("top drivers:", imp[:5])


if __name__ == "__main__":
    main()

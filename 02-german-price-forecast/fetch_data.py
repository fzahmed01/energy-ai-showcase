"""Download German day-ahead prices and fundamentals forecasts from Energy-Charts.

Source: Fraunhofer ISE Energy-Charts API (prices: CC BY 4.0, Bundesnetzagentur | SMARD.de).
No API key needed. Output: data/raw.csv with hourly values, UTC timestamps.
"""
from pathlib import Path
import time
import pandas as pd
import requests

API = "https://api.energy-charts.info"
START = "2024-01-01"
OUT = Path(__file__).parent / "data" / "raw.csv"


def get(path, params):
    for wait in (2, 10, 30, 60, 120):
        r = requests.get(f"{API}/{path}", params=params, timeout=60)
        if r.status_code != 429:
            r.raise_for_status()
            time.sleep(1.0)  # be polite: the API rate-limits bursts
            return r.json()
        time.sleep(wait)
    r.raise_for_status()


def chunks(start, end):
    # yearly chunks: ~15 requests in total, well under the API's rate limit
    edges = pd.date_range(start, end, freq="YS").union([pd.Timestamp(start), pd.Timestamp(end)])
    for a, b in zip(edges[:-1], edges[1:]):
        yield a.strftime("%Y-%m-%d"), b.strftime("%Y-%m-%d")


def series(path, params, key, start, end, name):
    cache = OUT.parent / f"{name}.csv"
    if cache.exists() and pd.Timestamp.fromtimestamp(cache.stat().st_mtime) > pd.Timestamp.now() - pd.Timedelta(hours=1):
        return pd.read_csv(cache, index_col=0, parse_dates=True).iloc[:, 0]
    parts = []
    for a, b in chunks(start, end):
        j = get(path, {**params, "start": a, "end": b})
        s = pd.Series(j[key], index=pd.to_datetime(j["unix_seconds"], unit="s", utc=True), dtype="float64")
        parts.append(s)
    s = pd.concat(parts)
    s = s[~s.index.duplicated()]
    s = s.resample("h").mean()  # prices went 15-min in late 2025: average to hourly
    OUT.parent.mkdir(exist_ok=True)
    s.rename(name).to_csv(cache)
    print(f"{name}: {s.notna().sum()} hours")
    return s


def main():
    end = (pd.Timestamp.now(tz="UTC").normalize() + pd.Timedelta(days=3)).strftime("%Y-%m-%d")
    cols = {"price": series("price", {"bzn": "DE-LU"}, "price", START, end, "price")}
    for name, typ in [("load_fc", "load"), ("wind_on_fc", "wind_onshore"),
                      ("wind_off_fc", "wind_offshore"), ("solar_fc", "solar")]:
        cols[name] = series("public_power_forecast",
                            {"country": "de", "production_type": typ, "forecast_type": "day-ahead"},
                            "forecast_values", START, end, name)
    df = pd.DataFrame(cols)
    OUT.parent.mkdir(exist_ok=True)
    df.to_csv(OUT, index_label="time_utc")
    print(df.tail(30).to_string())
    print(df.shape, "price rows:", df.price.notna().sum())


if __name__ == "__main__":
    main()

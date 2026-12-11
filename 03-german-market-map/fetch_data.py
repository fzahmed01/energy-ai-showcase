"""Download the open market data behind the community-battery revenue stack.

- Day-ahead prices, DE-LU: Energy-Charts API (CC BY 4.0, Bundesnetzagentur | SMARD.de)
- FCR and aFRR capacity auction results: regelleistung.net, the German TSOs' balancing platform

Writes data/prices.csv (15-minute) and data/balancing.csv (one row per 4-hour product).
Files are cached, so a rerun only fetches what is missing.
"""
import io
import time
from pathlib import Path

import pandas as pd
import requests

HERE = Path(__file__).parent
DATA = HERE / "data"
START, END = "2026-01-01", "2026-12-11"   # END is exclusive: 1 Jan to 10 Dec 2026
EC = "https://api.energy-charts.info/price"
RL = "https://www.regelleistung.net/apps/cpp-publisher/api/v1/download/tenders/resultsoverview"


def get(url, params, retries=5):
    for wait in (2, 10, 30, 60, 120)[:retries]:
        r = requests.get(url, params=params, timeout=60)
        if r.status_code != 429 and r.status_code < 500:
            r.raise_for_status()
            return r
        time.sleep(wait)
    r.raise_for_status()


def prices():
    # Energy-Charts publishes day-ahead prices only; there is no open source for intraday prices
    j = get(EC, {"bzn": "DE-LU", "start": START, "end": END}).json()
    s = pd.Series(j["price"], index=pd.to_datetime(j["unix_seconds"], unit="s", utc=True), dtype="float64")
    df = pd.DataFrame({"day_ahead": s[~s.index.duplicated()]}).tz_convert("Europe/Berlin")
    df = df[(df.index >= pd.Timestamp(START, tz="Europe/Berlin")) & (df.index < pd.Timestamp(END, tz="Europe/Berlin"))]
    df.to_csv(DATA / "prices.csv", index_label="time")
    print("prices:", df.shape, df.notna().sum().to_dict())


def balancing():
    cache = DATA / "balancing_raw"
    cache.mkdir(exist_ok=True)
    rows = []
    for day in pd.date_range(START, END, inclusive="left"):
        d = day.strftime("%Y-%m-%d")
        for prod in ("FCR", "aFRR"):
            f = cache / f"{prod}_{d}.xlsx"
            if not f.exists():
                f.write_bytes(get(RL, {"date": d, "exportFormat": "xlsx", "market": "CAPACITY", "productTypes": prod}).content)
                time.sleep(0.3)
            x = pd.read_excel(f)
            if prod == "FCR":
                # pay-as-cleared, EUR per MW for the whole 4-hour block, symmetric product
                for _, r in x.iterrows():
                    rows.append({"date": d, "product": "FCR", "block": r.PRODUCTNAME[-5:],
                                 "eur_per_mw_block": r["GERMANY_SETTLEMENTCAPACITY_PRICE_[EUR/MW]"]})
            else:
                # pay-as-bid: use the volume-weighted average price, (EUR/MW)/h, times 4 hours
                for _, r in x.iterrows():
                    rows.append({"date": d, "product": "aFRR_" + r.PRODUCT[:3], "block": r.PRODUCT[-5:],
                                 "eur_per_mw_block": 4 * r["GERMANY_AVERAGE_CAPACITY_PRICE_[(EUR/MW)/h]"]})
        if day.day == 1:
            print("balancing:", d)
    df = pd.DataFrame(rows)
    df.to_csv(DATA / "balancing.csv", index=False)
    print("balancing:", df.shape, df.groupby("product").eur_per_mw_block.sum().round(0).to_dict())


if __name__ == "__main__":
    import warnings
    warnings.filterwarnings("ignore", category=UserWarning)
    DATA.mkdir(exist_ok=True)
    prices()
    balancing()

"""Combine markets.json, revenue.json and tracker.json into one self-contained page: market_map.html."""
import json
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).parent


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def main():
    data = {"generated": datetime.now().strftime("%Y-%m-%d %H:%M"), "markets": load("markets.json"),
            "revenue": load("revenue.json"), "tracker": load("tracker.json")}
    html = (HERE / "page_template.html").read_text(encoding="utf-8")
    # keep "</script>" in feed text from closing the script tag
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    (HERE / "market_map.html").write_text(html.replace("__DATA__", payload), encoding="utf-8")
    print("wrote market_map.html")


if __name__ == "__main__":
    main()

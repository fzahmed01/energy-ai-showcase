# 03 · German electricity market map

**Question:** which German electricity markets can a community battery actually reach in 2026, and what would each be worth?

**Short answer:** few directly, and the money sits behind an aggregator. Of 19 markets across six levels, a 250 kWh / 125 kW community battery can join only **3** on its own: energy sharing, shared building supply and a dynamic tariff. The best-paying ones, the balancing reserves, are open only through an aggregator's pool, because their minimum bid is 1 MW. On 2026 data, a battery earns most by selling **aFRR capacity: about 200,000 € per MW per year**, almost twice what day-ahead trading brings. Scaled to the community battery, that is about 25,000 € a year before the aggregator's share.

`market_map.html` is the interactive page: the full map, the revenue check and a tracker of new decisions, in one file that opens in any browser.

## The map: six levels, 19 markets

| Level | Markets | What a community battery can do |
|:--|:--|:--|
| Wholesale energy | Futures, day-ahead auction, intraday, PPAs | Trade day-ahead and intraday only through a direct marketer or aggregator |
| System balancing | FCR, aFRR, mFRR, imbalance settlement | Join a prequalified pool run by an aggregator (1 MW minimum) |
| Adequacy and capacity | Capacity and grid reserve, StromVKG capacity tenders | Not yet. Whether pooled flexibility gets a route into the later capacity tenders is still open |
| Networks and congestion | Redispatch 2.0, "use instead of curtail" (§13k EnWG), local flexibility markets | Redispatch is a duty from 100 kW. Local flexibility markets fit best but are still pilots |
| Distribution and local | §14a grid-fee reductions, energy sharing (§42c), shared building supply (§42b), dynamic tariffs (§41a) | **Directly**: share the community's solar, use it in the building, follow the day-ahead price |
| Renewable support | EEG feed-in tariff and market premium, guarantees of origin | Shift solar output out of negative-price hours, which new plants are no longer paid for |

| Access for the community battery | Markets |
|:--|--:|
| Direct | 3 |
| Through an aggregator | 5 |
| A duty or regulated payment | 4 |
| Emerging (pilots, rules being designed) | 4 |
| Not open | 3 |

Each card on the page lists the operator, timing, minimum size, pricing and a source link. The map is in `markets.json`, so it can be corrected or extended without touching code.

## What a battery could earn (2026)

![Revenue by market](revenue_stack.png)

For a 1 MW / 2 MWh battery, 1 January to 10 December 2026, annualised:

| Use | € per MW per year | Note |
|:--|--:|:--|
| Day-ahead arbitrage, with the project 02 forecast | 99,000 | Realistic: schedules on the forecast, settles at actual prices |
| Day-ahead arbitrage, perfect foresight | 108,000 | Upper bound |
| FCR capacity | 156,000 | All bids accepted at the clearing price |
| aFRR capacity, up and down | 201,000 | All bids accepted at the average price |
| Switch to the best market each day | 205,000 | aFRR wins on 80% of days |

Three findings:

- **Balancing pays most, but it is fading.** FCR and aFRR prices peaked from April to September and fell sharply in autumn, as more large batteries came online. In November and December, day-ahead arbitrage earned about as much as balancing.

![Monthly revenue by market](revenue_monthly.png)

- **The project 02 forecast captures 91% of the perfect-foresight profit.** Over June to December, scheduling a battery on the forecast earned 91% of what perfect knowledge of prices would have. Getting the daily price shape right matters more than getting each hour exactly right.
- **Size is the barrier, not technology.** Every high-value market needs 1 MW and TSO prequalification. For energy communities, the real design choice is which aggregator to work with and on what terms. That is a natural topic for Horizon Europe and LIFE Clean Energy Transition projects.

## The tracker

`tracker.py` reads the public RSS feeds of the Bundesnetzagentur and SMARD, keeps items about electricity markets and tags each by level, using German keywords. Each run adds new items to `tracker.json`, so running it weekly builds a history. With `--summarise`, Claude writes a one-sentence English summary of each new item and checks the tags. That step is optional and needs your own Anthropic credentials. Every item links to its source.

## How it works

- **Prices:** day-ahead prices for DE-LU from the [Energy-Charts](https://energy-charts.info) API (CC BY 4.0, Bundesnetzagentur | SMARD.de), at 15-minute resolution.
- **Balancing:** daily FCR and aFRR capacity auction results from [regelleistung.net](https://www.regelleistung.net), the German TSOs' balancing platform. FCR is pay-as-cleared. For aFRR, which is pay-as-bid, the average accepted price is used.
- **Arbitrage:** a linear programme per day (scipy/HiGHS): 88% round-trip efficiency, at most 1.5 full cycles a day, half full at the start and end of each day.
- **Not included:** intraday trading, because there is no open source for German intraday prices and its wider spreads would add to arbitrage revenue. Also not included: aFRR and mFRR activation energy, prequalification costs, aggregator fees, battery degradation and grid fees. Balancing figures assume every bid is accepted, so treat them as upper bounds.
- **Stacking:** markets cannot all be used at full size at once. The same MW sold as FCR cannot also trade day-ahead. The "switch each day" row shows the value of choosing the best market daily.
- **Rules:** the map is written by hand from the EnWG, the EEG, BNetzA decisions and the market operators' rules, as of December 2026. It is a plain-language guide, not legal advice.

Run it yourself:

```bash
pip install pandas numpy scipy matplotlib requests openpyxl feedparser
python fetch_data.py      # about 10 minutes the first time: one file per day and product, then cached
python revenue_stack.py   # revenue.json and the two charts
python tracker.py         # add --summarise for English summaries (pip install anthropic pydantic; then ant auth login, or set ANTHROPIC_API_KEY)
python build_page.py      # market_map.html
```

# 05 · Data centre flexibility

**Question:** if a German data centre can move part of its daily computing (backups, AI training, batch jobs) to other hours of the same day, what does it gain?

**Short answer:** moving **20%** of the daily computing to the cheapest hours cuts a 10 MW site's wholesale power cost by **9%, about 670k € a year** (2025 prices). Its electricity also gets greener: the wind and solar share rises from 43% to 47%. Cheap hours and green hours are mostly the same hours.

![Data centre load following cheap hours, and savings by flexible share](data_centre_flexibility.png)

## Results (10 MW site, calendar year 2025)

| Flexible share of daily computing | Saving, cheapest hours | Wind and solar share |
|:--|--:|--:|
| 0% (flat) | – | 43% |
| 10% | 412k € (5%) | 46% |
| **20%** | **674k € (9%)** | **47%** |
| 30% | 838k € (11%) | 47% |
| 40% | 963k € (12%) | 48% |

Shifting to the *greenest* hours instead of the cheapest gives nearly the same result: about 10% less saving for half a percentage point more wind and solar. Each extra 10% of flexibility is worth less than the one before, because the cheapest hours of the day fill up first.

## Why this matters

- **For data centre operators:** the Energy Efficiency Act (EnEfG) requires 100% renewable electricity from 2027. Running flexible workloads when wind and solar are plentiful makes that claim real hour by hour, not just on paper, and saves money at the same time.
- **For the grid:** a large site that can move load is a flexible resource, just like the batteries, heat pumps and EVs in [project 01](../01-community-battery-flexibility/) and [project 04](../04-grid-flexibility/). It can also sell that flexibility in the markets in [project 03](../03-german-market-map/).
- **For EU projects:** coupling computing with renewables, cooling and waste-heat reuse is the core of projects like HYCOOL-IT.

## How it works

- **Data:** the German day-ahead prices and the forecast load, wind and solar from [project 02](../02-german-price-forecast/) (Energy-Charts, Fraunhofer ISE), hourly, 2025.
- **Flat case:** the site draws 10 MW every hour.
- **Flexible case:** a firm part runs flat. The flexible part of each day's energy goes to that day's cheapest (or greenest) hours. The site never exceeds 14 MW, and nothing moves from one day to the next.
- **Wind and solar share** is forecast wind plus solar divided by forecast load in each hour, a simple proxy for how green the grid is.
- **Limits:** only the wholesale energy price is counted, not grid fees or taxes. It assumes a perfect day-ahead view of prices, which is close to reality because the day-ahead auction sets them the day before.

Run it yourself (a few seconds):

```bash
pip install pandas numpy matplotlib
python analysis.py
```

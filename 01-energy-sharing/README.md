# 01 · Energy sharing

**Question:** since June 2026, people in Germany can share solar power with their neighbours through the public grid. What does that really save a neighbourhood in Cologne?

**Short answer:** for four apartment buildings sharing one 30 kWp solar roof, sharing between buildings adds about **1,490 € a year**, or **62 € per neighbouring flat**. That is before the cost of smart meters, billing and selling the left-over power. If those cost more than 62 € per flat, the gain is gone. The rules now allow sharing, but the margin is thin.

![Charges on shared solar power, and yearly gain by option](energy_sharing.png)

## Results (per year, before running costs)

| Option | Solar power used locally | Gain for all households together |
|:--|--:|--:|
| 1. No sharing: sell all solar power to the grid | 0% | – |
| 2. Share inside the building (§42b EnWG) | 28% | 855 € |
| **3. Also share with three neighbouring buildings (§42c EnWG)** | **71%** | **2,342 €** |

A kWh shared inside the building carries no grid charges. A kWh shared with the building next door still pays **10.8 ct** in grid fee, levies and concession fee. The solar building also loses its fixed feed-in tariff for the left-over power, which must be sold on the market instead.

**What changes the extra gain from sharing between buildings:**

| If... | Extra gain per neighbouring flat |
|:--|--:|
| Main case | 62 € |
| Neighbours already have a cheaper supplier (27 ct instead of 31.5 ct) | 39 € |
| Only one neighbouring building joins | 42 € |
| Electricity tax is charged on the shared power | 49 € |
| The grid fee is 9 ct instead of 3.8 ct, at the same retail price | 30 € |

There is one more risk: neighbours still need a normal supplier for the rest of their power. If that supplier charges 3.1 ct per kWh more because it sells them less, the extra gain is gone.

## Why this matters

- **For neighbourhoods:** start inside the building, where the rules are simpler and no grid charges apply. Sharing between buildings needs several buildings and very low running costs.
- **For policy:** a lower grid fee for power shared locally would improve the case directly.
- **For flexibility:** only power used in the same 15 minutes counts as shared. Moving EV charging, heat pumps or batteries into sunny hours raises the shared amount, which links this project to [project 04](../04-grid-flexibility/).

## How it works

- **Homes:** four buildings with 8 flats each, 2,500 kWh per flat and year. The 15-minute use patterns are the five household profiles of [SimBench](https://simbench.de/en/), a German grid dataset.
- **Solar:** 30 kWp in Cologne, facing south, from the EU's [PVGIS](https://re.jrc.ec.europa.eu/pvg_tools/en/) (968 kWh per kWp, weather year 2016).
- **Sharing:** in each 15 minutes, the solar building uses its own power first, then the neighbours, and the rest is sold.
- **Gain** is counted for all households together, so the price they agree between them does not change it. Any price from 8.7 to 20.6 ct per kWh leaves both sides better off, before running costs.
- **Prices** are in [prices.csv](prices.csv): supplier price from [RheinEnergie](https://www.rheinenergie.com/ueber-uns/newsroom/presse/nachrichten/nachricht_77315.html), grid and concession fees from [RheinNetz](https://web.cdn.rheinnetz.de/cms/dokumente/netzentgelte-strom/netzentgelte-strom-ab-dem-01.01.2026.pdf), all 2026.
- **Rules:** [§42b](https://www.gesetze-im-internet.de/enwg_2005/__42b.html) and [§42c EnWG](https://www.gesetze-im-internet.de/enwg_2005/__42c.html), and the [Federal Network Agency's page](https://www.bundesnetzagentur.de/DE/Vportal/Energie/Energy_Sharing/start.html) on grid charges and selling left-over power. The loss of the feed-in tariff is explained by the [solar association SFV](https://www.sfv.de/anspruch-einspeiseverguetung-energy-sharing).

**Limits:** the cost of the solar roof is left out because it is the same in all three options. Running costs are not included in options 2 or 3. The main case assumes no electricity tax on the shared power, which the law allows for small local plants ([§9 StromStG](https://www.gesetze-im-internet.de/stromstg/__9.html)). Left-over power earns the 2025 average solar market value (4.5 ct). Feed-in tariffs, levies and the 9 ct grid fee come from secondary sources. This is a model, not tax or legal advice.

Run it yourself (under a minute):

```bash
pip install "pandas<3" numpy matplotlib simbench
python analysis.py
```

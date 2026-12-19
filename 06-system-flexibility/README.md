# 06 · What is flexible demand worth to the German power system?

**Question:** if part of Germany's electricity demand could move by a few hours, how much cheaper would a power system with 80% renewables be?

**Short answer:** with 20% of demand flexible, the system costs **1.6 billion € less per year (3%)** and needs **38% fewer batteries** (26 GW instead of 41 GW). It needs just as many gas plants: moving demand by a few hours doesn't help through a windless winter week.

![System cost, batteries and gas plants by flexible share](system_flexibility.png)

## Results (one year, hourly)

| Flexible share of demand | System cost (bn €/yr) | Batteries (GW, 4-hour) | Gas plants (GW) |
|:--|--:|--:|--:|
| 0% | 52.6 | 41.3 | 48.8 |
| 5% | 52.2 | 37.2 | 48.8 |
| 10% | 51.8 | 33.1 | 48.8 |
| **20%** | **51.0** | **25.8** | **48.6** |

**The result depends on how long demand can wait.** The main cases assume about 6 hours. With 10% of demand flexible, the saving is 0.4 bn € at 3 hours, 0.8 bn € at 6 hours and 1.6 bn € at 12 hours.

## Why this matters

- **For the system:** flexible demand and batteries do the same job, covering the hours between midday sun and the evening. Neither replaces backup capacity for long calm, dark spells.
- **For flexible assets:** neighbours sharing solar power ([01](../01-energy-sharing/)), heat pumps and EVs ([04](../04-grid-flexibility/)) and data centres ([05](../05-data-centre-flexibility/)) are where this flexibility would come from.
- **For North Rhine-Westphalia:** the state combines heavy industry, a large population and new data centres, so it has a lot of demand that could become flexible. It is also leaving coal. This model treats Germany as one point, so it can't say what flexibility is worth in NRW itself. Splitting the model into NRW and the rest of Germany would be the next step.

## How it works

- **Model:** [PyPSA](https://pypsa.org), with Germany as a single point. It builds the cheapest mix of solar, wind, batteries and gas from scratch, with gas limited to 20% of demand. Solved with the open-source HiGHS solver.
- **Flexible demand:** a fixed share of every hour's demand sits behind a buffer holding about 6 hours of its average use. It can draw up to 3 times its average power, and all of it is still served.
- **Data:** the 2025 forecasts for load, wind and solar from [project 02](../02-german-price-forecast/) (Energy-Charts), divided by the average installed capacity in 2025.
- **Costs:** [PyPSA technology-data](https://github.com/PyPSA/technology-data) for 2030, mostly from the Danish Energy Agency, at a 7% discount rate. Offshore wind includes a converter station and 100 km of sea cable. All values are in `costs.csv`.

## Limits

- **The cost difference matters, not the exact mix.** Built from scratch, the model chooses 196 GW of onshore wind, more than Germany's legal target of 160 GW for 2040, and no offshore wind. It ignores land limits and everything already built.
- **No trade with neighbours, no grid inside Germany, no hydro or biomass, no CO₂ price.** Imports, hydro and biomass would lower the need for batteries and gas.
- **Flexibility is free here,** and the model knows the whole year in advance. The saving is therefore what flexibility could be worth at most under these assumptions, before paying for it.
- **One weather year,** and the solar data counts only power fed into the grid, so solar looks less productive than it is.

Run it yourself (under 10 minutes on a laptop). Use a separate environment, because PyPSA needs a newer pandas than project 04:

```bash
python -m venv venv
venv\Scripts\activate          # Windows; on Mac or Linux: source venv/bin/activate
pip install pypsa highspy matplotlib
python analysis.py             # add --month for a 15-second test
```

# 01 · Community battery flexibility

**Question:** 17 homes in a German suburb each have rooftop solar and a home battery. Does it matter whether each home runs its battery alone, or the energy community runs them together?

**Short answer:** yes, a lot. Run as one shared pool, the same batteries cut the community's grid peak by **54%** (23.5 kW to 10.8 kW). Run alone, they don't lower the peak at all: it comes on a dark January evening, when no battery has any solar to store. Both ways roughly halve the electricity bill.

![Comparison of the three scenarios](comparison.png)

## Results (one year, 17 homes)

| Scenario | Grid peak (kW) | Grid import (MWh/yr) | Export (MWh/yr) | Cost (€/yr) |
|:--|--:|--:|--:|--:|
| A. Solar only, batteries idle | 23.5 | 32.9 | 40.1 | 10,256 |
| B. Each home runs its own battery | 23.5 | 18.6 | 24.0 | 5,787 |
| C. Community-shared batteries | **10.8** | **17.6** | **22.7** | **5,354** |

The peak week shows why. Individual batteries (blue) only store their own solar surplus, so on a grey winter day they stay empty and the evening peak comes through. The shared pool (green) charges from the grid in quiet hours and holds the whole community under a flat daily cap.

![Peak week, hour by hour](peak_week.png)

## Why this matters

- **For grid operators:** a lower, flatter peak is what defers grid reinforcement ([project 04](../04-grid-flexibility/) shows where that matters most).
- **For energy communities:** shared operation turns many small assets into one flexible resource. Germany's energy sharing rules (§42c EnWG, from June 2026) make this kind of community model possible, and the pooled battery could also sell flexibility in the markets in [project 03](../03-german-market-map/).
- **For homeowners:** with a dynamic tariff, most of the saving comes from using more of your own solar. The peak reduction is extra value that only appears when batteries are coordinated.

## How it works

- **Homes and solar:** 17 household profiles (German standard load profile shapes, 1.5 to 7.3 MWh a year) and a rooftop solar profile from [SimBench](https://simbench.de/en/) grid `1-LV-semiurb4`. Each home has 5 kWp of solar and a 6.4 kWh / 5 kW battery (90% round trip).
- **Tariff:** a dynamic household tariff: the 2025 German day-ahead price ([project 02](../02-german-price-forecast/)) plus 20 ct/kWh for grid fees, levies and VAT. Exports are not paid.
- **B. Individual:** each battery charges from its own home's solar surplus and discharges whenever that home draws from the grid.
- **C. Community:** the 17 batteries act as one pool. Each day it finds the lowest import cap it can hold, then discharges above that cap and tops up from the grid in quiet hours below it.
- **Simplifications:** C assumes a perfect day-ahead forecast, which gives an upper bound. SimBench reuses four household load shapes, so homes are more alike than in reality. There is no battery degradation, and only one network connection point.

Run it yourself:

```bash
pip install pandas numpy matplotlib simbench
python analysis.py
```

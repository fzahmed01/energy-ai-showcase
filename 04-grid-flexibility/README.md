# 04 · Flexibility instead of grid reinforcement?

**Question:** when heat pumps, EVs and rooftop solar arrive in German low-voltage grids, can flexibility replace grid reinforcement?

**Short answer:** it depends on what causes the stress.

- **Suburb, heat pumps and EVs (2040):** yes. Smart EV charging alone removes **all 149 overload hours**: the worst cable drops from 209% to 99% of its rating, and the transformer from 124% to 67%. A community battery at the transformer protects the transformer but not the cables further down the street.
- **Village, rooftop solar (2034):** no. The 160 kVA transformer reaches 204% at sunny middays. A 125 kW / 250 kWh community battery cuts the overload hours by 57% but not the peak. Removing every overload would take a battery of about 190 kW / 870 kWh, so a bigger transformer is the realistic answer.

![Problem hours per case](congestion_hours.png)

## What each option does

| Option | Suburb 2040 (load-driven) | Village 2034 (solar-driven) |
|:--|:--|:--|
| No control | 149 overload hours, cable at 209% | 613 overload hours, transformer at 204% |
| §14a dimming to 4.2 kW | 5 overload hours left, but 13% of the year's heat pump and EV energy is cut | No effect: the problem is solar export, not load |
| Smart EV charging | **No overloads left** | Almost no effect |
| Community battery at the transformer | Fixes the transformer, not the cables | 262 overload hours left, peak unchanged |
| 60% solar feed-in cap | – | No effect: hourly solar output never exceeds 59% of rated power in these profiles |

What is left after all options: about 45 hours (suburb) to 470 hours (village) of **voltage rise from rooftop solar**. None of these options target it. Inverter reactive-power control or a controllable transformer usually handles that, and neither is modelled here.

![Loading duration curves](duration_curves.png)

## Why this matters

- **For grid operators:** where flexibility sits matters as much as how much there is. A battery at the substation does not relieve the end of a cable.
- **For §14a EnWG:** dimming works, but it is a blunt tool: it switches off heating and charging. Price- or grid-signal-driven charging gets the same result without anyone noticing.
- **For energy communities:** solar-heavy villages are where community batteries are most often proposed, and where they need to be largest. Sizing them for the grid, not just for self-consumption, is a natural task for EU projects on local flexibility.

## How it works

- **Grids and profiles:** [SimBench](https://simbench.de/en/), open German reference grids with load, solar, heat pump, EV and storage profiles. Suburb: `1-LV-semiurb4` (400 kVA). Village: `1-LV-rural1` (160 kVA, 468 kW of solar in 2034).
- **Suburb 2040:** every household gets an air heat pump and a home charger. Heat pumps are scaled to about 4,300 kWh a year and chargers to 11 kW, typical German values (SimBench's own devices are smaller).
- **Power flows:** [pandapower](https://www.pandapower.org/), hourly averages, run for the 1,500 hours of each year with the largest transformer flow. Overloads can only occur in those hours. This matches a full-year run of the 2034 cases exactly.
- **A problem hour** is any hour with a transformer or cable above 100% of its rating, or a voltage outside 0.95 to 1.05 pu.
- **Controls:** §14a caps heat pumps and wallboxes at 4.2 kW in hours with load-driven congestion. Dimmed energy is not made up later. Smart charging moves each day's EV energy into the hours with most headroom, assuming EVs are plugged in then. The battery shaves transformer flows above 95% of its rating.
- **Limits:** one grid of each type, hourly resolution, perfect knowledge of the next day. Read it as direction and scale, not as a planning study.

Run it yourself (about 3 minutes on a laptop):

```bash
pip install pandapower simbench numba matplotlib
python grid_study.py      # 14 cases, results/summary.json
python build_outputs.py   # charts and grid_flexibility.html
```

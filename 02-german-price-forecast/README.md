# 02 · German day-ahead price forecast

**Question:** can open data and a small machine-learning model forecast tomorrow's German electricity price better than the simple rules of thumb traders start from?

**Short answer:** yes, by a useful margin. Over a six-month walk-forward backtest (16 June to 12 December 2026), the model's average error is **34.6 €/MWh**, against 41.1 €/MWh for "same hour yesterday". That is **16% lower**, and it misses large price spikes much less badly (RMSE 48 against 69). One input does most of the work: **residual load**, the demand left over after wind and solar.

![Hardest week of the backtest](backtest_week.png)

The hardest week was the windless start of December 2026. Forecast wind output fell from about 24 GW to under 4 GW, and prices jumped from about 250 to over 900 €/MWh in a few hours. The model sees the spike coming from the low wind forecast and moves up with it, but it undershoots the peak. Scarcity peaks like this are set by gas prices, imports and plant outages, none of which the model sees yet.

## Results (backtest, 4,319 hours, mean price 162 €/MWh)

| Forecast | MAE (€/MWh) | RMSE (€/MWh) |
|:--|--:|--:|
| Naive: same hour last week | 59.9 | 94.0 |
| Naive: same hour yesterday | 41.1 | 68.7 |
| **Gradient-boosting model** | **34.6** | **48.0** |

The model beats the best naive rule in six of the seven months. In August, with calm, sunny and repetitive days, "same as yesterday" is as good as it gets. The gain is largest when the weather changes from one day to the next: around 40% in December.

![Error by hour of day](error_by_hour.png)

The 80% uncertainty band covers **71%** of hours, not 80%. It is recalibrated every day from the model's errors over the previous 30 days, so it lags when the market turns more volatile than the month before, as it did going into winter. That is stated openly rather than tuned away.

## The dashboard

`dashboard.html` is a single self-contained page that opens in any browser. It shows the latest day's forecast with its band, the last 14 days of the backtest, the month-by-month error, the drivers and price against residual load. Run both scripts again and the page updates.

## Why this matters

- **For energy communities and flexible assets:** a battery, heat pump or electrolyser earns its money from the gap between cheap and expensive hours. A day-ahead price forecast is the first input to any schedule. It is also the missing piece in project 01, which assumed a perfect forecast.
- **For market design:** the main driver being residual load is the merit order at work. The hours the model gets wrong (Dunkelflaute scarcity, negative prices at sunny noon) are exactly where flexibility, storage and the 2024 EU electricity market reform aim.
- **For EU-funded projects:** forecasting and flexibility-scheduling tools are common work packages in Horizon Europe Cluster 5 and LIFE Clean Energy Transition calls. A transparent, open-data baseline like this is a useful starting point for one.

## How it works

- **Data:** [Energy-Charts](https://energy-charts.info) (Fraunhofer ISE) API, no key needed. It covers day-ahead prices for the DE-LU bidding zone (CC BY 4.0, Bundesnetzagentur | SMARD.de) and the TSOs' day-ahead forecasts for load, onshore wind, offshore wind and solar, from January 2024. Since October 2025 the auction clears in 15-minute steps, and these are averaged to hourly values.
- **Inputs:** only what is known before the auction for day D closes: the four forecasts, residual load, hour, weekday, month, German public holidays, and prices up to day D-1 (same hour yesterday and last week, yesterday's mean, last 7 days' mean).
- **Model:** scikit-learn `HistGradientBoostingRegressor`, retrained every 30 days on all data before each block (expanding window), so every backtest hour is a true out-of-sample forecast.
- **Uncertainty band:** split-conformal. The 10th and 90th percentiles of recent out-of-sample errors, per 6-hour block of the day, are added to the forecast.
- **Drivers:** permutation importance on the last 60 days, measured as how much the error grows when one input is shuffled.
- **Not included yet:** gas (TTF) and carbon (EUA) prices, cross-border flows, plant outages, and weather-model ensembles. Adding fuel prices and an ensemble of weather forecasts, the approach commercial platforms use to reduce wind and solar errors, are the natural next steps.

Run it yourself:

```bash
pip install pandas numpy scikit-learn matplotlib requests holidays
python fetch_data.py   # about 2 minutes; the API rate-limits bursts
python forecast.py     # backtest, charts and dashboard.html
```

This is a research demo, not trading advice.

# Project Report

## Project Details

> 
### Team Members

| Name | Major task |
|--------|------------|
| Aaron Stupf |  Calculator   |
| Sebastian Lischer |  Analysis |



### Project Name

> Intelligent EMS
> 

### Pitch
Dynamic electricity tariffs are coming to Switzerland across most utilities, though they are currently only available in select regions like Zurich via EKZ. Our primary focus is analyzing European market factors to demystify these price swings and accurately simulate day-ahead prices 24 hours in advance. Building on this transparent analysis, an optional calculator demonstrates a practical use case: optimizing energy usage to save up to 0.15 CHF per 15-minute interval—roughly 500 CHF annually—while helping attract more people to solar power and driving overall sustainability.

---

# 1. Business Understanding

## Problem Statement

As Swiss utilities increasingly adopt dynamic 15-minute electricity tariffs, most households remain completely unaware of the underlying European market drivers causing price fluctuations and how to leverage them. Without transparent market analysis and predictive tooling, consumers miss out on significant cost savings and remain hesitant to invest in photovoltaic systems and home batteries.

## Goals

### 1. Core Market Analysis & 24h Price Simulation:
By the end of the semester, we aim to develop and validate a transparent analysis engine processing European day-ahead prices and generation data (via energy-charts.info) to explain price drivers. Success is measured by a normalized Mean Absolute Error (nMAE = MAE / mean absolute price) of under 10% for our 24-hour day-ahead price forecasts, evaluated on a holdout of at least 12 months (one full seasonal cycle). The 10% threshold follows from a volatility analysis of the Swiss day-ahead prices 2015–2026 ([analysis/06_target_value.py](analysis/06_target_value.py)). Over a year, a naive same-hour-last-week forecast reaches an nMAE of 14–25% (avg. 17.6%), depending on how strongly prices fluctuate. State-of-the-art models reduce this error to 38–68% of the naive one (relative MAE, rMAE; Lago et al., 2021). At average volatility, nMAE < 10% therefore corresponds to rMAE ≈ 0.57. We report the rMAE alongside the nMAE so that the result stays comparable across periods with different price volatility.

### 2. Optional Predictive Use-Case & Impact Calculator:
 Within the same timeframe, we will implement an optional model predictive control calculator to simulate household PV production and battery storage schedules. This will be measured by its ability to quantify concrete financial benefits—demonstrating savings of up to 0.15 CHF per 15-minute interval (roughly 500 CHF annually)—while successfully proving how such transparency incentivizes solar adoption and enhances ecological sustainability.

### 3. Documentation & Expert Validation:
We will finalize a comprehensive technical report and interactive demonstration by project completion, validating the usability and practical viability of our system through a dedicated presentation and review with the company Plan-E after the final discussion.

---

# 2. Data Understanding

## Data Sources

| Data source | Description |
|-------------|-------------|
| [Energy-Charts – Electricity production Switzerland (Pronovo)](https://www.energy-charts.info/charts/power/chart.htm?l=en&c=CH&source=pronovo&interval=year) | Fraunhofer ISE. Net electricity generation in Switzerland by source (hydro by category, nuclear, PV, wind, biomass, fossil), pumped-storage consumption, load and cross-border trade; 15-minute resolution in MW from 2020. Underlying sources according to Energy-Charts: Pronovo, ENTSO-E, SFOE (energetically corrected, published with a one-month delay). License CC BY 4.0. |
| [Energy-Charts – Exchange electricity prices and trading volume Switzerland](https://www.energy-charts.info/charts/price_volume/chart.htm?l=en&c=CH&interval=year) | Fraunhofer ISE. Swiss day-ahead auction: price (EUR/MWh) and traded volume (MWh) from 2014, hourly (also after the EU switch to 15-minute products on 01.10.2025). Underlying sources according to Energy-Charts: ENTSO-E, EPEX SPOT. License CC BY 4.0. |

As modelling starts, we will review and add further explanatory variables and data sources if needed; the model may require information beyond the sources listed here. Pronovo will be used retrospectively to identify candidate explanatory variables, not as a direct input to the prediction model. Any model inputs must come from sources available at the forecast issuance time.

## Exploratory Data Analysis

- Notebook to run the EDA: [01_data_understanding.ipynb](notebooks/01_data_understanding.ipynb)

The notebook downloads exactly the data behind the two Energy-Charts views (cached in `data/raw/energy_charts_web/`, not versioned). Data retrieved on 30.10.2026.

### Data Quality

**Day-ahead price and volume (2015 – 30.10.2026)**
- 103'704 hourly values, no gaps on the UTC time axis and no missing prices. All columns are numeric (`float64`).
- The Swiss series on Energy-Charts stays **hourly** even after the EU day-ahead auction switched to 15-minute products (01.10.2025). A forecast for a 15-minute tariff (EKZ) therefore applies per hour.
- Volume has exactly one missing value per year: 03:00 on the day of the switch to daylight saving time (an artefact of the source).
- 2015–2017 the file also contains the *IT-North-CH* auction; it is dropped.
- Extreme values are real market events, not errors (min −464 EUR/MWh in 2026, max 872 EUR/MWh in 2022), so they are kept.

**Electricity production, Pronovo (2020 – 31.08.2026)**
- 15-minute values without gaps, but published with a **one-month delay**. They are used for retrospective analysis to identify candidate explanatory variables, not as direct inputs to the prediction model.
- The **schema changes over time**: in 2020 hydro power is only reported as one total, nuclear and pumped-storage consumption are missing until 30.09.2022, and the biomass and fossil categories are renamed twice. The data set is complete and comparable only from **01.10.2022** onwards (year-to-year comparisons from 2023).
- **Load** is only hourly (every value repeated four times in the 15-minute grid), and so is most of the cross-border trade balance. Hydro, nuclear and pumped-storage values are genuine 15-minute values.

### Insights

**Date-range convention across Chapter 2:**
- **From 2015** (`01`, `03`, `03b`, `05`): long-term price overview and seasonal profile plots keep the full history from 2015 to expose regime shifts (including the 2022–2023 energy crisis) and check robustness.
- **From October 2022** (`08`; full years from 2023 in `07`): Pronovo generation series begin when the reporting schema became complete and comparable.
- **From 2024** (`02`, `04`, `10`–`15`): current-regime price distribution, weekly pattern, autocorrelation, and driver plots are unified from 01.01.2024 to reflect today's solar-heavy market regime.

#### Data coverage and missing values

**Data coverage limits which production comparisons are meaningful.** The top heatmap shows the **percentage (`%`) of expected 15-minute Pronovo timestamps** available per series and calendar year (`2026` covers January–August only because of the one-month publication delay). Structural schema gaps before October 2022 are reporting changes, not zero production, so comparable generation analysis starts on 01.10.2022. The bottom timeline summarises coverage across both Energy-Charts datasets with integer missing counts: day-ahead **prices** are complete from 2015 to October 2026 (`0` missing out of `103'704` hours), day-ahead **volume** misses exactly `1` hour per year at the spring daylight-saving transition (`12` hours total), and **Pronovo** transitions from a partial schema (`2020–Sep 2022`) to a complete schema (`Oct 2022–Aug 2026`).

![Pronovo availability in percent of expected 15-minute timestamps per calendar year and dataset coverage timeline with integer missing counts](figures/eda/00_data_quality.png)

> **Note on interpretation:** The following relationships describe **already fixed day-ahead prices and subsequently measured production**, not real-time price setting. They serve as candidate signals for a future availability-aware forecasting study rather than proof of predictive or causal performance. Price-only figures end on 30.10.2026; joint production/price figures end on 31.08.2026.

#### Yearly price levels and current-regime distribution

**Swiss day-ahead prices, 2015–30.10.2026.** Rather than repeating a stable annual cycle, Swiss electricity prices moved through three distinct market regimes: a low, calm pre-crisis regime (annual means **34.00–52.22 EUR/MWh in 2015–2020**), the 2022 energy crisis (**281.65 EUR/MWh** mean with **3'132 hours above 300 EUR/MWh**), and a more volatile post-crisis regime (**131.31 EUR/MWh in Jan–Oct 2026**). Models must therefore be evaluated chronologically across regimes; the centred 30-day mean is purely descriptive and never available as a forecast feature.

![Full Swiss day-ahead price series: daily means and 30-day mean](figures/eda/01_price_over_time.png)

**Hourly price distribution, from 2024.** Unified with the other current-regime plots (`24'815` hours from 01.01.2024 to 30.10.2026, median **102.0 EUR/MWh**), the x-axis is trimmed to **−100 to +250 EUR/MWh** so the main distribution stays legible while keeping all extreme observations in the dataset (full range **−463.68 to +596.70 EUR/MWh**; `35` hours below −100 and `192` hours above +250). Two market mechanisms stand out:
- **Negative prices (`< 0 EUR/MWh`, orange, `834` hours):** occur when high solar and wind output coincides with low demand and inflexible must-run generation, forcing producers to pay to stay online rather than incur higher ramp-down/restart costs.
- **Small peak right at `0 EUR/MWh`:** reflects the economic curtailment floor of zero-marginal-cost renewables—many solar and wind plants bid at `0 EUR/MWh` (or lose market-premium support once prices turn negative), so they curtail output at zero rather than accepting negative prices.

![Hourly Swiss day-ahead price distribution from 2024, trimmed to -100 to +250 EUR/MWh with negative prices highlighted in orange](figures/eda/02_price_distribution.png)

#### Daily, weekly and seasonal patterns

**Seasonal daily profiles, 2015–2026.** Each solid line shows the **typical price** for that hour (the median: half of all observed hours were cheaper and half were more expensive). The shaded band shows the **middle half of all hours** (P25–P75: one quarter of hours fall below the band and one quarter above it), illustrating how widely prices typically spread around the median rather than a ±25% margin or a confidence interval. Across all seasons, prices peak in the morning and evening when demand is high and dip around midday when solar generation peaks—most sharply on spring and summer weekends. Weekdays include holidays and the multi-year sample spans multiple price regimes, so not every weekday's lowest hour is at noon.

![Seasonal hourly median price profiles with interquartile bands, split by weekday and weekend](figures/eda/03_daily_profiles_percentiles.png)

**Sensitivity to 2022–2023.** Excluding the 2022–2023 crisis years preserves the same morning/evening peaks and midday solar dip while substantially narrowing the typical spread (mean winter IQR width drops from **75.29 to 45.64 EUR/MWh**). Even without the crisis years, weekday minima in this 2015–2026 sample still occur overnight rather than at midday—only spring and summer weekends reach their lowest typical prices around 14:00 (**12.93** and **18.21 EUR/MWh**). This sensitivity check confirms that the intraday shape is robust, without automatically justifying dropping crisis years before checking the modelling regime.

![The same seasonal median and interquartile profiles excluding 2022 and 2023](figures/eda/03b_daily_profiles_percentiles_excl_2022_2023.png)

**Price by weekday and season, from 2024.** Prices stay relatively flat from Monday through Friday and drop on Saturday and Sunday, but the **weekend discount is much sharper in summer (and spring) than in winter**. In summer, lower weekend commercial and industrial demand coincides with abundant midday solar generation, pushing weekend prices sharply downward; in winter, heating demand keeps weekend load higher while solar output is minimal, so prices fall only modestly. Weekday, season, and their interaction are therefore strong candidate features for forecasting.

![Seasonal weekly price patterns with median lines and 25th–75th percentile bands](figures/eda/04_weekly_pattern.png)

**Autocorrelation confirms stable daily and weekly seasonality.** For hourly prices since 2024, autocorrelation repeats with a strong **24-hour daily cycle**: prices correlate closely with the same hour one day earlier (**r = 0.85** at lag 24 h), with recurring peaks at 48 h (**r = 0.74**), 72 h, and every subsequent 24 h. Across the week, the **peak envelope stays flat**—showing no upward or downward trend and confirming stable short-term periodicity. **Smaller bumps every 12 h** reflect the recurring morning and evening demand peaks, and the correlation **rises back at exactly one week (lag 168 h, r = 0.81)**, confirming the weekly pattern. This structure directly motivates the 24 h and 168 h persistence baselines (which reach descriptive nMAE values of **14.2 %** and **16.0 %** in 2025; not issuance-aware D+2 backtests). The ACF covers hourly lags up to 192 h only and does not test annual cycles; PACF is not computed in the notebook.

![Hourly Swiss price autocorrelation with daily, two-day and weekly lags highlighted](figures/eda/13_autocorrelation.png)

#### Intraday spreads create opportunities, but most first-day information is public

**Mean daily maximum-minus-minimum spread by month (2015–2026).** Intraday price swings have widened dramatically compared with the calm 2015–2020 market (**19.81–24.62 EUR/MWh** annual mean daily spread vs. **61.61 in 2024**, **79.38 in 2025**, and **110.47 in Jan–Oct 2026**), alongside a surge in negative-price hours (from **9 in 2015** to **~300/year in 2024–2025**). This points to growing gross arbitrage potential for battery scheduling, not guaranteed household savings: the first delivery day's prices are already published, and battery efficiency, power limits, and retail tariffs shrink the usable margin. A second-day forecast must therefore demonstrate **incremental** value over that known-price baseline.

![Monthly mean daily price spread in EUR per MWh](figures/eda/05_daily_spread.png)

#### Seasonal generation and trade motivate a regional market view

**Monthly production by source and the Swiss energy balance (from Oct 2022).** Plotting each source separately reveals distinct seasonal dynamics behind Switzerland's trade balance:
- **Nuclear** shows recurring **summer dips** caused by scheduled maintenance and refuelling outages (and an extended dip in 2025).
- **Hydropower** (run-of-river and reservoir) **peaks in summer** as alpine snowmelt and glacial melt increase river inflows and refill storage lakes.
- **Photovoltaics** surge each summer and expand noticeably year-over-year.

Together, high summer hydro and solar generation exceed domestic load, making Switzerland a **summer net exporter** (down to **−4.04 TWh/month**), whereas lower winter solar/run-of-river output and higher heating load make it a **winter net importer** (up to **+1.93 TWh/month**). This seasonal trade swing motivates including neighbouring European markets as predictors.

![Separate monthly production lines and the corresponding load and import/export balance](figures/eda/08_power_mix_month.png)

**Production profiles in winter and summer 2025.** Each producer has its own median line and P25–P75 band. PV has a much stronger daytime peak in summer; controllable hydro and storage have different schedules. “Winter 2025” combines January, February and December of the same calendar year rather than one consecutive winter. These are observed production profiles, not forecasts available before the auction.

![Winter and summer 2025 generation profiles, each producer shown separately with an interquartile band](figures/eda/09_generation_daily_profile.png)

**PV share of Swiss generation.** The share rose from **7.41% in 2023** to **8.39% in 2024** and **13.43% in 2025**. **18.41% in Jan–Aug 2026** is a partial-year share with different seasonal coverage, not a directly comparable annual growth observation. The expansion motivates examining midday prices but does not by itself prove that future negative prices will become more frequent.

![Annual PV production share, with partial-year 2026 distinguished in a separate color](figures/eda/07_pv_share.png)

#### Residual load contains a strong retrospective price signal

**Rank correlations, since 2024.** Residual load (**load − PV − wind**) has **Spearman ρ = 0.548** with the price, compared with **0.262 for load alone**, **−0.292 for PV**, and **0.039 for Swiss wind**. This is the strongest absolute correlation among the Swiss variables examined, not an out-of-sample feature ranking. Pumped-storage consumption is signed negative: its positive ρ means less pumping at higher prices, consistent with dispatch responding to prices.

![Spearman correlations between the fixed day-ahead price and measured Swiss variables](figures/eda/10_correlations.png)

**Price against residual load, PV and trade.** The scatter plots use hourly observations; black curves are median prices in 25 equally populated bins. The residual-load gradient is clearer than the trade relationship (**ρ = 0.060**). For readability, scatter price axes show P0.2–P99.8; no corresponding observations are removed from the dataset or correlation calculation. Time of day, season, hydrology and regional market conditions remain confounders.

![Measured residual load, PV and trade versus price with binned median curves](figures/eda/11_scatter_drivers.png)

**Summer versus winter: residual load alongside prices.** On the joint period from 2024 to August 2026, the summer hourly median price falls to **27.83 EUR/MWh at 14:00**, compared with **113.92 at 20:00**; its profile range is **86.10 EUR/MWh**. The winter range is **33.49 EUR/MWh**, with higher breakfast/evening prices and a shallower midday dip. Residual load has a matching summer trough. This is consistent with the auction anticipating sunshine and demand; measured residual load did not change a price already fixed the day before. The separate axes have different units, and IQR bands are not forecast intervals.

![Winter and summer hourly median residual load above the corresponding fixed day-ahead price profiles](figures/eda/14_residual_load_price_daily_profile.png)

#### Solar is a stronger Swiss proxy than wind, not yet a validated predictor

**Midday price by measured PV output, since 2024.** The median price generally decreases across 0.5-GW PV bins for 11:00–15:00 local time (at least 30 observations per bin). Restricting the hours reduces, but does not remove, time-of-day confounding. The result is consistent with expected next-day sunshine being priced in; it does not prove a simultaneous causal effect.

![Median midday day-ahead price by Swiss PV power bin](figures/eda/12_solar_midday_price.png)

**Direct PV–wind comparison.** On the same joint period, PV's **ρ = −0.292** is substantially stronger in absolute terms than Swiss wind's **ρ = +0.039**. The black lines show binned median prices; the price axes use the same P0.2–P99.8 limits as the driver scatter. This supports investigating solar and residual-load forecasts, but does not show that wind forecasts are unhelpful in Germany or elsewhere. Stronger retrospective correlation alone is not a forecast-accuracy result.

![Side-by-side Swiss solar and wind relationships with price on the same price scale](figures/eda/15_solar_wind.png)

#### Forecast timing defines the second-day benchmark

After the auction on day D, prices for D+1 are known. A target hour on D+2 has its 24h-lag on D+1, so that lag can already be available; 48h persistence is not the only permitted benchmark. Check publication times for each target hour, especially for rolling horizons and daylight-saving transitions. Delayed Pronovo data are retrospective candidates for identifying explanatory variables, not contemporaneous or lagged inputs to the prediction model. The existing [analysis pipeline](analysis/README.md) studies a pre-auction next-day task; its reported scores do **not** validate the proposed D+2 extension.

**Is the data suitable?** The complete price series is suitable as a target and supports clear temporal signals. Pronovo supports retrospective explanation after schema harmonization, but a deployable extended profile additionally needs archived, issuance-time-available D+2 forecasts and regional information. The next modeling step is to verify that availability and evaluate the second-day prediction separately, then compare scheduling against an EMS using only published prices. This EDA establishes relevant patterns and limitations, not a proven 48h forecasting product.

#### Summary / Conclusion

The price series shows substantial yearly regime shifts alongside daily and weekly patterns, with the strongest midday dips in summer. Swiss residual load and solar are useful retrospective explanatory candidates, while measured Swiss wind has a weaker association; these relationships are not causal findings or proof of D+2 forecast accuracy. Pronovo is used to identify candidate variables retrospectively, not as a direct input to the prediction model. Next, add further explanatory data as needed, verify that each source is available at forecast issuance, evaluate the D+2 block separately, and compare EMS scheduling with an approach using the published prices.

### Visualizations

The entire set of visualizations can be found in `figures/eda`.

---

# 3. Data Preparation

- Notebook to run the data preparation: [02_data_preparation.ipynb](notebooks/02_data_preparation.ipynb)
- Reusable, modular code is outsourced to separate `.py` files: [src/data_preparation.py](src/data_preparation.py)

The data set is **hourly from 2024**. All sources are downloaded on the first run and cached under `data/raw/` (not versioned); if the hourly base file from `analysis/01_fetch_data.py` is missing, `load_hourly()` starts that download itself (~30 min, the Energy-Charts API throttles requests).

| Source | Content | Resolution |
|---|---|---|
| Energy-Charts API (via `analysis/01_fetch_data.py`) | Day-ahead prices CH, DE, FR, IT-North, AT; actual generation and load; cross-border trade; TSO forecasts (comparison only) | hourly |
| [Open-Meteo Previous Runs API](https://open-meteo.com/en/docs/previous-runs-api) | Weather forecasts as issued 2 and 3 days before the target hour, for 35 points in CH, DE, FR, IT and AT (temperature, radiation, cloud cover, wind at 100 m, precipitation) | hourly, from 18.02.2024 |
| [Energy-Charts – Filling level of storage lakes](https://www.energy-charts.info/charts/filling_level/chart.htm?l=en&c=CH) | Swiss reservoir filling level (SFOE), TWh per region | weekly, from 2000 |
| [Energy-Charts – Spot market prices](https://www.energy-charts.info/charts/price_spot_market/chart.htm?l=en&c=DE) | Gas (THE) and CO₂ prices and the marginal cost of a gas plant (2 × gas + 0.4 × CO₂) | daily |

**Why the period was shortened from 2015 to 2024.** Prices are available from 2015 (Section 2; see [Swiss day-ahead prices 2015–2026](figures/eda/01_price_over_time.png)), but a model only learns well from a period that resembles the situation it will forecast. Neither earlier phase does:

| Period | Mean price | Spread (std) | Lowest / highest price | Negative hours per year | Suitable for training? |
|---|---|---|---|---|---|
| 2015–2020 | 34–52 EUR/MWh | 12–20 | −60 / 180 EUR/MWh | 5–75 | no: too calm |
| 2021–2023 | 107–282 EUR/MWh | 40–128 | −143 / 872 EUR/MWh | 1–76 | no: crisis |
| 2024–2025 | 76–102 EUR/MWh | 39–41 | −428 / 318 EUR/MWh | ~300 | yes |

- **2015–2020 is too calm.** Prices were low and stable, with hardly any negative hours. Since then, solar has grown strongly: negative prices now occur in around 300 hours a year, and the midday dips in summer are much deeper. A model trained on these years would learn a market that no longer exists and would underestimate today's swings.
- **2021–2023 is too extreme.** The energy crisis (gas shortage, French nuclear outages) drove the average to 282 EUR/MWh in 2022, with spikes up to 872 EUR/MWh. These prices were driven by an exceptional situation, not by the weather and demand patterns we want to learn. They would dominate the training and pull every forecast upwards.
- **From 2024 is the relevant regime.** On the positive side, the market has settled into today's solar-heavy regime with frequent negative prices, Pronovo schemas are comparable, and Open-Meteo archived D+2 weather forecasts are available from 2024. The trade-off is that restricting the history to ~2.8 years provides far fewer seasonal cycles than an 11-year window, which increases estimation variance for slow macro variables (such as reservoir anomaly and gas price) and requires strict chronological validation and regularisation.

The price is still not stable within this period (the level rises from 2024 to 2026), which is why the model predicts the change against the previous day rather than the price level (see *Target* below).

**What is new compared with the EDA.** The EDA (Section 2) worked with two sources only: the Swiss day-ahead price and the Pronovo generation data. Pronovo is published with a one-month delay and can therefore only explain prices in hindsight. For a forecast we need inputs that exist on the day the forecast is issued, so the preparation replaces and extends the EDA data:

| | EDA (`01_data_understanding`) | Data preparation (`02_data_preparation`) |
|---|---|---|
| Period | prices from 2015, generation from 2020 | hourly from 2024 (December 2023 as lead-in for the lags) |
| Prices | Switzerland | Switzerland and the four neighbours DE, FR, IT-North, AT |
| Generation and load | Pronovo, Switzerland, one-month delay | ENTSO-E actuals for five countries, available within hours (used with a 72 h lag) |
| Weather ahead | measured weather (descriptive) | archived **weather forecasts for D+2** for five countries (see below) |
| Hydro | hydro generation (Pronovo) | **reservoir filling level** and its deviation from a normal year |
| Fuels | — | **gas and CO₂ price**, marginal cost of a gas plant |
| Calendar | hour, weekday, season (descriptive) | hour, month (as sine/cosine), weekend, Swiss and German holidays |

**Result.** The notebook collects everything in one table, the variable **`candidates`**: one row per hour (index in UTC), the 46 candidate predictors and the two targets (price and price change against the previous day). It is saved as **`data/processed/candidates_d2.csv`** (24,648 hours × 48 columns) and is the input for the modelling in `03_modeling.ipynb`, so the downloads do not have to be repeated. Like all data it lies under `data/` and is not versioned; running the notebook recreates it.

**The two new sources at a glance.**
- **Why this figure:** The reservoir level and the gas and CO₂ prices are new compared with the EDA. Before they become candidates, we check whether they look plausible and in which form they belong in the model.
- **What we want to analyse:**
  - Left: does the reservoir level follow the same curve every year? If so, the level itself carries little information, only its **deviation from the usual level** of the same week.
  - Right: does the Swiss price follow the cost of a gas plant, as the merit order suggests (the most expensive plant still needed sets the price)?

![Swiss reservoir level per year against the 2015–2023 range, and Swiss price against the marginal cost of a gas plant](figures/data_preparation/01_new_sources.png)

- **What we see:** The reservoir level follows the same curve every year: it is drawn down in winter and refilled by the snowmelt, with its low in April and its high in September. In early 2024 the lakes were about 10 percentage points fuller than usual and prices were low (76 EUR/MWh on average in 2024). From 2025 they were 3–12 points emptier than usual while prices rose (102 EUR/MWh in 2025, 131 EUR/MWh in January–October 2026). This deviation becomes the candidate **reservoir level anomaly**. The marginal cost of a gas plant runs parallel to the Swiss monthly price, because gas plants in the neighbouring countries set the price in many hours. It explains the price **level** over months, not the swings within a day.

## Features

### Forecast situation: why we use weather forecasts for D+2

**The situation.** The Swiss day-ahead auction takes place every day around 12:00 for the following day. After the auction on day **D**, the 24 prices of **D+1** are known. Our model adds the **second day D+2**, so that an energy management system can plan 48 hours ahead (24 h known + 24 h forecast). Every feature must therefore contain only what is known on day D at 12:00. Prices are used with a lag of at least 24 h, actual generation with 72 h, gas and CO₂ with the value of day D, and the reservoir level with a delay of 7 days.

**The problem.** Solar, wind and load are among the most important price drivers (residual load, Section 2). Transmission system operators (TSOs) publish forecasts for them, but only for the *next* day:

```
Day D,   ~12:00   auction → prices for D+1 known → we forecast D+2
Day D+1, ~18:00   TSO forecast for D+2 is published   ← too late for us
```

A model trained with these TSO forecasts would use information from the future. It would look better in the test than it could ever be in operation.

**The solution: the weather forecast goes into the model directly.** Weather forecasts reach 7–16 days ahead, so they exist on day D for D+2. For each country (CH, DE, FR, IT, AT) we take the forecast temperature, solar radiation and wind speed at 100 m (hub height), averaged over several points. The price model learns by itself that, for example, strong wind in northern Germany lowers the price.

**Why archived forecasts and not measured weather?** For training we need the forecasts *as they were issued at the time*, including their errors. With measured weather, the model would know the weather of D+2 perfectly during training. It would rely on it too much and look better in the test than in operation, where only a forecast is available, and wind two days ahead can be quite wrong. A normal weather API only returns the current forecast. Open-Meteo, however, archives past model runs ("previous runs"), from 20.01.2024 (wind at 100 m from 18.02.2024). We download them for 35 points in CH, DE, FR, IT and AT. For each hour of D+2 we take the run that was already published at 12:00 on day D: for the early hours the run from two days before, otherwise the run from three days before.

**Does the weather forecast describe the production?**
- **Why this figure:** The weather forecast replaces the TSO's production forecast. We check how well it matches the actual production, using German wind, the largest single driver of price swings.
- **What we want to analyse:** Does the production rise with the forecast wind speed, and how wide is the spread? Does the forecast for D+2 follow the large swings of a week?

![German wind production against the wind forecast for D+2, and an example week](figures/data_preparation/02_weather_forecast_d2.png)

- **What we see:** The production rises clearly with the forecast wind speed (ρ +0.89). Below about 10 km/h it stays close to zero, above that it rises almost evenly. The spread is wide: the same wind speed leads to different production, because of forecast errors two days ahead, curtailment and new turbines over time. In the example week the forecast follows the large changes between windy and calm days, and these changes are what moves the price. The weather forecast therefore carries most of the information a production forecast in MW would have. In short, archived weather forecasts avoid future-information leakage and are available on day D, at the cost of higher input dimensionality and forecast uncertainty compared with next-day TSO MW forecasts (quantified in Section 4).

### Target: the change against the previous day

Rather than predicting the price level directly, the model predicts its **change against the previous day** (`price − CH lag 24 h`); the final forecast is yesterday's price plus the predicted change.
- **Advantage:** The price level rises during the test period (about 131 EUR/MWh in January–October 2026) above almost all training values. Tree models cannot extrapolate beyond the range they were trained on and would systematically forecast too low, whereas a 24 h change stays in a similar range across years.
- **Trade-off:** Anchoring to the 24 h lag propagates yesterday's anomalies (such as an unusual holiday or price-spike day) into the baseline, requiring the model to learn a larger corrective jump on the following day.

For the same reason, the weather forecasts are also used as **change features** (Δ = value for D+2 minus value 24 h earlier). *More wind than yesterday* explains a falling price better than *a lot of wind*. This approach already brought the error of the existing D+1 pipeline in `analysis/` below 10 %.

### Overview of all 46 candidate predictors

*Type* states which values a predictor takes, and *available as* states the delay with which it is known at 12:00 on day D:
- **continuous:** any number with a unit;
- **binary:** only 0 or 1;
- **cyclic:** sine or cosine between −1 and 1;
- **percent / percentage points:** a share, or a deviation from that share.

**Why sine and cosine?** As a plain number from 0 to 23, 23:00 and 00:00 would be far apart although they are neighbours. Placed on a circle, with sine and cosine together, they lie next to each other. The same holds for December and January.

The table only describes the candidates. Which of them the model uses is derived in Section 4 from the correlation matrix, the relevance and the clusters (see *Selected predictors for XGBoost* in Section 4).

| # | Predictor (column in the CSV) | Type | Unit | Meaning | Available as |
|---|---|---|---|---|---|
| 1 | `CH lag 24h` | continuous | EUR/MWh | Swiss price in the same hour on the previous day (D+1, already known) | lag 24 h |
| 2 | `CH lag 48h` | continuous | EUR/MWh | Swiss price in the same hour two days earlier | lag 48 h |
| 3 | `CH lag 168h` | continuous | EUR/MWh | Swiss price in the same hour one week earlier (same weekday) | lag 168 h |
| 4 | `CH mean previous day` | continuous | EUR/MWh | daily mean of the Swiss price on the previous day | day D+1 |
| 5 | `CH mean 7 days` | continuous | EUR/MWh | mean of the last 7 daily means: current price level | up to D+1 |
| 6 | `DE lag 24h` | continuous | EUR/MWh | German/Luxembourg price, same hour, previous day | lag 24 h |
| 7 | `FR lag 24h` | continuous | EUR/MWh | French price, same hour, previous day | lag 24 h |
| 8 | `IT-North lag 24h` | continuous | EUR/MWh | North Italian price, same hour, previous day | lag 24 h |
| 9 | `AT lag 24h` | continuous | EUR/MWh | Austrian price, same hour, previous day | lag 24 h |
| 10 | `DE same hour*` | continuous | EUR/MWh | German price in the same hour (comparison only) | not available |
| 11 | `FR same hour*` | continuous | EUR/MWh | French price in the same hour (comparison only) | not available |
| 12 | `IT-North same hour*` | continuous | EUR/MWh | North Italian price in the same hour (comparison only) | not available |
| 13 | `AT same hour*` | continuous | EUR/MWh | Austrian price in the same hour (comparison only) | not available |
| 14 | `Temperature CH (D+2)` | continuous | °C | forecast air temperature for D+2, mean of 5 Swiss cities (drives consumption: heating, cooling) | forecast of day D |
| 15 | `Radiation CH (D+2)` | continuous | W/m² | forecast solar radiation for D+2, mean of 5 Swiss cities (drives solar production) | forecast of day D |
| 16 | `Wind 100m CH (D+2)` | continuous | km/h | forecast wind speed at 100 m (hub height), mean of 5 Swiss points | forecast of day D |
| 17 | `Precipitation 7 days CH` | continuous | mm | precipitation of the last 7 days (inflow to rivers and lakes) | forecast of day D |
| 18 | `Temperature DE (D+2)` | continuous | °C | forecast air temperature Germany, mean of 9 points | forecast of day D |
| 19 | `Radiation DE (D+2)` | continuous | W/m² | forecast solar radiation Germany, mean of 9 points | forecast of day D |
| 20 | `Wind 100m DE (D+2)` | continuous | km/h | forecast wind speed at 100 m Germany, mean of 9 points (incl. North Sea) | forecast of day D |
| 21 | `Temperature FR (D+2)` | continuous | °C | forecast air temperature France, mean of 8 points | forecast of day D |
| 22 | `Radiation FR (D+2)` | continuous | W/m² | forecast solar radiation France, mean of 8 points | forecast of day D |
| 23 | `Wind 100m FR (D+2)` | continuous | km/h | forecast wind speed at 100 m France, mean of 8 points | forecast of day D |
| 24 | `Temperature IT (D+2)` | continuous | °C | forecast air temperature Italy, mean of 8 points | forecast of day D |
| 25 | `Radiation IT (D+2)` | continuous | W/m² | forecast solar radiation Italy, mean of 8 points | forecast of day D |
| 26 | `Wind 100m IT (D+2)` | continuous | km/h | forecast wind speed at 100 m Italy, mean of 8 points | forecast of day D |
| 27 | `Temperature AT (D+2)` | continuous | °C | forecast air temperature Austria, mean of 5 points | forecast of day D |
| 28 | `Radiation AT (D+2)` | continuous | W/m² | forecast solar radiation Austria, mean of 5 points | forecast of day D |
| 29 | `Wind 100m AT (D+2)` | continuous | km/h | forecast wind speed at 100 m Austria, mean of 5 points | forecast of day D |
| 30 | `Reservoir level %` | percent | 0–100 % | filling level of the Swiss storage lakes in % of capacity (SFOE) | lag 7 days |
| 31 | `Reservoir level anomaly` | percentage points | ± pp | filling level minus the 2015–2023 mean of the same week: positive = more water than usual | lag 7 days |
| 32 | `Run-of-river actual (lag 72h)` | continuous | MW | measured run-of-river production CH, 3 days earlier | lag 72 h |
| 33 | `Storage hydro actual (lag 72h)` | continuous | MW | measured storage-hydro production CH, 3 days earlier | lag 72 h |
| 34 | `Nuclear CH actual (lag 72h)` | continuous | MW | measured Swiss nuclear production, 3 days earlier; drops during outages and revisions (e.g. Gösgen 2025) | lag 72 h |
| 35 | `Nuclear FR actual (lag 72h)` | continuous | MW | measured French nuclear production, 3 days earlier | lag 72 h |
| 36 | `Net import CH actual (lag 72h)` | continuous | GW | Swiss imports minus exports, 3 days earlier (+ = import) | lag 72 h |
| 37 | `Gas price THE` | continuous | EUR/MWh | natural gas price at the THE hub (daily) | day D |
| 38 | `CO2 price EU` | continuous | EUR/t | price of an EU CO₂ allowance (auction, daily) | day D |
| 39 | `Gas plant marginal cost` | continuous | EUR/MWh | 2 × gas + 0.4 × CO₂: cost of one MWh from a gas plant | day D |
| 40 | `Hour sin` | cyclic | −1…1 | hour of the day on a circle (sine); 23:00 lies next to 00:00 | calendar |
| 41 | `Hour cos` | cyclic | −1…1 | hour of the day on a circle (cosine); unique together with sine | calendar |
| 42 | `Weekend` | binary | 0/1 | 1 on Saturday and Sunday | calendar |
| 43 | `Holiday CH` | binary | 0/1 | 1 on public holidays in the canton of Zurich | calendar |
| 44 | `Holiday DE` | binary | 0/1 | 1 on nationwide German public holidays | calendar |
| 45 | `Month sin` | cyclic | −1…1 | month on a circle (sine); December lies next to January | calendar |
| 46 | `Month cos` | cyclic | −1…1 | month on a circle (cosine) | calendar |

### Missing values

1. **Lead-in from 2023.** The lags would be empty in the first days of 2024: the 168 h lag needs the week before, and the actuals with a 72 h lag need the last days of 2023. December 2023 is therefore loaded as a lead-in for prices, actual generation and trade, and the lags are computed from it.
2. **Short gaps** (up to 7 days in a row) are filled with the value of the **same hour on the previous day**, or of the **previous week** if that is missing as well. This matches the daily and weekly structure of the market (autocorrelation, Section 2). This fills 30 hours of French nuclear data and 2 hours of the neighbouring prices.
3. **Not filled:** the block from 01.01. to 17.02.2024 in the weather forecasts. Open-Meteo has archived forecasts only from 20.01.2024, wind at 100 m only from 18.02.2024, and for 2023 none at all, so a value from the previous day would be invented. The modelling data set therefore starts on **18.02.2024**.

The price itself has no gaps, and the targets are never filled.


---

# 4. Data Modeling

## Concept

The modelling concept follows four stages: we screen the 46 candidate predictors down to a compact core set in three steps, define our chronological Train/Validation/Test split, justify our choice of XGBoost against purely additive Multiple Linear Regression in a pretest (including the value of the archived D+2 weather forecasts) and compare their predictor importances, and finally improve both models in a second run decided on the validation folds. All comparisons in this section use the development period (`18.02.2024 – 31.10.2025`) only; the test holdout is left for Section 5.

### Starting point: 46 candidate predictors

We collected every input that, according to the EDA and to how the electricity market works, could influence the Swiss price **and** is known on day D at 12:00. This gives 46 candidates in nine groups:

| Group | Count | Why it is a candidate |
|---|---|---|
| Swiss price lags | 5 | The autocorrelation (Section 2) peaks at 24 h and 168 h: tomorrow resembles today and last week |
| Neighbouring prices, lag 24 h | 4 | Switzerland is tightly coupled to DE, FR, IT and AT and often takes over their price |
| Neighbouring prices, same hour* | 4 | Comparison only: they show how close the coupling is, but are unknown at forecast time |
| Swiss weather forecast for D+2 | 4 | Temperature (heating, cooling), radiation (solar), wind, and precipitation (inflow to rivers and lakes) |
| Weather forecast for D+2 abroad | 12 | Temperature, radiation and wind for DE, FR, IT and AT: the price is mostly set abroad, where solar and wind decide whether gas plants are needed |
| Hydro | 4 | Hydropower is the backbone of Swiss production; scarce water raises prices |
| Nuclear and trade | 3 | Outages such as Gösgen in 2025 and French nuclear availability shift the supply |
| Fuels | 3 | Gas plants often set the marginal price (merit order) |
| Calendar | 7 | Daily and weekly pattern, weekend and holidays (the lowest price, −464 EUR/MWh, fell on 2 May 2026, the Saturday after the 1 May holiday) |

Many of these candidates measure almost the same thing, and some have no relationship with the price at all. We reduced them in three steps.

### Step 1: Multicorrelation matrix, comparing the predictors with each other

- **Why this figure:** 46 candidates are too many, and many probably measure the same thing, for example the prices of the neighbouring countries or the temperature in five countries. Two predictors that rise and fall together carry the same information. A tree model does not break because of that, but the importance is split randomly between them, which makes the model harder to explain. Superfluous inputs also only add noise.
- **What we want to analyse:** Blocks of strongly related predictors away from the diagonal, from which one representative is enough. The top two rows (the targets) give a first impression of relevance.
- **Method:** **Spearman rank correlation ρ** between all 46 candidates and the two targets. Blue means the two rise together, red means one rises while the other falls; the darker, the stronger. Values with |ρ| ≥ 0.7 are labelled.

**Why Spearman instead of Pearson?** Pearson measures how well the points lie on a *straight line* using the actual values; Spearman first replaces every value by its *rank* and measures whether B rises monotonically when A rises.

- **For XGBoost, Spearman fits:**
  1. **Price spikes:** the Swiss price ranges from −464 to +872 EUR/MWh around a median of about 100. In Pearson a single hour at −464 counts with its full distance; in Spearman it is just rank 1.
  2. **Curved relationships:** residual load → price follows the merit order (flat, then steep once gas plants are needed), and wind speed → wind power is non-linear too. Spearman captures such relationships fully as long as they are monotonic.
  3. **Model alignment:** tree models split at thresholds and only use the *ordering* of values, which is exactly what Spearman measures.
- **For the linear reference model, Pearson remains useful:** a linear regression uses the raw values, so Pearson shows the linear signal it can exploit. A strong Spearman correlation of a curved driver (e.g. radiation vs. hour of the day: Pearson −0.68, Spearman −0.81) cannot be used by a linear model without non-linear terms, and least squares shares Pearson's sensitivity to spikes.

From 2024 the two differ little for linear-like drivers (previous-day price: Pearson 0.84, Spearman 0.88) and more where relationships are curved. Because XGBoost is the primary model, Spearman is the screening criterion, so no single extreme spike dictates the selection.

Neither metric captures non-monotonic effects: the price is high in the morning, low at midday, and high again in the evening, so hour of the day appears weak (ρ ≈ 0.1) even though it matters. Step 2 therefore adds mutual information.

![Multicorrelation matrix of the 46 candidates and the two targets](figures/data_preparation/03_multicorrelation.png)

**What we see:**
- **Prices form one large block.** The Swiss lags and the neighbouring prices are strongly related (ρ 0.71–0.90); AT lag 24 h and CH lag 24 h are almost interchangeable (0.90).
- **Temperature and radiation are almost identical across all five countries** (ρ 0.93–0.98). The weather in central Europe is large-scale; one series per quantity is enough.
- **Wind differs by country** (ρ 0.06–0.47 between countries). North Sea wind in Germany is a different signal from wind in the Alps.
- **Gas price and gas-plant marginal cost** are practically the same series (0.98).
- **Some predictors are partly the season or the time of day in disguise:** the raw reservoir level follows the month (−0.93), temperature the month (−0.85), and radiation the hour of the day (−0.81).
- **German and Swiss holidays** largely coincide (0.88).

### Step 2: Relevance for the target

The two Spearman columns of the relevance analysis are the first two rows of the matrix above: each candidate against the price and against the price change. Step 2 adds **mutual information**, which also captures non-monotonic effects such as the hour of the day. For more insight, the notebook ([02_data_preparation.ipynb](notebooks/02_data_preparation.ipynb), section 4) contains the full relevance chart and table of all candidates.

**Summary:**
- **Price level:** the previous-day and previous-week price are the strongest available signals (ρ 0.88 and 0.85), followed by the reservoir level anomaly (−0.59), the gas-plant marginal cost (+0.57) and temperature and radiation (about −0.3).
- **Price change against the previous day:** the weekend (−0.34) and German wind (−0.15); slow variables such as gas and the reservoir level are ≈ 0.
- **No relationship:** wind in CH, IT and AT, reservoir generation and the raw reservoir level (|ρ| ≤ 0.06).
- **Not usable:** the same-hour neighbouring prices are the strongest signal (AT 0.90), but unknown at forecast time.
- **Caution:** over 2.8 years, slow variables act almost like a date stamp, so mutual information overrates them (raw reservoir level: MI 0.62, ρ ≈ 0.06). Whether they help is decided in the model test.

### Step 3: Clusters, keeping one predictor per group

Hierarchical clustering with the distance 1 − |ρ| groups candidates with |ρ| ≥ 0.8. In each group we keep the one with the highest relevance. Together with Steps 1 and 2, this gives the following decision:

| Decision | Count | Predictors |
|---|---|---|
| **keep** | 14 | CH lag 24 h and 168 h, CH 7-day mean; temperature CH, radiation CH and wind DE for D+2; gas-plant marginal cost; reservoir level anomaly; hour (sin/cos), weekend, Swiss holiday, month (sin/cos) |
| **shorten**: redundant, one representative is enough | 14 | CH lag 48 h, AT lag 24 h, IT-North lag 24 h, CH previous-day mean, gas price, holiday DE; temperature and radiation for DE, FR, IT and AT (8) |
| **drop**: no relationship | 5 | wind CH, IT and AT for D+2, reservoir generation, raw reservoir level |
| **not available** | 4 | same-hour neighbouring prices |
| **test in the model** | 9 | DE and FR lag 24 h, wind FR for D+2, CO₂ price, nuclear CH/FR, run-of-river, net import, 7-day precipitation. These are weak or slow signals and are kept only if they lower the error on the validation folds (see *Validation strategy*) |

### Why each of the 19 candidates is left out

- **Why this figure:** The tables say *that* a candidate is left out. The figure shows for each one *why*, so the decision can be checked by eye.
- **What we want to analyse:**
  - **Redundant (blue):** the candidate against its kept representative. If the points lie on a narrow diagonal, it measures the same thing and adds no new information.
  - **No relationship (red):** the candidate against the Swiss price. A shapeless cloud with ρ ≈ 0 means that the price is distributed the same at high and low values.
  - **Wind per country (bars):** ρ with the price and with the price change, to show which wind is kept.

  Darker areas mean more hours. The temperature and radiation of the four neighbours share one panel each.

![Candidates left out: redundant to a kept predictor or without relationship to the price](figures/data_preparation/05_dropped_predictors.png)

**What we see, panel by panel. Redundant (blue), shortened to one representative:**
1. **CH lag 48 h vs CH lag 24 h (ρ 0.88).** The points lie on the diagonal: the price two days ago adds little to yesterday's price. The autocorrelation confirms this; 48 h (0.74) is lower than both 24 h and 168 h.
2. **AT lag 24 h vs CH lag 24 h (ρ 0.90).** Austria and Switzerland are so closely coupled that yesterday's Austrian price is almost the Swiss one.
3. **IT-North lag 24 h vs CH lag 24 h (ρ 0.80).** It is also close, but with a wider cloud: when Italy is expensive, the Swiss price follows only partly. Still mostly the same information.
4. **CH previous-day mean vs CH 7-day mean (ρ 0.89).** Both describe the current price level. The 7-day mean is steadier, and yesterday is already covered by the 24 h lag.
5. **Gas price vs gas-plant marginal cost (ρ 0.98).** The points form an almost perfect line, because the marginal cost is computed from the gas price (2 × gas + 0.4 × CO₂). We keep the marginal cost, because it also includes CO₂ and has the unit of the electricity price.
6. **Temperature DE/FR/IT/AT vs temperature CH (ρ 0.96–0.98).** A broad but straight band: a warm day in Switzerland is a warm day in the neighbouring countries. The Swiss series represents them all.
7. **Radiation DE/FR/IT/AT vs radiation CH (ρ 0.96–0.98).** The same for the sun. The cloud is wider than for temperature, because clouds are more local, but the ranks still match.
8. **Wind CH, IT and AT (bars).** Only German wind relates to the price change (ρ −0.15), French wind weakly (−0.07) and is tested in the model. Wind in Switzerland, Italy and Austria shows |ρ| ≤ 0.06 for both targets; these countries have little wind power (Switzerland about 18 MW on average).

**No relationship with the price (red), dropped:**

9. **Reservoir generation 72 h earlier (ρ +0.03).** Storage plants run *because* the price is high (they adapt to it), not the other way round. Three days later this says nothing about the price.
10. **Raw reservoir level (ρ +0.06).** The vertical stripes are the weeks of the year: the level only describes the season (ρ −0.93 with the month). Its **deviation from a normal year** is kept instead (ρ −0.59).

**Redundant, shown as a table (both are 0 or 1):**

11. **Holiday DE vs holiday CH (ρ 0.88).** Of 28 holidays, 22 are shared; only 3 are German-only and 3 Swiss-only.

These are pairwise statistics. A tree model can still exploit interactions, for example solar matters only around midday. The list is the starting point for `03_modeling`, where the 9 "test in model" candidates are added one at a time and evaluated on the validation folds.

### Selected predictors for XGBoost

The three steps and the panels above give the following decision for each of the 46 candidates. This list is the input for `03_modeling.ipynb`: the 14 kept predictors form the base model. In the model, the three kept weather forecasts (temperature CH, radiation CH, wind DE) are also used as 24 h changes (Δ, see *Target* in Section 3), so the base model has **17 inputs**. The 9 candidates marked "test in model" are added one at a time and kept only if they lower the error on the validation folds (see *Validation strategy*).

| # | Predictor | Decision | Reason |
|---|---|---|---|
| 1 | `CH lag 24h` | **keep** | strongest available signal (ρ 0.88), representative of the price cluster |
| 2 | `CH lag 48h` | redundant | same as CH lag 24 h (ρ 0.88), lower autocorrelation |
| 3 | `CH lag 168h` | **keep** | weekly pattern, second-strongest signal (ρ 0.85) |
| 4 | `CH mean previous day` | redundant | same as CH 7-day mean (ρ 0.89) |
| 5 | `CH mean 7 days` | **keep** | current price level |
| 6 | `DE lag 24h` | test in model | in the price cluster, but may add neighbouring information |
| 7 | `FR lag 24h` | test in model | in the price cluster, but may add neighbouring information |
| 8 | `IT-North lag 24h` | redundant | same as CH lag 24 h (ρ 0.80) |
| 9 | `AT lag 24h` | redundant | same as CH lag 24 h (ρ 0.90) |
| 10–13 | `DE/FR/IT-North/AT same hour*` | not available | fixed in the same auction, unknown at forecast time |
| 14 | `Temperature CH (D+2)` | **keep** | representative of the temperature cluster (ρ −0.3 with price) |
| 15 | `Radiation CH (D+2)` | **keep** | representative of the radiation cluster (ρ −0.3 with price) |
| 16 | `Wind 100m CH (D+2)` | drop | no relationship (\|ρ\| ≤ 0.06) |
| 17 | `Precipitation 7 days CH` | test in model | weak, slow signal |
| 18, 21, 24, 27 | `Temperature DE/FR/IT/AT (D+2)` | redundant | same as temperature CH (ρ 0.96–0.98) |
| 19, 22, 25, 28 | `Radiation DE/FR/IT/AT (D+2)` | redundant | same as radiation CH (ρ 0.96–0.98) |
| 20 | `Wind 100m DE (D+2)` | **keep** | strongest wind signal for the price change (ρ −0.15) |
| 23 | `Wind 100m FR (D+2)` | test in model | weak signal for the price change (ρ −0.07) |
| 26, 29 | `Wind 100m IT/AT (D+2)` | drop | no relationship (\|ρ\| ≤ 0.06) |
| 30 | `Reservoir level %` | drop | only describes the season (ρ −0.93 with the month), ρ +0.06 with price |
| 31 | `Reservoir level anomaly` | **keep** | strong level signal (ρ −0.59) |
| 32 | `Run-of-river actual (lag 72h)` | test in model | weak, slow signal |
| 33 | `Storage hydro actual (lag 72h)` | drop | no relationship (ρ +0.03), follows the price instead of driving it |
| 34 | `Nuclear CH actual (lag 72h)` | test in model | slow signal, acts partly as a date stamp |
| 35 | `Nuclear FR actual (lag 72h)` | test in model | slow signal |
| 36 | `Net import CH actual (lag 72h)` | test in model | weak signal |
| 37 | `Gas price THE` | redundant | same as gas-plant marginal cost (ρ 0.98) |
| 38 | `CO2 price EU` | test in model | slow signal, partly contained in the marginal cost |
| 39 | `Gas plant marginal cost` | **keep** | price level via the merit order (ρ 0.57) |
| 40, 41 | `Hour sin`, `Hour cos` | **keep** | daily pattern (non-monotonic, visible in mutual information) |
| 42 | `Weekend` | **keep** | strongest signal for the price change (ρ −0.34) |
| 43 | `Holiday CH` | **keep** | holiday effect, representative of the holiday pair |
| 44 | `Holiday DE` | redundant | same as holiday CH (ρ 0.88) |
| 45, 46 | `Month sin`, `Month cos` | **keep** | seasonal pattern |

### Validation strategy: chronological Train / Validation / Test split

Because electricity prices are strongly autocorrelated and exhibit seasonal and regime shifts, **random splitting is invalid** (it would leak future hours and adjacent days into training). For the modelling phase in `03_modeling.ipynb`, we use a strict **three-way chronological split** over the `18.02.2024 – 30.10.2026` dataset (~32.4 months):

| Split | Period | Purpose |
|---|---|---|
| **Train + Validation (expanding-window CV)** | `18.02.2024 – 31.10.2025` (~20.4 months) | Hyperparameter tuning and step-by-step selection of the 9 *"test in model"* candidates. An initial 12-month training window (`02/2024 – 01/2025`, one full seasonal cycle) expands chronologically across rolling 1–2 month validation folds through `10/2025`, always respecting the day-D 12:00 forecast issuance cutoff. |
| **Test holdout** | `01.11.2025 – 30.10.2026` (exact 12 months) | Final out-of-sample evaluation across one complete seasonal cycle, matching Goal 1 (holdout of at least 12 months). Never used for feature selection, model selection, or tuning; evaluated once in `04_evaluation.ipynb`. |

- **Why this split works:** Expanding-window cross-validation tests every tuning and feature decision in `03_modeling.ipynb` across multiple seasons without touching the final 12-month holdout, preventing overfitting on the limited ~2.8-year history.
- **Limitation:** Reserving a full 12-month holdout leaves ~20.4 months for development (only ~8–9 months of post-initial-year validation folds), so validation metrics carry higher seasonal variance than a multi-year validation set; this is why we evaluate both nMAE and rMAE across folds.
- **Relation to the pretest:** The pretest, the variable importance and the second run (`03_modeling.ipynb`, Sections 2–4) all use the same development period and the same five validation folds (Feb–Mar, Apr–May, Jun–Jul, Aug–Sep, Oct 2025). The holdout is therefore not touched by any comparison or decision.

### Model choice: XGBoost

Based on these findings, we chose **XGBoost** (gradient-boosted decision trees) as our primary model, while keeping a **purely additive Multiple Linear Regression** as our transparent reference benchmark.

- **Strengths of XGBoost:** It handles non-linear thresholds (the merit-order knee), feature interactions (such as solar × midday × summer), extreme price spikes, and missing values natively. Sequential boosting corrects systematic errors in difficult hours (evening peaks, negative prices) while regularisation limits outlier chasing. Autocorrelation does not violate an assumption of XGBoost, since it makes none about the errors (unlike the significance tests of ordinary least squares); it is used as a signal through the lags. Chronological splitting is still strictly required to prevent temporal leakage.
- **Trade-offs of XGBoost:** Tree models cannot extrapolate beyond the target range seen in training (which we mitigate by predicting the 24 h price change rather than the raw level), are less directly interpretable than linear coefficients (requiring feature importance / SHAP for explanations), and can overfit a ~2.8-year dataset if hyperparameters are not regularised via chronological CV.

**Why not a classical time-series model (ARIMA, SARIMA, SARIMAX)?** Although classical time-series models offer a transparent statistical formulation and well-understood uncertainty intervals, our price series violates their core assumptions:
- **The series is not stable.** The price level changes sharply between years (the 2022 crisis; from 76 EUR/MWh in 2024 to 131 EUR/MWh in January–October 2026), and the market switched to 15-minute products on 01.10.2025. SARIMA assumes that the structure of the series stays the same after differencing.
- **It has several seasonalities at once:** the day (24 h), the week (168 h) and the year. SARIMA handles one seasonal period well; several make it slow and unstable.
- **Extreme values.** Negative prices down to −464 EUR/MWh and spikes up to 872 EUR/MWh distort a linear model with normally distributed errors.
- **Many external drivers with non-linear effects.** SARIMAX can include external variables, but only *linearly*. The effect of wind on the price depends on whether gas plants are needed (merit order), and a holiday has a different effect at midday than in the evening.

**Why not multiple linear regression as the primary model?** We intentionally keep Multiple Linear Regression **purely additive** (a plain linear combination of the predictors, without advanced manual polynomial terms, splines, or interaction engineering) so it serves as a simple, fast, and directly interpretable reference benchmark that also extrapolates linearly. However, an additive linear model assumes every predictor adds a fixed amount to the price independently of all others. That does not match how the electricity market works: more demand hardly matters while hydro and nuclear cover it, and becomes expensive once gas plants are needed; solar lowers the price only at midday and primarily in summer.

**Pretest.**
- **Why this figure:** The selection so far rests on correlations. Before the actual modelling we check two design choices on the five validation folds of the development period (see *Validation strategy*; the holdout is not used): whether archived D+2 weather forecasts are worth the effort, and how purely additive Multiple Linear Regression compares against XGBoost and the naive baselines.
- **What we want to analyse:** Left, how much the error drops with the weather forecast compared with no forecast and with the (unavailable) TSO forecast. Right, how the naive baselines (training mean and previous-day price), purely additive Multiple Linear Regression, and XGBoost compare on the exact same 17 inputs (the 14 kept predictors plus the 24 h changes (Δ) of the three kept weather forecasts), including the mean nMAE and rMAE over the folds and the standard deviation of the daily nMAE.

![Pretest: value of the weather forecast and comparison of naive baselines, purely additive linear regression, and XGBoost](figures/modeling/01_pretest.png)

| Variant (17 inputs, untuned) | Available on day D? | Mean validation nMAE | rMAE | Daily nMAE SD |
|---|---|---|---|---|
| Naive: training mean price | yes | 33.3 % | 2.11 | 15.5 % |
| Naive: previous-day price (lag 24 h) | yes | 17.1 % | 0.95 | 14.0 % |
| XGBoost **without** forecasts for D+2 | yes | 14.1 % | 0.77 | 9.7 % |
| **XGBoost with the weather forecast** (temperature CH, radiation CH, wind DE) | yes | **12.4 %** | **0.68** | **8.3 %** |
| XGBoost with the weather forecast of all countries (all 15 series) | yes | 12.2 % | 0.67 | 8.1 % |
| XGBoost with the TSO forecast, i.e. pretending D+1 were D+2 | **no** | 10.3 % | 0.60 | 6.5 % |
| Multiple linear regression (purely additive) | yes | 14.7 % | 0.81 | 9.2 % |
| XGBoost with the default L2 / MSE objective | yes | 13.0 % | 0.72 | 8.1 % |

**Value of the weather forecast.** Even without any forecast for D+2 XGBoost beats the naive previous-day forecast (14.1 % vs 17.1 %). The selected weather forecast lowers the error to **12.4 %**, which recovers a little less than half of the gain the TSO forecast would bring (1.7 of 3.8 percentage points). Using all 15 weather series lowers the error only slightly (12.2 %), so the base model keeps the three selected series. Pretending that the TSO forecast for D+1 were already known for D+2 gives 10.3 %—a number that would be too optimistic and unreachable in operation.

**Comparing Linear Regression and XGBoost.** Untuned and on the same 17 inputs, XGBoost with L1 / MAE loss (`objective="reg:absoluteerror"`, aligned with the nMAE) is **2.3 percentage points** better than purely additive linear regression (12.4 % vs 14.7 %), and it is ahead in **every one of the five folds**. The L1 loss is better than the default L2 loss (13.0 %), because squared-error splits over-react to extreme price spikes; L2 wins only in the Apr–May fold. The folds differ strongly in difficulty: Apr–May 2025 is the hardest (naive 25.5 %, XGBoost 19.1 %), with many solar hours and negative prices, while Feb–Mar and Oct 2025 are the easiest (XGBoost 7.9 % and 6.7 %).

### Feature & Variable Importance: XGBoost vs. Multiple Linear Regression

To inspect which predictors drive each model—and whether both models rely on the same drivers—we compute model-native importance on the exact same 17 inputs (the 14 kept predictors plus the 24 h changes (Δ) of the three kept weather forecasts) and Δ-price target, both models fitted on the development period (`18.02.2024–31.10.2025`):
- **XGBoost (`total_gain`):** normalized `feature_importances_` (summing to 100 %), measuring each feature's share of total loss reduction across all tree splits.
- **Multiple Linear Regression (`ΔR²`):** drop-one-column `ΔR² = R²_full − R²_reduced`, refitting the linear regression without the predictor (full `R² = 0.543`), measuring the unique linear variance lost when each predictor is removed while all other 16 predictors remain.

![Feature importance in XGBoost (total_gain) side-by-side with variable importance in purely additive Multiple Linear Regression (drop-one ΔR²)](figures/modeling/02_variable_importance.png)

**Do both models rely on the same features?**
- **Strong agreement at the top:** Both models rank the **exact same top 3 predictors in the exact same order**—`CH lag 24h` (`25.7 %` total gain / `ΔR² = 0.304`, capturing mean reversion from yesterday's price), `Weekend` (`13.5 %` / `0.061`, capturing the Saturday/Sunday demand drop), and `CH lag 168h` (`12.0 %` / `0.051`, weekly seasonality). Both models also place `Radiation CH (D+2)` (`7.3 %` / `0.042`, 5th and 4th) and German wind (`Wind 100m DE (D+2)` / `Δ Wind 100m DE (D+2)`) among the top drivers. Overall the two rankings agree moderately (Spearman ρ = 0.66 between the ranks).
- **Key differences explained by model mechanics:**
  1. **German wind level vs. 24 h wind change:** XGBoost ranks `Δ Wind 100m DE (D+2)` #4 (`10.5 %`), whereas the linear regression assigns it a small `ΔR²` (`0.010`, #9) and ranks `Wind 100m DE (D+2)` higher (`0.019`, #5). Because the two wind series are collinear, drop-one `ΔR²` only credits *unique* variance lost when one column is removed while its correlated partner stays in the model.
  2. **Slow macro & regime variables (`CH mean 7 days`, `Reservoir level anomaly`, `Gas plant marginal cost`):** Nearly zero unique `ΔR²` in the purely additive linear regression (`≤ 0.008`) because slow variables barely change from day to day and have little direct linear effect on a 24 h price *change*. In XGBoost (`3.0–5.4 %` each), trees use them as **regime-conditioning splits** (a sunny or windy day shifts prices differently when reservoirs are scarce or gas marginal costs are high).
  3. **Intraday & holiday terms (`Hour sin`, `Holiday CH`):** Rank higher in the linear regression (`ΔR² = 0.018` and `0.012`, #6 and #8, vs #14 and #17 in XGBoost) because a purely additive linear model needs both cyclic components and an explicit holiday indicator to approximate intraday/holiday shifts, whereas XGBoost isolates midday and night regimes interactively via `Hour cos` (`5.0 %`) and `Radiation CH (D+2)`.

### Second run: improving both models on the validation folds

Both models are improved step by step; a step is kept only if it lowers the mean validation nMAE of that model, and the linear regression is offered the fair counterpart of every XGBoost step (`03_modeling.ipynb`, Section 4). All inputs are known on day D at 12:00.

![Second run: steps decided on the validation folds and error per fold](figures/modeling/03_second_run.png)

| Step | XGBoost | Linear regression |
|---|---|---|
| First run (17 inputs, untuned) | 12.4 % | 14.7 % |
| 1 Calendar: hour, weekday, month as plain numbers (XGBoost) / weekday dummies (LR) | **11.6 %** | 14.6 % |
| 2 Loss: L2 instead of L1 (XGBoost, not kept) / median regression (LR) | 12.2 % (not kept) | **13.4 %** |
| 3 Tuning: depth 8, min. leaf 20, 300 trees (XGBoost only) | 11.4 % | – |
| 4 "Test in model" candidates, one at a time | 11.2 % (DE lag 24 h, FR lag 24 h, CO₂ kept) | 13.3 % (nuclear CH, run-of-river, precipitation kept) |
| 5 Extra inputs (39 columns, see below) | **10.6 %** | **12.2 %** |
| 6 Smaller learning rate: 0.015 with 1200 trees (XGBoost only) | 10.5 % | – |
| **Second run (rMAE)** | **10.5 % (0.59)** | **12.2 % (0.67)** |

**Extra inputs (step 5).** Five groups, offered as one block:
- *all weather series:* temperature, radiation and wind of all five countries with their Δ;
- *day type of D+1:* Swiss and German holiday on the day before the target day, German holiday, and the change of the day type (workday ↔ weekend/holiday) against D+1, because a holiday on D+1 makes the lag-24 starting point misleading;
- *price shape of D+1:* mean, minimum, maximum and standard deviation of the known D+1 prices, the position of the lag-24 hour within that day, and the difference between the 168 h and 24 h lag;
- *more price lags:* CH lag 48 h, AT and IT-North lag 24 h;
- *same day type lag:* the price of the same hour on the most recent day of the same type (for a Monday the Friday instead of the Sunday).

Some of these were left out in Step 3 as redundant (e.g. CH lag 48 h, AT lag 24 h, the weather of the neighbouring countries). Redundancy does not harm a tree model (Step 1); it only makes the importance harder to read. The selection of Steps 1–3 therefore defines the interpretable base model with 17 inputs, while the final XGBoost uses 58 inputs because they lower the validation error.

- **XGBoost improves from 12.4 % to 10.5 %** (rMAE 0.68 → 0.59; 10.49 % when the nMAE is computed over all validation hours together, as in Goal 1). The largest gains come from the **calendar as plain numbers** (−0.8 percentage points) and the **extra inputs** (−0.6).
- **The hyperparameter tuning itself changes little** (−0.16 percentage points; the five best of 18 combinations lie within 0.13 percentage points), and neither does the smaller learning rate (−0.12).
- **The linear regression also improves** (14.7 % → 12.2 %), mostly from the median regression and the extra inputs, so the gap shrinks from 2.3 to 1.7 percentage points. XGBoost stays better in every fold.
- The **final XGBoost** (58 inputs) is trained on the whole development period and evaluated once on the holdout in Section 5.

## Implementation

- Notebook to run the data modeling: [03_modeling.ipynb](notebooks/03_modeling.ipynb)
- Reusable, modular code is outsourced to separate `.py` files: [src/data_modeling.py](src/data_modeling.py) (periods and folds, extra features of D+1, model factories, nMAE/rMAE, cross-validation, tuning grid, forward selection, importance, saving the model)
- Figures: `figures/modeling`

---

# 5. Evaluation

> ⚠️ **Deliverable - 10.12.2026:** Discuss your results in the light of the project goals.

- Notebook to run the evaluation: [04_evaluation.ipynb](notebooks/04_evaluation.ipynb)

- All visualizations can be found in `figures/eval`.


## Results
*List major results. Results often come in the form of evaluation metrics.  A short introduction can be found [here](https://www.ibm.com/think/topics/model-evaluation).*

## Interpretation
*Interpret results in the light of the problem statement. Could you solve the problem? An important issue in the interpretation is practical applicability. Is your solution generalizable?*

## Limitations

### Weather forecast instead of production forecasts in MW (possible extension)

**How the idea came up.** When preparing the forecasts we asked why the TSO forecasts for solar, wind and load cannot simply be used for D+2. The answer was timing: they are only published for the next day, in the evening of D+1. So we asked the next question: *is there no weather API that forecasts two days ahead?* There is, but it delivers **weather** (W/m², km/h, °C), not **production in megawatts**. The TSOs close this gap with their own models, which convert the weather forecast into solar, wind and load forecasts.

**What the extension would do.** An intermediate model per country and quantity would learn to map the weather forecast plus the calendar (and a trend for new solar and wind capacity) to the measured production. From its output the **residual load** for D+2 could be computed (load − solar − wind). This is the quantity that physically sets the price via the merit order, and it was the strongest driver in the EDA.

**Why it could be worth it.**
- The price model would get a few physically meaningful inputs in MW instead of many raw weather series, and would no longer have to learn the detour *weather → production → price* by itself.
- The growth of solar and wind capacity over the years would be handled in the intermediate model; for the price model the same wind speed would otherwise mean more production every year.
- The intermediate model must be trained out-of-fold (each period estimated by a model that has not seen it), otherwise its estimates would be too good in training.

**Why we leave it out for now.** We built a first version and tested it. It added a second model and about 25 minutes of computing time, and in a first test it was **not better** than giving the weather forecast directly to XGBoost. Wind two days ahead is hard to convert precisely (22–44 % error per country), and XGBoost already learns the relationship from the weather. The extension becomes interesting if the conversion improves, for example with installed capacity per region, curtailment information or better weather points for offshore wind.

---

# 6. Sustainable Development Goals

> ⚠️ **Deliverable - 17.12.2026:** Describe your results in the light of sustainability.

*The United Nations distinguishes 17 Sustainable Development Goals ([link](https://sdgs.un.org/goals)). Put the results of your project in relation to at least one of these goals. A four-sentence description is sufficient.*

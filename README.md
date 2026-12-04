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
- Reusable code: [src/data_preparation.py](src/data_preparation.py)

The EDA (Section 2) relied on retrospective Pronovo generation data published with a one-month delay. For forecasting, all inputs must be available at forecast issuance time; data preparation therefore combines four hourly/daily/weekly sources cached under `data/raw/` (not versioned; `load_hourly()` downloads the base file automatically on the first run):

| Source | Content | Resolution |
|---|---|---|
| Energy-Charts API (via `analysis/01_fetch_data.py`) | Day-ahead prices CH, DE, FR, IT-North, AT; ENTSO-E actual generation and load; cross-border trade; TSO forecasts (comparison only) | hourly |
| [Open-Meteo Previous Runs API](https://open-meteo.com/en/docs/previous-runs-api) | Archived weather forecasts as issued 2 and 3 days before the target hour, for 35 points in CH, DE, FR, IT, and AT (temperature, radiation, cloud cover, wind at 100 m, precipitation) | hourly, from 18.02.2024 |
| [Energy-Charts – Filling level of storage lakes](https://www.energy-charts.info/charts/filling_level/chart.htm?l=en&c=CH) | Swiss reservoir filling level (SFOE), TWh and anomaly vs. 2015–2023 weekly mean | weekly, from 2000 |
| [Energy-Charts – Spot market prices](https://www.energy-charts.info/charts/price_spot_market/chart.htm?l=en&c=DE) | Gas (THE) and CO₂ prices and gas-plant marginal cost (`2 × gas + 0.4 × CO₂`) | daily |

**Training period: from 2024.** Although prices exist from 2015 (see [Swiss day-ahead prices 2015–2026](figures/eda/01_price_over_time.png)), earlier years do not match today's market:

| Period | Mean price | Spread (std) | Min / max price | Negative hours/year | Suitable for training? |
|---|---|---|---|---|---|
| 2015–2020 | 34–52 EUR/MWh | 12–20 | −60 / 180 EUR/MWh | 5–75 | no (too calm, pre-solar) |
| 2021–2023 | 107–282 EUR/MWh | 40–128 | −143 / 872 EUR/MWh | 1–76 | no (energy crisis) |
| 2024–2025 | 76–102 EUR/MWh | 39–41 | −428 / 318 EUR/MWh | ~300 | yes (current regime) |

2015–2020 understates today's solar-driven swings and negative prices, while 2021–2023 is dominated by the gas and nuclear crisis. Starting in 2024 matches the current regime and aligns with the availability of archived Open-Meteo D+2 weather forecasts; the trade-off is a shorter ~2.8-year history requiring strict chronological validation and regularisation. Plausibility checks for the new reservoir and fuel series are documented in [02_data_preparation.ipynb](notebooks/02_data_preparation.ipynb) (Section 1.1).

## Features

### Forecast situation: why we use archived D+2 weather forecasts

After the Swiss day-ahead auction around 12:00 on day **D**, all 24 prices of **D+1** are known. Our model forecasts **D+2** so an EMS can plan 48 hours ahead (24 h known + 24 h forecast). Every input must therefore be known on day D at 12:00: prices use a lag ≥ 24 h, ENTSO-E actuals 72 h, gas/CO₂ day D, and reservoir levels 7 days.

Transmission system operators (TSOs) publish solar, wind, and load forecasts only for the *next* day—too late for D+2:

```
Day D,   ~12:00   auction → prices for D+1 known → we forecast D+2
Day D+1, ~18:00   TSO forecast for D+2 is published   ← too late for us
```

Using TSO forecasts would leak future information. Instead, we feed **archived weather forecasts** from Open-Meteo ("previous runs") directly into the price model: for each hour of D+2 we select the run already published at 12:00 on day D (2 days ahead for early UTC hours, 3 days ahead otherwise). Using archived forecasts rather than measured weather preserves realistic two-day-ahead forecast errors during training. As the check for German wind confirms (ρ = +0.89), the D+2 wind forecast tracks the large multi-day swings that move Swiss prices:

![German wind production against the wind forecast for D+2, and an example week](figures/data_preparation/02_weather_forecast_d2.png)

### Target: price change against the previous day

Rather than predicting the price level directly, the model predicts the **24 h price change** (`price − CH lag 24h`); the final forecast is `CH lag 24h + predicted change`. Because the price level rises in 2026 (~131 EUR/MWh in Jan–Oct 2026) above most training values, tree models predicting raw levels cannot extrapolate and systematically under-forecast; a 24 h change stays in a comparable range across years (at the trade-off of carrying yesterday's anomalies into the anchor). For the same reason, weather forecasts are also included as 24 h change features (`Δ`).

### Candidate predictors and feature selection

Based on domain knowledge and Section 2, we assembled **46 candidate predictors** in nine groups (saved as `data/processed/candidates_d2.csv`, 24,648 hours × 48 columns). To obtain a compact, interpretable base feature set before modelling, we screened the 46 candidates in three steps (full per-predictor tables, relevance charts, and the 11 dropped-predictor diagnostic panels are in [02_data_preparation.ipynb](notebooks/02_data_preparation.ipynb), Sections 2–6):

1. **Multicorrelation (Spearman ρ):** identifies redundant blocks using rank correlation so extreme spikes (−464 EUR/MWh) and curved merit-order relationships do not distort screening (Pearson remains a supplementary diagnostic for the linear reference model).
2. **Relevance (Spearman ρ & mutual information):** ranks each candidate against price level and Δ-price, using mutual information to capture non-monotonic effects such as time of day.
3. **Hierarchical clustering (`1 − |ρ|`, threshold `|ρ| ≥ 0.8`):** keeps one highest-relevance representative per redundant cluster, drops variables with `|ρ| ≤ 0.06`, excludes unavailable same-hour neighbour prices, and marks 9 weak or slow signals as *"test in model"*.

![Multicorrelation matrix of the 46 candidates and the two targets](figures/data_preparation/03_multicorrelation.png)

The matrix shows tightly coupled price lags (ρ 0.71–0.90), near-identical temperature and radiation across all five countries (ρ 0.93–0.98), country-specific wind (ρ 0.06–0.47), and interchangeable gas price vs. gas-plant marginal cost (ρ 0.98). Together, Steps 1–3 reduce the 46 candidates to **14 kept predictors**—plus the 24 h changes (`Δ`) of the three kept weather forecasts, yielding **17 inputs for the base model**—and **9 candidates to test in modelling**:

| Group | Candidates | Why it is a candidate | Selection result (Steps 1–3) |
|---|---|---|---|
| Swiss price lags | 5 | Strong 24 h and 168 h autocorrelation (Section 2) | **Keep 3:** `CH lag 24h`, `CH lag 168h`, `CH mean 7 days` · Redundant (2): `CH lag 48h`, `CH mean previous day` |
| Neighbour prices (lag 24 h) | 4 | Tight market coupling with DE, FR, IT-North, AT | **Test in model (2):** `DE lag 24h`, `FR lag 24h` · Redundant (2): `AT lag 24h`, `IT-North lag 24h` |
| Neighbour prices (same hour*) | 4 | Coupling benchmark only | **Not available (4):** fixed simultaneously in the auction, unknown at forecast time |
| Swiss weather D+2 | 4 | Heating/cooling, solar output, wind, hydro inflow | **Keep 2:** `Temperature CH`, `Radiation CH` (each with `Δ`) · **Test (1):** `Precipitation 7 days CH` · Drop (1): `Wind 100m CH` (`\|ρ\| ≤ 0.06`) |
| Weather abroad D+2 | 12 | Regional solar/wind/load move European merit order | **Keep 1:** `Wind 100m DE` (with `Δ`, ρ −0.15 with Δ-price) · **Test (1):** `Wind 100m FR` · Redundant (8): Temp & Rad DE/FR/IT/AT · Drop (2): Wind IT/AT |
| Hydro | 4 | Swiss hydropower backbone and seasonal scarcity | **Keep 1:** `Reservoir level anomaly` (ρ −0.59) · **Test (1):** `Run-of-river actual (lag 72h)` · Drop (2): raw `Reservoir level %` (pure season), `Storage hydro actual` (follows price) |
| Nuclear & trade | 3 | Outages (e.g. Gösgen 2025) and cross-border flows | **Test in model (3):** `Nuclear CH`, `Nuclear FR`, `Net import CH` (all lag 72 h; slow signals) |
| Fuels | 3 | Gas plants often set the marginal price | **Keep 1:** `Gas plant marginal cost` (ρ +0.57) · **Test (1):** `CO2 price EU` · Redundant (1): `Gas price THE` (ρ 0.98) |
| Calendar | 7 | Daily, weekly, seasonal, and holiday effects | **Keep 6:** `Hour sin/cos`, `Weekend` (ρ −0.34 with Δ-price), `Holiday CH`, `Month sin/cos` · Redundant (1): `Holiday DE` (22/28 shared) |

### Missing values

1. **Lead-in from December 2023:** loaded for prices, actual generation, and trade so 72 h and 168 h lags are populated from 01.01.2024.
2. **Short gaps (≤ 7 days):** filled from the same hour on the previous day (or previous week), matching market periodicity (fills 30 h of French nuclear and 2 h of neighbour prices).
3. **Not filled:** 01.01.–17.02.2024, where Open-Meteo lacks archived 100 m wind forecasts. The modelling dataset therefore starts on **18.02.2024**. Target prices have no gaps and are never imputed.


---

# 4. Data Modeling

## Concept

Starting from the 17 base inputs selected in Section 3, modelling follows a linear progression strictly within the development period (`18.02.2024 ? 31.10.2025`), leaving the 12-month test holdout untouched for Section 5. We first establish a leak-free chronological validation split and benchmark naive baselines, purely additive Multiple Linear Regression, and XGBoost in a first run. We then run a structured second-run optimisation on the validation folds, analyse variable importance on the final models, and conclude which model is best suited for D+2 price forecasting.

### Validation strategy

Because hourly electricity prices are strongly autocorrelated and shift across regimes, random splitting would leak future information. We use a strict three-way chronological split over `18.02.2024 ? 30.10.2026`:

| Split | Period | Purpose |
|---|---|---|
| **Development (expanding-window CV)** | `18.02.2024 ? 31.10.2025` (14,655 h) | Initial 12-month training window (`02/2024 ? 01/2025`) expanding across five chronological validation folds (Feb?Mar, Apr?May, Jun?Jul, Aug?Sep, Oct 2025), respecting the day-D 12:00 cutoff. Used for all comparisons, feature selection, and tuning. |
| **Test holdout (untouched)** | `01.11.2025 ? 30.10.2026` (12 months) | Final out-of-sample evaluation across one complete seasonal cycle (Goal 1), evaluated once in `04_evaluation.ipynb`. |

Expanding-window CV tests every decision across multiple seasons without touching the holdout; because only ~9 months of validation folds remain after the initial year, we report both **nMAE** and **rMAE** (relative to 168 h persistence; Lago et al., 2021).

### Models and consolidated comparison

We choose **XGBoost** (gradient-boosted decision trees) as our primary model and keep a **purely additive Multiple Linear Regression** (no manual polynomials or interactions) as a transparent reference benchmark. XGBoost natively captures merit-order thresholds, feature interactions (e.g., solar ? midday ? summer), and price spikes, and?unlike classical OLS inference?makes no uncorrelated-error assumptions (chronological splitting still guards against leakage); its main trade-off is lower direct interpretability and the inability to extrapolate raw levels (addressed via the 24 h change target). Classical time-series models (ARIMA/SARIMAX) are excluded because the series combines multiple seasonalities (24 h, 168 h, annual), regime breaks, extreme spikes, and non-linear external drivers.

All configurations evaluated on the five validation folds are summarised in one table:

| Configuration | Inputs | Loss / estimator | Key settings | Val. nMAE | Val. rMAE | Daily nMAE SD |
|---|---:|---|---|---:|---:|---:|
| Naive: training mean price | 0 | Constant mean | Expanding training mean | 33.3 % | 2.11 | 15.5 % |
| Naive: previous-day price (`CH lag 24h`) | 1 | Persistence | Yesterday's price | 17.1 % | 0.95 | 14.0 % |
| Linear regression ? **first run (base)** | 17 | OLS (L2) | Purely additive, sin/cos calendar | 14.7 % | 0.81 | 9.2 % |
| Linear regression ? **second run (final)** | 65 | Median reg. (L1) | Weekday dummies + 3 test + 39 extra inputs | 12.2 % | 0.67 | ? |
| XGBoost ? **first run (base, L2)** | 17 | Squared error (L2) | Depth 5, leaf 50, 600 trees, lr 0.03 | 13.1 % | 0.72 | 8.1 % |
| XGBoost ? **first run (base, L1)** | 17 | Absolute error (L1) | Depth 5, leaf 50, 600 trees, lr 0.03 | 12.5 % | 0.69 | 8.4 % |
| **XGBoost ? second run (final)** | **60** | **Absolute error (L1)** | **Plain calendar, depth 8, leaf 20, 1200 trees, lr 0.015** | **10.5 %** | **0.58** | **?** |

### First run: value of D+2 weather forecasts and baseline comparison

Before tuning, we verify on the five validation folds whether archived D+2 weather forecasts add value and how XGBoost compares against purely additive linear regression on the exact same 17 base inputs:

![Pretest: value of the weather forecast and comparison of naive baselines, purely additive linear regression, and XGBoost](figures/modeling/01_pretest.png)

- **D+2 weather forecasts pay off:** Even without D+2 forecasts, XGBoost beats previous-day persistence (`14.0 %` vs. `17.1 %`). Adding the three selected weather forecasts lowers validation nMAE to **`12.5 %`** (all 15 weather series: `12.2 %`), recovering nearly half the gap to an unavailable TSO next-day forecast (`10.4 %`, shown only as an unattainable reference).
- **XGBoost vs. Linear Regression:** On the same 17 inputs, untuned XGBoost with L1/MAE loss outperforms purely additive OLS by **2.3 percentage points** (`12.5 %` vs. `14.7 %`) and wins in every fold. L1 loss also beats L2 (`13.1 %`) because squared-error splits over-react to price spikes.

### Second run: step-by-step optimisation on the validation folds

Starting from the 17-input base models, both XGBoost and Linear Regression are offered fair, model-appropriate improvements in six sequential steps. A step is kept only if it reduces mean validation nMAE:

![Second run: steps decided on the validation folds and error per fold](figures/modeling/02_second_run.png)

| Step | XGBoost inputs | XGBoost nMAE | LR inputs | LR nMAE |
|---|---:|---:|---:|---:|
| First run (base model) | 17 | 12.5 % | 17 | 14.7 % |
| 1 Calendar: plain numbers (XGB) / weekday dummies (LR) | 16 | **11.6 %** | 23 | 14.6 % |
| 2 Loss: L2 check (XGB, not kept) / median regression L1 (LR) | 16 | 12.2 % (not kept) | 23 | **13.4 %** |
| 3 Tuning: depth 8, min. leaf 20, 300 trees (XGB only) | 16 | 11.4 % | 23 | ? |
| 4 Forward selection of 9 *"test in model"* candidates | 21 | 11.2 % (5 kept) | 26 | 13.3 % (3 kept) |
| 5 Extra D+1 & multi-country weather block (+39 columns) | 60 | **10.6 %** | 65 | **12.2 %** |
| 6 Smaller learning rate: 0.015 with 1200 trees (XGB only) | 60 | **10.5 %** | 65 | ? |
| **Final second run (rMAE)** | **60** | **10.5 % (0.58)** | **65** | **12.2 % (0.67)** |

**Why previously excluded predictors were reintroduced (and how the final model reaches 60 inputs):**
The feature screening in Section 3 deliberately produced a minimal, non-redundant **17-input base model** (`14` predictors + `3` weather `?`) so baseline comparisons and early diagnostics stayed clean. In Step 1, replacing the four cyclic sin/cos features with three plain integers (`Hour`, `Weekday`, `Month`) gives `16` inputs (?0.9 pp, because trees split directly on hours and weekdays). Step 4 adds 5 of the 9 *"test in model"* candidates (`DE lag 24h`, `CO2 price EU`, `Nuclear CH`, `Nuclear FR`, `Run-of-river`) ? `21` inputs. Step 5 then adds **39 extra inputs** known at day D 12:00 ? **`60` inputs** total: (i) newly engineered D+1 context (D+1 price mean/min/max/std, holiday on D+1, workday?weekend transition, and *same-day-type lag*, e.g. Friday instead of Sunday for Monday), plus (ii) previously excluded redundant neighbours and weather series (`CH lag 48h`, `AT`/`IT-North lag 24h`, all 5 countries' weather + `?`). While redundant features were omitted from the base model to simplify screening, redundancy does not harm regularised gradient-boosted trees?and offering them back in Step 5 lowered validation nMAE by another **0.6 percentage points** (for LR, Step 5 similarly brought `26 ? 65` inputs and ?1.0 pp). Hyperparameter tuning itself contributed only ?0.18 pp (the top 5 of 18 grid settings lie within 0.13 pp).

### Variable importance of the final models

To see which predictors actually drive the **final** models?XGBoost (60 inputs) and median regression (65 inputs), both fitted on the full development period (`02/2024 ? 10/2025`)?we plot the top 12 individual inputs and the summed importance across all predictor groups. For XGBoost we use normalized **`total_gain` (%)**; for the final median regression we use **permutation `?MAE` (EUR/MWh, 10 repeats)**, which matches its L1 loss directly and avoids the collinearity collapse of drop-one `?R?` when derived difference features are present (the 17-input base-model ranking is kept in `03_modeling.ipynb` for reference).

![Variable importance of the final models: top 12 predictors and group-level sums for final XGBoost and final linear regression](figures/modeling/03_variable_importance.png)

- **Core drivers align across both final models:** price lags, the D+1 / same-day-type price structure, calendar/day-type indicators, and D+2 weather (especially German wind and solar radiation) dominate both models, while slow fuel (`1.8 %` / `0.02`) and hydro/nuclear (`1.4 %` / `0.01`) series play a secondary role.
- **How the final models differ from each other (and from the base model):** In the 17-input base model, `CH lag 24h`, `Weekend`, and `CH lag 168h` were the top three for both models. Once the second-run features are added, XGBoost shifts its top two splits directly to the engineered differences **`Same day type minus lag24`** (`24.0 %`) and **`lag168 minus lag24`** (`13.8 %`)?together with `D+1` price shape accounting for **46.9 %** of total gain?followed by **D+2 wind** (`13.6 %`, led by `? Wind 100m DE` at `7.3 %`). Final median regression continues to place the largest weight on raw lags (`CH lag 24h`, `CH lag 168h`), `Weekend`, and weekday dummies alongside `Same day type minus lag24` and `Radiation CH (D+2)`.

### Conclusion

- **Best-suited model:** **XGBoost (60 inputs, L1/MAE loss)** is the best model for D+2 Swiss day-ahead price forecasting. It achieves a mean validation nMAE of **10.5 %** (**10.41 %** pooled across all validation hours; **rMAE = 0.58**), outperforming previous-day persistence by **6.6 percentage points** (`17.1 %`) and the final median linear regression by **1.8 percentage points** (`12.2 %`, `rMAE = 0.67`), winning in every single validation fold.
- **Why XGBoost wins:** Its advantage comes primarily from feature representation and non-linear interactions (plain calendar splits, same-day-type and D+1 price-shape context, and multi-country D+2 wind/solar forecasts), rather than heavy hyperparameter tuning.
- **Standing against Goal 1:** On the development validation folds, validation nMAE (`10.41 %` pooled) sits just above our `< 10 %` target while `rMAE = 0.58` is right at the state-of-the-art benchmark (`? 0.57`). The final XGBoost model (trained on the full development period) and the final median linear regression reference are saved for a single, unbiased out-of-sample evaluation on the untouched 12-month holdout (`01.11.2025 ? 30.10.2026`) in Section 5.

## Implementation

- Notebook to run the data modeling: [03_modeling.ipynb](notebooks/03_modeling.ipynb)
- Reusable code: [src/data_modeling.py](src/data_modeling.py) (periods and folds, D+1 extra features, model factories, nMAE/rMAE, CV, tuning grid, forward selection, importance, model persistence)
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

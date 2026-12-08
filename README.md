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
By the end of the semester, we aim to develop and validate a transparent analysis engine processing European day-ahead prices and generation data (via energy-charts.info) to explain price drivers. Success is measured by a normalized Mean Absolute Error (nMAE = MAE / mean absolute price) of under 10% for our 24-hour day-ahead price forecasts, evaluated on a holdout of at least 12 months (one full seasonal cycle).

**Why 10%?** A naive forecast ("same hour last week") reaches an nMAE of 14–25% per year (avg. 17.6%), depending on how strongly prices fluctuate ([analysis/06_target_value.py](analysis/06_target_value.py)). Good models reduce this error to 38–68% of the naive one (relative MAE, rMAE; Lago et al., 2021). At average volatility, nMAE < 10% therefore corresponds to rMAE ≈ 0.57. We report the rMAE alongside the nMAE so that results stay comparable between calm and volatile periods.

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

Pronovo is published one month late, so it is only used to find out **which** variables explain the price. The forecast model itself may only use inputs that exist when the forecast is made (Section 3).

## Exploratory Data Analysis

- Notebook to run the EDA: [01_data_understanding.ipynb](notebooks/01_data_understanding.ipynb)

**What we did:** We downloaded the data behind the two Energy-Charts views (retrieved on 30.10.2026), checked its quality and looked for patterns in the price and for its drivers. **Why:** to find out whether the price can serve as a forecast target and which variables are worth collecting for the model.

### Data Quality

**Day-ahead price and volume (2015 – 30.10.2026)**
- 103'704 hourly values, no gaps and no missing prices.
- The Swiss series stays **hourly** even after the EU switch to 15-minute products (01.10.2025), so a forecast for a 15-minute tariff (EKZ) applies per hour.
- Volume misses one hour per year (spring daylight-saving change, an artefact of the source).
- Extreme values (−464 to +872 EUR/MWh) are real market events, not errors, so they are kept.

**Electricity production, Pronovo (2020 – 31.08.2026)**
- 15-minute values without gaps, but published with a **one-month delay**.
- The reporting schema changes several times (hydro only as a total in 2020, nuclear missing until 09/2022, renamed categories). The data set is complete and comparable only from **01.10.2022**.
- Load and most of the trade balance are only hourly values repeated four times.

**Data coverage.** The top heatmap shows, per series and year, the share of expected 15-minute Pronovo values that exist (`2026` only covers January–August). The gaps before October 2022 are reporting changes, not zero production. The bottom timeline shows that prices are complete, volume misses one hour per year, and Pronovo is complete from October 2022.

![Pronovo availability in percent of expected 15-minute timestamps per calendar year and dataset coverage timeline with integer missing counts](figures/eda/00_data_quality.png)

### Insights

Long-term price figures use the full history from 2015, generation figures start in October 2022 (complete schema), and figures about today's market start in 2024. All relationships compare an **already fixed** day-ahead price with production **measured later**; they are hints for the model, not proof of cause and effect.

#### Yearly price levels and current-regime distribution

**Swiss day-ahead prices, 2015–2026.** Prices did not repeat a stable yearly cycle but went through three phases: calm and low before the crisis (annual means **34–52 EUR/MWh in 2015–2020**), the 2022 energy crisis (**282 EUR/MWh** mean, **3'132 hours above 300 EUR/MWh**), and a more volatile phase afterwards (**131 EUR/MWh in Jan–Oct 2026**). A model must therefore be tested in chronological order.

![Full Swiss day-ahead price series: daily means and 30-day mean](figures/eda/01_price_over_time.png)

**Hourly price distribution, from 2024.** The median is **102 EUR/MWh**; the axis is cut at −100 to +250 EUR/MWh for readability (all values stay in the data). Two things stand out:
- **Negative prices (orange, 834 hours):** with a lot of sun and wind and low demand, inflexible plants pay to keep running rather than shut down and restart.
- **A small peak at exactly 0 EUR/MWh:** many solar and wind plants stop producing at zero instead of accepting negative prices.

![Hourly Swiss day-ahead price distribution from 2024, trimmed to -100 to +250 EUR/MWh with negative prices highlighted in orange](figures/eda/02_price_distribution.png)

#### Daily, weekly and seasonal patterns

**Seasonal daily profiles, 2015–2026.** The line is the typical price per hour (median), the band holds the middle half of all hours. In every season prices peak in the morning and evening (high demand) and dip at midday (solar), most strongly on spring and summer weekends.

![Seasonal hourly median price profiles with interquartile bands, split by weekday and weekend](figures/eda/03_daily_profiles_percentiles.png)

**Without the crisis years 2022–2023** the shape stays the same, only the spread becomes narrower (winter: 75 → 46 EUR/MWh). The daily pattern is therefore robust and not an effect of the crisis.

![The same seasonal median and interquartile profiles excluding 2022 and 2023](figures/eda/03b_daily_profiles_percentiles_excl_2022_2023.png)

**Price by weekday and season, from 2024.** Prices are flat from Monday to Friday and drop at the weekend. The weekend drop is much stronger in summer than in winter: less industrial demand meets a lot of midday solar. Weekday and season are therefore strong candidate features.

![Seasonal weekly price patterns with median lines and 25th–75th percentile bands](figures/eda/04_weekly_pattern.png)

**Autocorrelation.** The price closely resembles the same hour one day earlier (**r = 0.85** at 24 h) and one week earlier (**r = 0.81** at 168 h). This is why the model uses yesterday's and last week's price as inputs and why these "naive" forecasts serve as baselines (nMAE **14.2 %** and **16.0 %** in 2025).

![Hourly Swiss price autocorrelation with daily, two-day and weekly lags highlighted](figures/eda/13_autocorrelation.png)

#### Intraday spreads create opportunities

**Mean daily spread (max − min) by month.** The daily price swings have grown strongly (about **20–25 EUR/MWh** per day in 2015–2020, **79 in 2025** and **110 in Jan–Oct 2026**), and negative hours rose from 9 in 2015 to about 300 per year. This increases the potential for battery scheduling. Since the prices of the next day are already published, a forecast for the second day must add value **on top** of these known prices.

![Monthly mean daily price spread in EUR per MWh](figures/eda/05_daily_spread.png)

#### Seasonal generation and trade

**Monthly production by source (from Oct 2022).** Nuclear dips every summer (maintenance), hydro peaks in summer (snowmelt) and PV grows every year. In summer Switzerland therefore produces more than it needs and **exports** (up to −4.0 TWh/month); in winter it **imports** (up to +1.9 TWh/month). Because of this trade, the prices of the neighbouring countries are candidate predictors.

![Separate monthly production lines and the corresponding load and import/export balance](figures/eda/08_power_mix_month.png)

**Production profiles in winter and summer 2025.** PV has a strong midday peak in summer; storage hydro is scheduled differently. These are measured profiles, not forecasts available before the auction.

![Winter and summer 2025 generation profiles, each producer shown separately with an interquartile band](figures/eda/09_generation_daily_profile.png)

**PV share of Swiss generation.** The share rose from **7.4 % (2023)** to **8.4 % (2024)** and **13.4 % (2025)**; the **18.4 %** in 2026 covers only January–August and is not directly comparable.

![Annual PV production share, with partial-year 2026 distinguished in a separate color](figures/eda/07_pv_share.png)

#### Residual load is the strongest Swiss price signal

**Rank correlations, since 2024.** Residual load (load − PV − wind, i.e. what other power plants or imports must cover) relates most strongly to the price (**ρ = 0.55**), clearly more than load alone (0.26), PV (−0.29) or Swiss wind (0.04).

![Spearman correlations between the fixed day-ahead price and measured Swiss variables](figures/eda/10_correlations.png)

**Price against residual load, PV and trade.** The black lines are median prices per bin. The price rises clearly with residual load, while trade shows almost no relationship (ρ = 0.06). Time of day and season still influence both axes.

![Measured residual load, PV and trade versus price with binned median curves](figures/eda/11_scatter_drivers.png)

**Residual load and price over the day.** In summer the median price falls to **28 EUR/MWh at 14:00** and rises to **114 EUR/MWh at 20:00**; residual load shows the same midday trough. In winter the curve is much flatter. The auction anticipates sunshine and demand one day ahead.

![Winter and summer hourly median residual load above the corresponding fixed day-ahead price profiles](figures/eda/14_residual_load_price_daily_profile.png)

#### Solar matters more than Swiss wind

**Midday price by PV output, since 2024.** Between 11:00 and 15:00 the median price falls the more PV is produced.

![Median midday day-ahead price by Swiss PV power bin](figures/eda/12_solar_midday_price.png)

**PV versus wind.** On the same price axis, PV (**ρ = −0.29**) relates much more strongly to the price than Swiss wind (**ρ = +0.04**). This says nothing about wind in Germany, which is examined in Section 3.

![Side-by-side Swiss solar and wind relationships with price on the same price scale](figures/eda/15_solar_wind.png)

#### Conclusion

The price series is complete and suitable as a forecast target. It shows strong yearly regime shifts and stable daily and weekly patterns. Residual load and solar are the most promising Swiss drivers, Swiss wind is weak. Because Pronovo is published late, the model needs other inputs that exist at forecast time (Section 3). Details on the forecast timing and the naive baselines: [01_data_understanding.ipynb](notebooks/01_data_understanding.ipynb), Sections 5.4–6.

### Visualizations

The entire set of visualizations can be found in `figures/eda`.

---

# 3. Data Preparation

- Notebook to run the data preparation: [02_data_preparation.ipynb](notebooks/02_data_preparation.ipynb)
- Reusable, modular code is outsourced to separate `.py` files: [src/data_preparation.py](src/data_preparation.py)

**What we did:** We built one hourly table from 2024 that contains 46 candidate predictors and the target, using only information that is known when the forecast is made. **Why:** the EDA sources explain the price only in hindsight; a real forecast needs inputs that exist on the day it is issued.

All sources are downloaded on the first run and cached under `data/raw/` (not versioned); if the hourly base file from `analysis/01_fetch_data.py` is missing, `load_hourly()` starts that download itself (~30 min, the Energy-Charts API throttles requests).

| Source | Content | Resolution |
|---|---|---|
| Energy-Charts API (via `analysis/01_fetch_data.py`) | Day-ahead prices CH, DE, FR, IT-North, AT; actual generation and load; cross-border trade; TSO forecasts (comparison only) | hourly |
| [Open-Meteo Previous Runs API](https://open-meteo.com/en/docs/previous-runs-api) | Weather forecasts as issued 2 and 3 days before the target hour, for 35 points in CH, DE, FR, IT and AT (temperature, radiation, cloud cover, wind at 100 m, precipitation) | hourly, from 18.02.2024 |
| [Energy-Charts – Filling level of storage lakes](https://www.energy-charts.info/charts/filling_level/chart.htm?l=en&c=CH) | Swiss reservoir filling level (SFOE), TWh per region | weekly, from 2000 |
| [Energy-Charts – Spot market prices](https://www.energy-charts.info/charts/price_spot_market/chart.htm?l=en&c=DE) | Gas (THE) and CO₂ prices and the marginal cost of a gas plant (2 × gas + 0.4 × CO₂) | daily |

**Why only from 2024?** A model learns best from a period that resembles the one it will forecast. 2015–2020 was too calm (hardly any negative prices, little solar), 2021–2023 was dominated by the energy crisis (up to 872 EUR/MWh). Since 2024 the market is in today's solar-heavy regime, and archived weather forecasts exist. The price for this is a short history of ~2.8 years. Comparison table and details: [02_data_preparation.ipynb](notebooks/02_data_preparation.ipynb), Section 7.2; what is new compared with the EDA: Section 7.3.

**Result:** the table `candidates` (one row per hour, 46 candidate predictors, 2 targets), saved as **`data/processed/candidates_d2.csv`** (24,648 hours × 48 columns) as the input for `03_modeling.ipynb`. Like all data it is not versioned; running the notebook recreates it.

**The two new sources at a glance.**
- **Why this figure:** the reservoir level and the gas and CO₂ prices are new compared with the EDA. We check whether they look plausible and in which form they belong in the model.
- **What we want to analyse:** Left, does the reservoir level follow the same curve every year? Right, does the Swiss price follow the cost of a gas plant (the most expensive plant still needed sets the price)?

![Swiss reservoir level per year against the 2015–2023 range, and Swiss price against the marginal cost of a gas plant](figures/data_preparation/01_new_sources.png)

- **What we see:** The reservoir level follows the same curve every year (low in April, high in September), so the level itself mainly tells the season. What matters is the **deviation from the usual level**: in early 2024 the lakes were ~10 points fuller than usual and prices were low (76 EUR/MWh); from 2025 they were 3–12 points emptier and prices rose (102 EUR/MWh in 2025, 131 in 2026). This deviation becomes the candidate **reservoir level anomaly**. The gas-plant cost runs parallel to the monthly Swiss price: it explains the price **level** over months, not the swings within a day.

## Features

### Forecast situation: why we use weather forecasts for D+2

The Swiss auction takes place every day around 12:00 for the next day. After the auction on day **D**, the prices of **D+1** are known; our model forecasts the **second day D+2**, so that an energy management system can plan 48 hours ahead. Every input may therefore only contain what is known on day D at 12:00 (prices with a lag of at least 24 h, measured generation with 72 h, gas and CO₂ of day D, reservoir level 7 days old).

**The problem:** the grid operators' (TSO) forecasts for solar, wind and load come too late:

```
Day D,   ~12:00   auction → prices for D+1 known → we forecast D+2
Day D+1, ~18:00   TSO forecast for D+2 is published   ← too late for us
```

**The solution:** weather forecasts reach several days ahead, so we feed the forecast temperature, solar radiation and wind (at 100 m) for CH, DE, FR, IT and AT directly into the model. We use **archived** forecasts as they were issued at the time, including their errors, so that the model is not trained on perfect weather knowledge it will never have in operation. Details: [02_data_preparation.ipynb](notebooks/02_data_preparation.ipynb), Section 1.2.

**Does the weather forecast describe the production?**
- **Why this figure:** the weather forecast replaces the TSO production forecast. We check it with German wind, the largest single driver of price swings.
- **What we want to analyse:** does production rise with the forecast wind speed, and does the forecast follow the swings of a week?

![German wind production against the wind forecast for D+2, and an example week](figures/data_preparation/02_weather_forecast_d2.png)

- **What we see:** Production rises clearly with the forecast wind speed (ρ +0.89): close to zero below ~10 km/h, then almost evenly. The spread is wide (forecast errors two days ahead, curtailment, new turbines), but the forecast follows the change between windy and calm days, which is what moves the price. The weather forecast therefore carries most of the information of a production forecast.

### Target: the change against the previous day

The model predicts **how much the price changes compared with the previous day**; the forecast is yesterday's price plus this change. **Why:** prices in the test period are higher than almost all training values, and tree models cannot forecast beyond what they have seen. A daily change stays in a similar range across years. For the same reason the weather forecasts are also given as change against the previous day (Δ). Details: [02_data_preparation.ipynb](notebooks/02_data_preparation.ipynb), Section 7.1.

### Candidate predictors

We collected every input that, according to the EDA and to how the electricity market works, could influence the Swiss price **and** is known on day D at 12:00:

| Group | Count | Why it is a candidate |
|---|---|---|
| Swiss price lags | 5 | Tomorrow resembles today and last week (autocorrelation, Section 2) |
| Neighbouring prices, lag 24 h | 4 | Switzerland is tightly coupled to DE, FR, IT and AT |
| Neighbouring prices, same hour* | 4 | Comparison only: unknown at forecast time |
| Swiss weather forecast for D+2 | 4 | Temperature (heating, cooling), radiation (solar), wind, precipitation (inflow) |
| Weather forecast for D+2 abroad | 12 | The price is mostly set abroad, where solar and wind decide whether gas plants are needed |
| Hydro | 4 | Hydropower is the backbone of Swiss production; scarce water raises prices |
| Nuclear and trade | 3 | Outages (e.g. Gösgen 2025) shift the supply |
| Fuels | 3 | Gas plants often set the price (merit order) |
| Calendar | 7 | Daily and weekly pattern, weekend and holidays |

Hour and month are encoded as sine and cosine, so that 23:00 lies next to 00:00 and December next to January. The full table of all 46 predictors with unit, meaning and availability: [02_data_preparation.ipynb](notebooks/02_data_preparation.ipynb), Section 2.1.

### Missing values

- **Lead-in:** December 2023 is loaded so that the lags exist from the first day of 2024.
- **Short gaps** (up to 7 days) are filled with the same hour of the previous day or week, matching the daily and weekly pattern (30 hours of French nuclear data, 2 hours of neighbouring prices).
- **Not filled:** archived weather forecasts only exist from 18.02.2024, so the modelling data set starts on that day. The price and the targets are never filled.

---

# 4. Data Modeling

## Concept

**What we did:** We reduced the 46 candidates to a compact set of predictors, split the data chronologically, compared XGBoost with a linear regression and naive forecasts in a pretest, checked which predictors each model relies on, and then improved both models. **Why:** a model that is harder to explain is only worth it if it is clearly better than simple alternatives, and every decision must be made without looking at the final test year. All comparisons use the development period (`18.02.2024 – 31.10.2025`); the test year is left for Section 5.

### Step 1: Multicorrelation matrix, comparing the predictors with each other

- **Why this figure:** many candidates probably measure the same thing (e.g. temperature in five countries). Such duplicates add noise and make the model harder to explain.
- **What we want to analyse:** blocks of strongly related predictors, from which one representative is enough.
- **Method:** Spearman rank correlation ρ (blue = rise together, red = opposite; |ρ| ≥ 0.7 labelled). We use ranks because they are not distorted by single extreme prices and also capture curved relationships. Why Spearman and not Pearson: [02_data_preparation.ipynb](notebooks/02_data_preparation.ipynb), Section 7.4.

![Multicorrelation matrix of the 46 candidates and the two targets](figures/data_preparation/03_multicorrelation.png)

**What we see:**
- **Prices form one large block** (ρ 0.71–0.90): yesterday's Austrian price is almost the Swiss one (0.90).
- **Temperature and radiation are almost identical in all five countries** (ρ 0.93–0.98): one series per quantity is enough.
- **Wind differs by country** (ρ 0.06–0.47): North Sea wind is a different signal from Alpine wind.
- **Gas price and gas-plant cost** are practically the same series (0.98); German and Swiss holidays largely coincide (0.88).
- **Some predictors only hide the season or time of day:** raw reservoir level ↔ month (−0.93), radiation ↔ hour (−0.81).

### Step 2: Relevance for the target

Each candidate is compared with the price and with the price change (Spearman), plus mutual information, which also captures non-monotonic effects such as the hour of the day. Full chart and table: [02_data_preparation.ipynb](notebooks/02_data_preparation.ipynb), Section 4.
- **Price level:** yesterday's and last week's price are the strongest signals (ρ 0.88 and 0.85), followed by the reservoir anomaly (−0.59), the gas-plant cost (+0.57), temperature and radiation (about −0.3).
- **Price change:** weekend (−0.34) and German wind (−0.15).
- **No relationship:** wind in CH, IT and AT, storage hydro, raw reservoir level (|ρ| ≤ 0.06).
- **Not usable:** same-hour neighbouring prices (strongest signal, but unknown at forecast time).

### Step 3: Clusters, keeping one predictor per group

Strongly related candidates (|ρ| ≥ 0.8) are grouped and only the most relevant one per group is kept. Of the 46 candidates, 19 are dropped (redundant or no relationship), 4 are not available at forecast time and 9 weak signals are only tested later in the model. This leaves the following **17 inputs of the base model**:

| # | Predictor | Group | Why it is used |
|---|---|---|---|
| 1 | `CH lag 24h` | price | yesterday's price in the same hour, strongest signal (ρ 0.88) |
| 2 | `CH lag 168h` | price | price one week earlier, weekly pattern (ρ 0.85) |
| 3 | `CH mean 7 days` | price | current price level |
| 4 | `Temperature CH (D+2)` | weather forecast | heating and cooling demand; represents all five countries |
| 5 | `Radiation CH (D+2)` | weather forecast | solar production; represents all five countries |
| 6 | `Wind 100m DE (D+2)` | weather forecast | German wind, strongest wind signal for the price change |
| 7–9 | `Δ` of temperature CH, radiation CH, wind DE | weather forecast | change against the previous day: *more wind than yesterday* lowers the price |
| 10 | `Gas plant marginal cost` | fuels | price level via the merit order (ρ 0.57) |
| 11 | `Reservoir level anomaly` | hydro | less water than usual → higher prices (ρ −0.59) |
| 12–13 | `Hour sin`, `Hour cos` | calendar | daily pattern |
| 14 | `Weekend` | calendar | strongest signal for the price change (ρ −0.34) |
| 15 | `Holiday CH` | calendar | holiday effect |
| 16–17 | `Month sin`, `Month cos` | calendar | seasonal pattern |

The decision for each of the 46 candidates: [02_data_preparation.ipynb](notebooks/02_data_preparation.ipynb), Sections 2.1 and 6.

**Why the 19 candidates are left out.**
- **Why this figure:** to check each exclusion by eye.
- **What we want to analyse:** redundant candidates (blue) against their kept representative: a narrow diagonal means the same information. Candidates without relationship (red) against the price: a shapeless cloud means no signal. Wind per country (bars).

![Candidates left out: redundant to a kept predictor or without relationship to the price](figures/data_preparation/05_dropped_predictors.png)

**What we see:**
- **Price lags:** CH lag 48 h, AT and IT-North lag 24 h lie close to the diagonal with CH lag 24 h (ρ 0.80–0.90); the previous-day mean lies close to the 7-day mean (0.89).
- **Gas price** lies almost on one line with the gas-plant cost (0.98), which is computed from it and also includes CO₂.
- **Temperature and radiation abroad** form narrow bands with the Swiss series (0.96–0.98): a sunny, warm day in Switzerland is one in the neighbouring countries too.
- **Wind:** only German wind relates to the price change (−0.15), French wind weakly (−0.07, tested in the model); CH, IT and AT have little wind power (|ρ| ≤ 0.06).
- **Storage hydro** follows the price instead of driving it (ρ +0.03); the **raw reservoir level** only shows the season (vertical stripes), so its deviation from normal is kept instead.
- **Holidays:** 22 of 28 are shared between Germany and Switzerland.

### Validation strategy: chronological Train / Validation / Test split

Prices depend strongly on the previous days, so a random split would let the model peek into the future. We therefore split strictly by time:

| Split | Period | Purpose |
|---|---|---|
| **Train + Validation (expanding-window CV)** | `18.02.2024 – 31.10.2025` (~20.4 months) | All model decisions. The first 12 months are used for training; the model is then tested on five following 1–2-month folds (Feb–Mar, Apr–May, Jun–Jul, Aug–Sep, Oct 2025), each time trained on everything before. |
| **Test holdout** | `01.11.2025 – 30.10.2026` (12 months) | Final evaluation over one full year (Goal 1). Never used for any decision; evaluated once in `04_evaluation.ipynb`. |

**Trade-off:** keeping a full year for the test leaves only ~8–9 months of validation folds, so validation results vary more between seasons.

### Model choice: XGBoost

We chose **XGBoost** (many small decision trees that correct each other) as the main model and a **purely additive linear regression** as a simple, transparent reference. **Why:** the electricity price reacts in thresholds and combinations (e.g. more demand only gets expensive once gas plants are needed; solar only matters at midday in summer), which trees capture and a straight line cannot. Classical time-series models (SARIMA) do not fit either, because the price level shifts between years, has several seasonalities at once and depends non-linearly on many external drivers. Detailed reasoning: [03_modeling.ipynb](notebooks/03_modeling.ipynb), Section 6.

### Pretest

- **Why this figure:** before tuning anything, we check two design choices on the five validation folds: are the archived weather forecasts worth the effort, and is XGBoost better than linear regression and naive forecasts?
- **What we want to analyse:** Left, how much the error drops with the weather forecast compared with no forecast and with the (unavailable) TSO forecast. Right, all models on the same 17 inputs.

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

**What we see:**
- **The weather forecast pays off:** XGBoost beats the naive previous-day forecast even without it (14.1 % vs 17.1 %); with the three selected weather series it reaches **12.4 %**. All 15 series help only slightly (12.2 %), so we keep three. The TSO forecast (10.3 %) would be better, but is not available in time.
- **XGBoost beats linear regression** by 2.3 percentage points (12.4 % vs 14.7 %) and in every fold. Optimising the absolute error (L1) works better than the squared error (13.0 %), which over-reacts to price spikes.
- **The folds differ strongly:** Apr–May 2025 is the hardest (many solar hours and negative prices: XGBoost 19.1 %), Feb–Mar and Oct 2025 the easiest (7.9 % and 6.7 %).

### Feature & Variable Importance: XGBoost vs. Multiple Linear Regression

- **Why this figure:** to see which predictors drive each model and whether both rely on the same ones.
- **Method:** XGBoost: share of total improvement contributed by each predictor (`total_gain`). Linear regression: how much explained variance is lost when a predictor is removed (drop-one `ΔR²`). Both on the same 17 inputs; only the rankings are comparable.

![Feature importance in XGBoost (total_gain) side-by-side with variable importance in purely additive Multiple Linear Regression (drop-one ΔR²)](figures/modeling/02_variable_importance.png)

**What we see:**
- **Both models rely on the same top three:** yesterday's price (`CH lag 24h`), `Weekend` and last week's price (`CH lag 168h`), followed by Swiss radiation and German wind.
- **Differences:** slow variables (7-day mean, reservoir anomaly, gas-plant cost) matter only in XGBoost, which uses them to tell market phases apart; the linear model gains little from them because they barely change from day to day.
- Details: [03_modeling.ipynb](notebooks/03_modeling.ipynb), Section 3.

### Second run and final model

After the pretest both models were improved step by step on the same validation folds (calendar encoding, loss function, tuning, the 9 "test in model" candidates and additional inputs); a step was kept only if it lowered the validation error. **XGBoost improved from 12.4 % to 10.5 %** (rMAE 0.59), the linear regression from 14.7 % to 12.2 %; XGBoost stays better in every fold. The final XGBoost (58 inputs) is trained on the whole development period and evaluated once on the test year in Section 5. All steps, the figure and the discussion: [03_modeling.ipynb](notebooks/03_modeling.ipynb), Section 4.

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

The model receives raw weather forecasts, not forecasts of solar, wind and load in megawatts, because the grid operators publish those too late for D+2. An intermediate model could convert the weather into production and residual load (the strongest price driver in the EDA). A first version was tested, but it was not better than giving the weather directly to XGBoost and added about 25 minutes of computing time, so we left it out. Idea, benefits and test: [03_modeling.ipynb](notebooks/03_modeling.ipynb), Section 7.

---

# 6. Sustainable Development Goals

> ⚠️ **Deliverable - 17.12.2026:** Describe your results in the light of sustainability.

*The United Nations distinguishes 17 Sustainable Development Goals ([link](https://sdgs.un.org/goals)). Put the results of your project in relation to at least one of these goals. A four-sentence description is sufficient.*

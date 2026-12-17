# Project Report

## Project Details

> 
### Team Members

| Name | Major task |
|--------|------------|
| Aaron Stupf |  Modeling   |
| Sebastian Lischer |  Analysis |



### Project Name

> Intelligent EMS
> 

### Pitch
Dynamic electricity tariffs are coming to Switzerland across most utilities, though they are currently only available in select regions like Zurich via EKZ. Our primary focus is analyzing European market factors to demystify these price swings. Building on this analysis, we forecast the Swiss day-ahead price for the day after tomorrow, so that an electric car or other flexible consumers can plan 48 hours instead of 24 hours ahead and shift their consumption into the cheapest hours. This lowers the household's electricity costs and moves consumption into hours with less fossil electricity, which makes dynamic tariffs, batteries and solar power more attractive.

---

# 1. Business Understanding

## Problem Statement

As Swiss utilities increasingly adopt dynamic 15-minute electricity tariffs, most households remain completely unaware of the underlying European market drivers causing price fluctuations and how to leverage them. Without transparent market analysis and predictive tooling, consumers miss out on significant cost savings and remain hesitant to invest in photovoltaic systems and home batteries.

## Goals

### 1. Explain the price drivers
Identify which factors drive the Swiss day-ahead price (demand, solar and wind, hydropower, neighbouring markets, fuel prices, calendar) and present them so that non-experts can follow. Success: the main drivers are identified in the data analysis and confirmed by the model (variable importance).

### 2. Forecast the price of the second day (D+2)
After the daily auction on day D the prices of the next day (D+1) are known. Our goal is to forecast the hourly prices of the day after (D+2) using only information available by noon on day D. Section 5 describes where the backtest falls short of this timing requirement. The target is a normalized Mean Absolute Error (nMAE = MAE / mean absolute price) under 10% over 12 months. The available holdout covers all four seasons but ends one day short of a full year.

**Why 10%?** A naive forecast ("same hour last week") reaches an nMAE of 14–25% per year (avg. 17.6%), depending on how strongly prices fluctuate ([analysis/06_target_value.py](analysis/06_target_value.py)). Good models reduce this error to 38–68% of the naive one (relative MAE, rMAE; Lago et al., 2021). At average volatility, nMAE < 10% therefore corresponds to rMAE ≈ 0.57. We report the rMAE alongside the nMAE so that results stay comparable between calm and volatile periods.

### 3. Less fossil electricity and lower costs by shifting consumption (sustainability)
By the end of the semester we test whether, over the 364-day holdout, a household which shifts **5 kWh of flexible consumption per day** (e.g. charging an electric car, heating water with a heat pump or charging a battery) into the 4 hours our D+2 forecast marks as cheapest
- **(a)** draws this electricity at times with at least **5 percentage points less fossil generation** (coal, gas, oil) in the coupled region CH, DE, FR, IT and AT than on average, and
- **(b)** pays at least **25 % less** for this energy than at the day's average price.

5 kWh per day is realistic for a household with an electric car (a commuter needs about 6–7 kWh per day) or a home battery; without them, dishwasher, washing machine and water heater together reach only about 4 kWh per day.

This way the forecast helps the climate and the household's budget at the same time: saving money is the incentive that makes households actually shift their consumption. The savings also make dynamic tariffs, home batteries and solar panels more lucrative: a household that can use cheap hours earns its investment back faster, which can motivate more people to install PV and expand renewable generation.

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

**What we did:** We built an hourly table from 2024 with 46 candidate predictors and the target. We distinguish inputs assumed available at forecast time from those used only for comparison. **Why:** the EDA sources explain the price only in hindsight; a real forecast needs inputs that exist on the day it is issued.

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

The backtest assumes the **D+1** prices are available after the auction around noon on day **D**. We forecast **D+2** using price lags of at least 24 hours, measured generation lagged by 72 hours, daily gas and CO₂ prices for D and reservoir levels at least seven days old. Section 5 explains two limits of this timing assumption.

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

We grouped potential price drivers identified from the EDA and market structure by their role and assumed availability:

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

**What we did:** We screened 46 candidates, then compared XGBoost with linear regression and naive forecasts, examined variable importance and improved both models. **Why:** a model that is harder to explain is only worth it if it clearly outperforms simpler alternatives. The initial screening used the full candidate table. Model fitting, validation and tuning used only the development period (`18.02.2024 – 31.10.2025`).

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
| **Train + Validation (expanding-window CV)** | `18.02.2024 – 31.10.2025` (~20.4 months) | Model comparison, tuning and selection of additional inputs on five folds (Feb–Mar, Apr–May, Jun–Jul, Aug–Sep, Oct 2025), each time training on all earlier development data. |
| **Test holdout** | `01.11.2025 – 30.10.2026` (364 days, 8,736 hours) | Final evaluation in `04_evaluation.ipynb` (Goal 2). Excluded from fitting and tuning, but included in the initial predictor screening. |

**Trade-off:** reserving nearly a year for the test leaves only ~8–9 months of validation folds, so validation results vary more between seasons.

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

- Notebook to run the evaluation: [04_evaluation.ipynb](notebooks/04_evaluation.ipynb)
- Reusable, modular code is outsourced to separate `.py` files: [src/evaluation.py](src/evaluation.py)
- All visualizations can be found in `figures/eval`.

**What we did:** We compared the final XGBoost with linear regression and two naive forecasts on the test period (01.11.2025 – 30.10.2026), then checked each project goal against its success criterion. **Why:** testing on dates after the training period shows how well the fitted model performed as market conditions changed.

## Results

**Results against the three goals:** “test year” below refers to the 364 days available. Savings quoted per year are approximate: we use the observed totals without extrapolating missing days.

| Goal | Success criterion | Result | Status |
|---|---|---|---|
| **1 Explain the price drivers** | main drivers identified in the data and confirmed by the model | six drivers identified in the data and confirmed by the model | reached |
| **2 Forecast the second day (D+2)** | nMAE < 10 % over 12 months (rMAE ≈ 0.57) | **nMAE 9.94 %**, rMAE 0.55 | error target met over 364 days |
| **3 Less fossil electricity and lower costs** | shifting 5 kWh/day into the 4 cheapest forecast hours: (a) fossil share ≥ 5 pp below average, (b) energy cost ≥ 25 % lower | (a) **−7.6 pp** (15.3 % vs 22.8 %), (b) **−36 %**, 83 EUR/year; the D+2 forecast itself adds value for an electric car (+20 EUR/year, −2.9 pp) | reached |

### Goal 1: Explain the price drivers

Goal 1 is confirmed because two independent views lead to the same drivers: the data analysis (Sections 2 and 3) found them by looking at the data, and the model (variable importance, Section 4) learned them on its own when forecasting. In plain words, the Swiss price is explained like this:
- **Sun and wind make electricity cheap.** At midday in summer the solar surplus pushes the price down to 28 EUR/MWh at 14:00, compared with 114 EUR/MWh at 20:00. What matters is the *residual load* (demand minus solar and wind), the strongest Swiss price signal. In the model, Swiss solar radiation and the change in German wind are among the five most important inputs.
- **Yesterday and last week are the best starting point.** The price closely resembles the same hour one day and one week earlier, and it drops at the weekend. These three inputs are the most important ones in both models.
- **The neighbours and the fuels set the level.** Switzerland exports in summer and imports in winter, so it largely takes over the price of its neighbours (yesterday's Austrian price almost equals the Swiss one). When the reservoirs hold less water than usual or gas is expensive, the whole price level rises; the model uses these slow signals to tell market phases apart.

### Goal 2: Forecast the second day (D+2)

- **Why this figure:** Goal 2 is defined over the whole test year, but the EDA showed that difficulty changes strongly with the season.
- **What we want to analyse:** Left, does the model stay below 10 % and how far is it ahead of the alternatives? Right, in which months is the target missed?

![Test results: nMAE over the test year with 95 % interval, and nMAE per month](figures/eval/01_test_results.png)

| Forecast | nMAE (test year) | rMAE |
|---|---|---|
| **XGBoost (final)** | **9.94 %** (95 % interval 8.8–11.3 %) | **0.55** |
| Linear regression | 10.7 % | 0.60 |
| Naive: previous day | 14.4 % | 0.80 |
| Naive: previous week | 18.0 % | 1.00 |

- **What we see:** XGBoost reaches the 10 % target, but only just. The test year had normal volatility (naive previous-week 18.0 %, long-term average 17.6 %), so the result is not due to a calm year. Winter months are easy (4.7–8.9 % per month), spring and summer are hard (10.4–20.1 %, worst in April 2026), but there the lead over the naive forecast is largest.

**How certain is a single forecast?** The bootstrap interval above (8.8–11.3 %) describes the uncertainty of the yearly score, not of a single forecast. We therefore also put an **80 % prediction interval** around every hourly forecast, built from the errors on the validation folds and scaled with the price volatility of the last 7 days. It is about **20 EUR/MWh** wide in winter and **40–55 EUR/MWh** from April to October, widest at midday. On the test year **74 %** of the actual prices lie inside, so the interval is somewhat too narrow, most clearly at the end of the test year (October 2026: 48 %) and on holidays. Details and the interval in the example weeks: [04_evaluation.ipynb](notebooks/04_evaluation.ipynb), Section 3.

**Conclusion:** The model forecasts the price of the day after tomorrow about a third more accurately than the best naive forecast and meets the target over the year. It gets the daily shape and the timing of cheap hours right, but underestimates the depth of extreme negative prices around midday and after holidays, and it loses accuracy towards the end of the test year because it is never retrained. Further analyses (best and worst week, prediction intervals, error by hour of the day, bootstrap interval): [04_evaluation.ipynb](notebooks/04_evaluation.ipynb), Sections 2–4.

#### Is the extra complexity of XGBoost worth it? (Occam's razor)

On the test year the linear regression comes surprisingly close: **10.7 %** against **9.94 %**, a difference of only 0.8 percentage points (about 7 % less error). In validation the gap was still 1.7 percentage points (12.2 % vs 10.5 %). Occam's razor says that when two models explain the data almost equally well, the simpler one should be preferred. So does XGBoost justify its complexity?

- **Why the linear model is so close:** most of the forecast comes from inputs that act almost linearly: yesterday's price, last week's price and the weekend (the three most important inputs in both models, Section 4). Because we forecast the *change* against the previous day and not the price level, a large part of the problem is already linear. The non-linear effects that XGBoost captures (thresholds when gas plants set the price, solar only at midday in summer) matter only in some hours.
- **The gap is small but real:** a paired bootstrap over the test weeks gives a gap of **0.26–1.31 percentage points** (95 % interval); XGBoost is better in 99.9 % of the resamples and in every month from November to August. Only in September and October 2026, when the model has aged, the linear regression is better. Only XGBoost reaches the 10 % target of Goal 2.
- **What it is worth in practice:** for ranking the hours of a day both models are equally good (both realise 95.6 % of the possible spread in the battery test). Where two days have to be compared, the electric car under Goal 3 below, the linear regression reaches about three quarters of the extra saving of XGBoost (15 instead of 20 EUR per year); the difference is about 6 EUR per year.
- **Costs of the complexity:** XGBoost needs tuning, is harder to explain to non-experts, and its predictions cannot be read off as coefficients. The linear model even uses more inputs here (65 against 58), but each one has a single coefficient, so it is faster, more transparent and easier to maintain.

**Conclusion:** the choice depends on the application. For an app that only tells a household *when* to run a device, Occam's razor favours the linear regression: it is equally good there and much easier to explain. Where the *level* of the price matters, e.g. comparing the prices of two days or reacting to price spikes, XGBoost is measurably better, but the practical gain is small. We keep XGBoost as the final model because only it meets the target of Goal 2, but the linear regression is a valid, simpler alternative. Details: [04_evaluation.ipynb](notebooks/04_evaluation.ipynb), Sections 2 and 7.

### Goal 3: Less fossil electricity and lower costs by shifting consumption

Electricity is not equally clean at every hour. When the sun shines or the wind blows, there is plenty of renewable electricity and the price falls; in the evening or when there is no wind, gas and coal plants have to step in and the price rises. **Cheap electricity is therefore mostly clean electricity.** We first check the success criterion and then ask which devices of a household actually need the D+2 forecast.

#### Success criterion: 5 kWh per day in the cheapest hours

- **Why this figure:** it shows whether a household that plans by price helps the climate and its own budget at the same time.
- **What we want to analyse:** a household shifts 5 kWh per day into the 4 cheapest forecast hours of the day. Left, the fossil share of the generation in CH, DE, FR, IT and AT in these hours; right, the saving per month.

![Fossil share in the cheapest and most expensive forecast hours over the test year, and the monthly saving of a household shifting 5 kWh per day](figures/eval/05_goal3_fossil_and_saving.png)

- **What we see:**
  - **(a) Less fossil electricity:** **15.3 %** in the 4 cheapest forecast hours against **22.8 %** on average (−7.6 pp, target −5 pp).
  - **(b) Lower costs:** **151 instead of 234 EUR** for 1,820 kWh (5 kWh/day for 364 days), i.e. **−36 %** or **83 EUR** over the test period (target −25 %). Most is saved from March to September, little in winter.
  - **But:** for shifting *within* one day a household does not need our forecast: the actual prices of the day are published at 12:00 the day before. The criterion shows the value of planning by price, not yet the value of the D+2 forecast.

#### Which devices need the D+2 forecast?

Only devices that can move energy **between days** can gain from knowing D+2. We therefore plan a typical household (assumptions in [04_evaluation.ipynb](notebooks/04_evaluation.ipynb), Section 7):

| Device | Energy | Can be shifted | Saving per year with the published D+1 prices | Extra with the D+2 forecast |
|---|---|---|---|---|
| Dishwasher + washing machine | 1.5 kWh/day | within the day | 29 EUR (−41 %) | – |
| Heat pump water heater | 2.5 kWh/day | within the day | 43 EUR (−37 %) | – |
| **Electric car** (commuter, 11 kW wallbox) | 6.6 kWh/day | **across days** | 88 EUR (−24 %, against charging on arrival) | **+20 EUR**, −2.9 pp fossil |
| **Home battery** (10 kWh, 5 kW, no feed-in) | covers ~72 % of the other consumption | across days | **150 EUR** (−39 %) | +2 EUR |
| Space heating (heat pump, winter) | 20–40 kWh/day | only a few hours | not modelled | – |
| **Household total** | | | **310 EUR** | **+22 EUR → about 330 EUR per year (−35 %)** |

The appliances use all 364 days. The car and home battery use 362 days because each rolling plan needs prices through D+2. The household total combines these slightly different periods.

- **Why this figure:** the car and the battery are the only devices for which the D+2 forecast can add something that the published prices cannot.
- **What we want to analyse:** how much cheaper and cleaner do they get when their plan includes D+2?

![Electric car and home battery planned with the published D+1 prices only, with the D+2 forecast, with the linear regression, with a naive D+2 forecast and with perfect foresight](figures/eval/07_household_two_days.png)

- **What we see:**
  - **Devices that run every day do not need the forecast:** they save 37–41 % with the published prices alone.
  - **The electric car gains from the second day:** with the D+2 forecast it pays **257 instead of 277 EUR** per year and charges at a fossil share of **20.0 instead of 22.9 %**. It has a large battery and is away at midday, so it profits from waiting for a cheaper night or a sunny weekend. Our forecast reaches the result of perfect foresight (258 EUR). A stronger wallbox saves more: with 3.7 kW the extra saving is only 13 EUR, with 22 kW 21 EUR.
  - **The home battery saves 150 EUR per year, but not thanks to D+2:** it charges in the cheapest hours and covers the household's consumption in the expensive ones. With 10 kWh it is full within two hours and finds enough spread within every day, so the D+2 forecast adds only about 2 EUR.

**Conclusion:** A household with an electric car, a home battery, a heat pump water heater, a dishwasher and a washing machine saves about **330 EUR per year (−35 %)** on the energy price by planning them by price; the battery and the car contribute the most. These savings make flexible devices, home batteries and PV more lucrative and can therefore motivate more households to invest in them. Whoever plans their consumption by price saves money and fossil electricity at the same time, because clean energy from sun and wind is exactly the cheap energy: about a third less electricity from coal, gas and oil and about a third lower cost in the shifted hours. Most of this needs only the published prices of the next day. The D+2 forecast adds value where a device can wait more than a day, above all the **electric car** (about 20 EUR per year and 3 pp less fossil electricity); for the battery and for devices that run every day, the second day brings (almost) nothing. Details per month and per device: [04_evaluation.ipynb](notebooks/04_evaluation.ipynb), Sections 6 and 7.

## Interpretation

### Could we solve the problem?

Yes, with limits. The problem was that households do not understand why dynamic prices change and cannot plan far enough ahead to profit from them.
- **Understanding (Goal 1):** the price drivers are identified and explained in plain terms: sun and wind make electricity cheap at midday, demand and gas plants make it expensive in the evening, and the neighbouring markets and the water in the reservoirs set the general level.
- **Planning (Goal 2):** in the historical backtest, the model cuts the error of the best naive forecast by about a third (14.4 % → 9.9 %). A live system would need to verify that all inputs are available when it issues the D+2 forecast.
- **Benefit (Goal 3):** a household that plans by price saves money and uses less fossil electricity at the same time; the saving is the incentive to actually shift consumption. Most of this needs only the published prices of the next day; the D+2 forecast adds value for devices that can wait more than a day, above all the electric car.

### Practical applicability

The forecast is most reliable in winter and in normal weeks. It is weakest where the price moves most: at the deep negative prices around midday in spring and summer, and after holidays. For shifting consumption, however, the *timing* of the cheap hours matters more than their exact depth, and the model gets the timing right (Goal 3). The longer horizon pays off for devices with large storage that can wait for a cheaper day, such as an electric car; a small home battery or devices that run every day gain nothing from it.

### Is the solution generalizable?

Partly. The result holds for one test year of average volatility; the interval (8.8–11.3 %) shows that another year could just as well lie slightly above 10 %. Because the market keeps changing (more solar, rising price level), the model must be retrained regularly; the loss of accuracy in autumn 2026 shows this. The approach itself (archived weather forecasts, price change instead of price level, strictly chronological validation) can be transferred to other bidding zones with similar data.

Details and all numbers: [04_evaluation.ipynb](notebooks/04_evaluation.ipynb).

## Limitations

- **Predictor screening:** the correlations and mutual information in Notebook 02 included test-period prices. They may have influenced the initial shortlist, so the reported error could be optimistic even though fitting and tuning used only earlier data. A fully independent check would require a new period unseen during screening.
- **Forecast timing:** on 25 October 2026, the 25-hour clock-change day in Zurich, the 24-hour lag for 23:00 uses 00:00 on the same delivery day. That price was not yet known on D. We also did not verify whether the daily gas and CO₂ values for D were published by noon. The 9.94 % nMAE is a backtest result, not verified real-time performance.
- **One test year only:** the 10 % target is met with the realised year, but not with statistical certainty (interval 8.8–11.3 %).
- **No retraining:** the model is trained once on data up to October 2025; in operation it would have to be updated regularly.
- **Extreme negative prices and holidays:** the depth of the dips is underestimated or carried over from the previous day.
- **Goal 3 is a simplified household:** the fossil share uses the measured generation of five countries, not the electricity a Swiss household actually consumes, and is not a proven CO₂ saving. The saving covers only the energy price (no grid fees or taxes). The devices of the household are typical assumptions (energy per day, driving profile, battery size); the battery covers a simple household load profile without feed-in and is charged from the grid only (no PV), and space heating is not modelled. In winter the effect is small, and much of it comes from the price signal itself rather than from the forecast quality.
- **Weather instead of production forecasts:** the grid operators publish their solar, wind and load forecasts in MW too late for D+2, so the model only receives raw weather forecasts. An intermediate model that converts the weather into production and residual load was tested, but it was not better and added about 25 minutes of computing time ([03_modeling.ipynb](notebooks/03_modeling.ipynb), Section 7).
- **Forecast not yet in use:** the savings and the planning of the car and the battery are a backtest over the test year; there is no tool yet that delivers the forecast to households every day (see Next Steps).

## Next Steps

### Savings calculator and energy management system for households

The household analysis under Goal 3 uses fixed, typical devices. A household, however, wants to know: *how much can I save with my devices, and when should I run them?* A logical next project is a tool that answers this and, in a second step, controls the devices itself.
- **Input:** the household's flexible devices (e.g. electric car, home battery, heat pump water heater, dishwasher, washing machine), how much energy each needs, how many hours it has to run and, for the car, when it is at home.
- **Output:** for today, tomorrow and the day after tomorrow, the cheapest hours per device, plus an estimate of the yearly saving and of how much less fossil electricity is used. Devices that run every day are planned with the published prices; the D+2 forecast is used for devices that can wait, such as the car.
- **Energy management system (EMS):** the same planning (model predictive control, as in [04_evaluation.ipynb](notebooks/04_evaluation.ipynb), Section 7) could switch the wallbox, the battery or the water heater automatically. It should also include what our backtest leaves out: PV production, the real household load, the real tariff (grid fees, feed-in tariff) and charging losses.
- **Basis:** our results give a first estimate: about 330 EUR per year for a typical household with car and battery, and as a rule of thumb about 17–19 EUR per year for every kWh per day that is moved into the cheapest hours.
- **Prerequisites:** a daily forecast run (data download, model, output for the tool) and regular retraining of the model, because its accuracy decreases after about a year (Section 5, Goal 2).

### Preparing for global crises

Our model is trained on the calm period since 2024. In a crisis like 2021–2023 (gas shortage, prices up to 872 EUR/MWh) it would fail, because it has never seen such prices and does not know their causes.
- **Early warning from news:** crises rarely start without warning. News and industry newsletters report gas supply cuts, outages of large power plants (e.g. French nuclear plants), low reservoir levels or political decisions days to weeks before the price reacts. Their content could be turned into a simple crisis signal (e.g. counting key terms or classifying headlines with a language model) and used as an additional input or to switch to a model trained on the crisis years.
- **Informing households:** when the signal rises, a newsletter or push message could tell households to prepare: charge the car and the battery while prices are still low, move flexible consumption forward, or check whether a fixed tariff is the safer choice for the coming months.
- **How to measure success:** a backtest on 2021–2023: how many days before the big price jumps would the signal have warned, and how much would a household that reacted have saved?

### Using the forecast uncertainty for safer planning

The 80 % prediction interval (Section 5, Goal 2) shows how certain each forecast is, but it is not yet used in the planning and is somewhat too narrow (74 % coverage).
- **What:** calibrate the interval better (e.g. with quantile regression, which XGBoost supports, or by widening it after holidays and when the model has aged) and use it in the planning of the car and the battery.
- **Why:** an EMS could then decide more safely: the electric car would only wait for D+2 if D+2 is cheaper even in the pessimistic case, and the household could be told how reliable tomorrow's recommendation is.

---

# 6. Sustainable Development Goals

Our project contributes mainly to three of the 17 UN Sustainable Development Goals ([link](https://sdgs.un.org/goals)):

- **SDG 7 – Affordable and Clean Energy (targets 7.1 and 7.2):** solar and wind can only replace fossil plants if consumption follows their weather-dependent production. Our forecast and the household analysis show that cheap hours are mostly clean hours: a typical household with an electric car and a home battery saves about **330 EUR per year (−35 %)** on the energy price by planning by price, which keeps electricity affordable (7.1). These savings make dynamic tariffs, batteries and solar panels more lucrative, so more households are motivated to install PV, which increases the share of renewable energy (7.2).
- **SDG 13 – Climate Action:** consumption shifted into the cheapest forecast hours meets a fossil share of **15.3 % instead of 22.8 %** in the coupled region CH, DE, FR, IT and AT (−7.6 percentage points); an electric car planned with the D+2 forecast charges at 20.0 % instead of 25.4 % when charging on arrival. Less electricity from coal, gas and oil is needed in these hours.
- **SDG 12 – Responsible Consumption (target 12.8):** by explaining in plain terms why prices change (sun, wind, demand, neighbouring markets, gas), the project makes households aware of how their own consumption affects cost and emissions.

**Limitation:** the lower fossil share is measured on the generation of five countries and is not a proven CO₂ reduction, and the effect is small in winter, when heating dominates and can hardly be shifted.

"""Evaluation of the final D+2 model on the test holdout (used by notebooks/04_evaluation.ipynb).

The final XGBoost and the configuration of the second run are read from data/processed/model_d2/
(written by 03_modeling.ipynb). The holdout 01.11.2025 – 30.10.2026 was excluded from fitting
and tuning, but was included in the exploratory predictor screening in 02_data_preparation.ipynb.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import linprog
from xgboost import XGBRegressor

import data_modeling as dm
import data_preparation as dp

HOLDOUT_END = dm.local("2026-10-31")         # exclusive: the holdout ends on 30.10.2026
TARGET_NMAE = 10.0                           # Goal 2: nMAE below 10 %
TARGET_RMAE = 0.57                           # Goal 2 at average volatility (README, Section 1)


def model_table(candidates: pd.DataFrame) -> pd.DataFrame:
    """All model columns from 18.02.2024 to the end of the holdout (same columns as in 03_modeling).

    Mirrors dm.development_table without the TSO forecasts (comparison only, not needed here).
    """
    forecasts = candidates[dm.WX_ALL]
    delta = (forecasts - forecasts.shift(24)).add_prefix("Δ ")
    t = candidates.index.tz_convert(dp.TZ)
    calendar = pd.DataFrame({"Hour": t.hour, "Weekday": t.day_of_week, "Month": t.month}, index=candidates.index)
    dummies = pd.get_dummies(calendar["Weekday"], prefix="Weekday", drop_first=True, dtype=float)
    others = [c for c in dict.fromkeys(dm.BASE + dm.TEST_CANDIDATES + [dp.TARGET]) if c not in forecasts]
    data = candidates[others].join(forecasts).join(delta).join(calendar).join(dummies)
    data = data.join(dm.extra_features(candidates))
    data = data.loc[dm.DATA_START:].dropna()
    return data[data.index < HOLDOUT_END]


def split(data: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Development period and test holdout."""
    return data[data.index < dm.HOLDOUT_START], data[data.index >= dm.HOLDOUT_START]


def load_final() -> tuple[XGBRegressor, dict]:
    """The final XGBoost (trained on the development period) and its configuration."""
    config = json.loads((dm.MODEL_DIR / "config.json").read_text(encoding="utf-8"))
    model = XGBRegressor()
    model.load_model(dm.MODEL_DIR / "xgboost.json")
    return model, config


def forecast(model, cols: list[str], test: pd.DataFrame) -> pd.Series:
    """Price forecast = CH lag 24h + predicted change."""
    return pd.Series(test["CH lag 24h"].to_numpy() + model.predict(test[cols]), index=test.index)


def scores(pred: pd.Series, test: pd.DataFrame) -> dict:
    """nMAE over all hours (as in Goal 2), rMAE, MAE and the spread of the daily nMAE."""
    y = test[dp.TARGET]
    daily = 100 * np.abs(pred - y).tz_convert(dp.TZ).resample("D").mean() / y.abs().mean()
    return {"nMAE [%]": dm.nmae(pred, y), "rMAE": dm.rmae(pred, y, test["CH lag 168h"]),
            "MAE [EUR/MWh]": float(np.abs(pred - y).mean()), "Daily nMAE SD [%]": float(daily.std())}


def bootstrap(pred: pd.Series, test: pd.DataFrame, n: int = 2000, seed: int = 0) -> dict:
    """95 % interval of nMAE and rMAE from a block bootstrap over calendar weeks.

    Whole weeks are resampled with replacement so that the strong correlation of errors within a
    week is kept. Also returns the share of resamples with nMAE below the 10 % target.
    """
    y = test[dp.TARGET]
    week = y.index.tz_convert(dp.TZ).tz_localize(None).to_period("W")
    parts = pd.DataFrame({"err": np.abs(pred - y), "abs_y": y.abs(),
                          "err_naive": np.abs(test["CH lag 168h"] - y)}).groupby(week).sum()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(parts), size=(n, len(parts)))
    s = parts.to_numpy()[idx].sum(axis=1)
    n_mae, r_mae = 100 * s[:, 0] / s[:, 1], s[:, 0] / s[:, 2]
    return {"nMAE low": float(np.percentile(n_mae, 2.5)), "nMAE high": float(np.percentile(n_mae, 97.5)),
            "rMAE low": float(np.percentile(r_mae, 2.5)), "rMAE high": float(np.percentile(r_mae, 97.5)),
            "share nMAE < 10 %": float(np.mean(n_mae < TARGET_NMAE))}


def bootstrap_difference(pred_a: pd.Series, pred_b: pd.Series, test: pd.DataFrame, n: int = 2000,
                         seed: int = 0) -> dict:
    """Difference nMAE(b) − nMAE(a) in percentage points with a 95 % interval (paired week bootstrap).

    Both forecasts are resampled with the same weeks, so the interval shows whether b is really worse
    than a or whether the gap could come from the choice of weeks.
    """
    y = test[dp.TARGET]
    week = y.index.tz_convert(dp.TZ).tz_localize(None).to_period("W")
    parts = pd.DataFrame({"a": np.abs(pred_a - y), "b": np.abs(pred_b - y), "abs_y": y.abs()}).groupby(week).sum()
    rng = np.random.default_rng(seed)
    s = parts.to_numpy()[rng.integers(0, len(parts), size=(n, len(parts)))].sum(axis=1)
    diff = 100 * (s[:, 1] - s[:, 0]) / s[:, 2]
    full = parts.sum()
    return {"Difference [pp]": float(100 * (full["b"] - full["a"]) / full["abs_y"]),
            "low": float(np.percentile(diff, 2.5)), "high": float(np.percentile(diff, 97.5)),
            "share b worse": float(np.mean(diff > 0))}


def by_period(preds: dict[str, pd.Series], test: pd.DataFrame, freq: str = "MS") -> pd.DataFrame:
    """nMAE per calendar period (local time) for each forecast; the denominator is the period's mean |price|."""
    y = test[dp.TARGET]
    period = y.index.tz_convert(dp.TZ).tz_localize(None).to_period(freq[0])
    out = {}
    for name, pred in preds.items():
        err = np.abs(pred - y)
        out[name] = 100 * err.groupby(period).mean() / y.abs().groupby(period).mean()
    return pd.DataFrame(out).rename_axis("Period")


def rmae_by_month(preds: dict[str, pd.Series], test: pd.DataFrame) -> pd.DataFrame:
    """rMAE per calendar month (MAE relative to the naive forecast "same hour one week earlier")."""
    y = test[dp.TARGET]
    month = y.index.tz_convert(dp.TZ).tz_localize(None).to_period("M")
    naive = np.abs(test["CH lag 168h"] - y).groupby(month).mean()
    return pd.DataFrame({name: np.abs(pred - y).groupby(month).mean() / naive
                         for name, pred in preds.items()}).rename_axis("Month")


def schedule_value(pred: pd.Series, test: pd.DataFrame, k: int = 4) -> pd.DataFrame:
    """Value of a forecast for battery scheduling, per local day of the test year.

    A simple battery charges in the k hours the forecast marks as cheapest and discharges in the k
    hours it marks as most expensive. Per day the result holds the realised spread (actual price of
    the chosen expensive hours minus that of the chosen cheap hours), the maximum spread with perfect
    foresight and the share of the truly cheapest k hours that were found.
    """
    y = test[dp.TARGET]
    df = pd.DataFrame({"y": y.to_numpy(), "p": pred.to_numpy(), "day": y.index.tz_convert(dp.TZ).date})
    rows = {}
    for day, g in df.groupby("day"):
        if len(g) < 23:                          # incomplete day at the edge of the test year
            continue
        cheap, dear = g.nsmallest(k, "p"), g.nlargest(k, "p")
        rows[pd.Timestamp(day)] = {
            "Realised spread": dear["y"].mean() - cheap["y"].mean(),
            "Maximum spread": g.nlargest(k, "y")["y"].mean() - g.nsmallest(k, "y")["y"].mean(),
            "Cheapest hours found": len(set(cheap.index) & set(g.nsmallest(k, "y").index)) / k,
        }
    return pd.DataFrame(rows).T


def captured_share(days: pd.DataFrame) -> float:
    """Share (in %) of the maximum possible spread that the forecast realises over all days."""
    return 100 * float(days["Realised spread"].sum() / days["Maximum spread"].sum())


TARGET_FOSSIL_PP = 5.0                       # Goal 3: fossil share in the cheapest hours at least 5 pp below average
REGION = ("ch", "de", "fr", "it", "at")


def fossil_generation(hourly: pd.DataFrame) -> pd.DataFrame:
    """Hourly fossil and total generation (MW) of the coupled region CH, DE, FR, IT, AT (ENTSO-E actuals).

    Total generation sums all production types; trade, load, shares and storage consumption are left
    out. Fossil generation sums lignite, hard coal, oil, coal-derived gas and natural gas.
    """
    skip = ("trading", "load", "residual", "share", "consumption")
    cols = [c for c in hourly if c.startswith(tuple(f"act_{r}_" for r in REGION)) and not any(x in c for x in skip)]
    fossil = [c for c in cols if "fossil" in c]
    return pd.DataFrame({"Fossil": hourly[fossil].sum(axis=1), "Total": hourly[cols].clip(lower=0).sum(axis=1)})


def fossil_share_by_choice(pred: pd.Series, test: pd.DataFrame, gen: pd.DataFrame, k: int = 4) -> dict:
    """Fossil share (in %) of the region's generation in the k cheapest and k most expensive forecast hours.

    Per local day of the test year the k hours with the lowest and highest forecast price are chosen;
    the shares are generation-weighted over all days. Also returns the average over all hours.
    """
    g = gen.reindex(test.index)
    df = g.assign(p=pred.to_numpy(), day=test.index.tz_convert(dp.TZ).date)
    cheap, dear = [], []
    for _, d in df.groupby("day"):
        if len(d) < 23:
            continue
        cheap.append(d.nsmallest(k, "p")[["Fossil", "Total"]].sum())
        dear.append(d.nlargest(k, "p")[["Fossil", "Total"]].sum())
    share = lambda rows: 100 * float(pd.DataFrame(rows)["Fossil"].sum() / pd.DataFrame(rows)["Total"].sum())
    return {"Cheapest 4 hours": share(cheap), "All hours": 100 * float(g["Fossil"].sum() / g["Total"].sum()),
            "Most expensive 4 hours": share(dear)}


SHIFT_KWH = 5.0                              # Goal 3: flexible consumption shifted per day (kWh)
TARGET_SAVING = 25.0                         # Goal 3: energy cost at least 25 % below the daily average price


def shifting_cost(pred: pd.Series, test: pd.DataFrame, kwh: float = SHIFT_KWH, k: int = 4) -> pd.DataFrame:
    """Energy cost (EUR, spot price only) of a household's flexible consumption per local day.

    "Shifted": the daily kWh are spread evenly over the k hours the forecast marks as cheapest.
    "Unshifted": the same kWh at the day's average price (consumption spread over the whole day).
    """
    y = test[dp.TARGET]
    df = pd.DataFrame({"y": y.to_numpy(), "p": pred.to_numpy(), "day": y.index.tz_convert(dp.TZ).date})
    rows = {}
    for day, g in df.groupby("day"):
        if len(g) < 23:
            continue
        rows[pd.Timestamp(day)] = {"Shifted [EUR]": kwh / k * g.nsmallest(k, "p")["y"].sum() / 1000,
                                   "Unshifted [EUR]": kwh * g["y"].mean() / 1000}
    return pd.DataFrame(rows).T


# --- Goal 3 in a household: which devices need the D+2 forecast? -------------------------------------
#
# Devices that can only be shifted within one day can wait for the published D+1 prices; for them the
# shifting is evaluated with `shifting_cost` and `fossil_share_by_choice` using the actual prices.
# An electric car and a home battery can also shift energy between days. They are planned every day at
# 12:00 with a small linear program, once with the known prices up to the end of D+1 only and once with
# the D+2 forecast added to the horizon.


@dataclass(frozen=True)
class Storage:
    """A device that stores energy: an electric car (no feed-in) or a home battery."""

    name: str
    capacity: float                          # kWh, upper limit of the stored energy
    min_energy: float                        # kWh, lower limit
    charge_kw: float                         # maximum charging power
    discharge_kw: float                      # maximum discharging power (0 for the car)
    efficiency: float                        # share of the energy drawn from the grid that is stored
    reference: float                         # kWh the plan must hold again at the end of its horizon


CAR = Storage("Electric car", capacity=82.0, min_energy=0.2 * 82.0, charge_kw=11.0, discharge_kw=0.0,
              efficiency=1.0, reference=0.5 * 82.0)
BATTERY = Storage("Home battery", capacity=10.0, min_energy=1.0, charge_kw=5.0, discharge_kw=5.0,
                  efficiency=0.9, reference=5.0)
CAR_KWH_PER_KM = 0.15                        # 15 kWh/100 km


def car_profile(index: pd.DatetimeIndex) -> pd.DataFrame:
    """Commuter: Mon–Fri away 07:00–18:00 (50 km), Sat/Sun away 09:00–17:00 (30 km).

    `home` marks the hours in which the car can charge; `use` is the energy of the day's trip, taken
    from the car at departure.
    """
    t = index.tz_convert(dp.TZ)
    weekend = t.dayofweek >= 5
    leave, back = np.where(weekend, 9, 7), np.where(weekend, 17, 18)
    use = np.where(t.hour == leave, np.where(weekend, 30, 50) * CAR_KWH_PER_KM, 0.0)
    return pd.DataFrame({"home": ~((t.hour >= leave) & (t.hour < back)), "use": use}, index=index)


def always_home(index: pd.DatetimeIndex) -> pd.DataFrame:
    """Profile of a home battery that may feed into the grid at the spot price: always connected."""
    return pd.DataFrame({"home": True, "use": 0.0}, index=index)


HOUSEHOLD_KWH = 3000.0                       # other consumption per year (lighting, cooking, fridge, electronics)
_WEEKDAY = [0.55, 0.5, 0.45, 0.45, 0.45, 0.5, 0.75, 1.0, 0.9, 0.8, 0.8, 0.85,
            0.95, 0.85, 0.8, 0.8, 0.9, 1.1, 1.45, 1.6, 1.5, 1.3, 1.0, 0.75]
_WEEKEND = [0.6, 0.55, 0.5, 0.45, 0.45, 0.45, 0.5, 0.65, 0.95, 1.1, 1.1, 1.15,
            1.2, 1.0, 0.9, 0.85, 0.95, 1.1, 1.4, 1.55, 1.45, 1.25, 1.0, 0.75]


def household_load(index: pd.DatetimeIndex, kwh_per_year: float = HOUSEHOLD_KWH) -> pd.Series:
    """Simple household load profile (kWh per hour) without the shifted devices.

    Low at night, peaks in the morning and in the evening (later on weekends), about 20 % higher in
    winter than on average and 20 % lower in summer; scaled to `kwh_per_year`.
    """
    t = index.tz_convert(dp.TZ)
    shape = np.where(t.dayofweek >= 5, np.take(_WEEKEND, t.hour), np.take(_WEEKDAY, t.hour))
    season = 1 + 0.2 * np.cos(2 * np.pi * (t.month - 1) / 12)
    load = np.asarray(shape * season, dtype=float)
    return pd.Series(load / load.mean() * kwh_per_year / 8760, index=index)


def self_use_battery(index: pd.DatetimeIndex) -> pd.DataFrame:
    """Profile of a home battery without feed-in: it may only discharge to cover the household's load."""
    return pd.DataFrame({"home": True, "use": 0.0, "discharge_cap": household_load(index).to_numpy()}, index=index)


def _cheapest_schedule(price: np.ndarray, s: Storage, e0: float, home: np.ndarray, use: np.ndarray,
                       cap: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Charge and discharge per hour (kWh) that minimise the energy cost over the horizon (linear program).

    The stored energy stays between min_energy and capacity and ends at least at the reference. The
    battery never discharges at negative prices; `cap` limits the discharge per hour (e.g. to the
    household's own consumption when nothing is fed into the grid).
    """
    n = len(price)
    lower = np.tril(np.ones((n, n)))
    change = np.hstack([s.efficiency * lower, -lower])     # cumulative change of the stored energy
    cum_use = np.cumsum(use)
    a_ub = np.vstack([change, -change, -change[-1:]])
    b_ub = np.concatenate([s.capacity - e0 + cum_use, e0 - s.min_energy - cum_use,
                           [e0 - s.reference - cum_use[-1]]])
    discharge = np.where(home & (price > 0), s.discharge_kw, 0.0)
    if cap is not None:
        discharge = np.minimum(discharge, cap)
    upper = np.concatenate([np.where(home, s.charge_kw, 0.0), discharge])
    res = linprog(np.concatenate([price, -price]) / 1000, A_ub=a_ub, b_ub=b_ub,
                  bounds=list(zip(np.zeros(2 * n), upper)), method="highs")
    if res.status != 0:                                    # not feasible: charge as much as possible
        return upper[:n], np.zeros(n)
    return res.x[:n], res.x[n:]


def plan_storage(test: pd.DataFrame, s: Storage, profile: pd.DataFrame, d2: pd.Series | None = None,
                 perfect: bool = False) -> pd.DataFrame:
    """Rolling plan over the test year: every day D at 12:00 plan ahead, carry out the next 24 hours.

    At 12:00 on day D the prices until the end of D+1 are known. Without `d2` the plan ends there (24 h
    planning horizon). With `d2` it also covers D+2, priced with this forecast; `perfect=True` uses the
    actual D+2 prices instead (upper bound). The first 24 hours are carried out, then the plan is
    renewed with the next day's published prices. Only days whose D+2 lies inside the test year are used.
    """
    y = test[dp.TARGET]
    t = y.index.tz_convert(dp.TZ)
    two_days = d2 is not None or perfect
    rows, e = [], s.reference
    for d in pd.DatetimeIndex(sorted(set(t.normalize()))):
        if d + pd.Timedelta(days=3) > t.max() + pd.Timedelta(hours=1):
            break
        m = (t >= d + pd.Timedelta(hours=12)) & (t < d + pd.Timedelta(days=3 if two_days else 2))
        price = y[m].to_numpy().copy()
        if d2 is not None and not perfect:
            later = t[m] >= d + pd.Timedelta(days=2)
            price[later] = d2[m].to_numpy()[later]
        cap = profile["discharge_cap"][m].to_numpy() if "discharge_cap" in profile else None
        charge, discharge = _cheapest_schedule(price, s, e, profile["home"][m].to_numpy(),
                                               profile["use"][m].to_numpy(), cap)
        k = int((t[m] < d + pd.Timedelta(days=1, hours=12)).sum())
        rows.append(pd.DataFrame({"Charge": charge[:k], "Discharge": discharge[:k]}, index=y.index[m][:k]))
        e += s.efficiency * charge[:k].sum() - discharge[:k].sum() - profile["use"][m].to_numpy()[:k].sum()
    return pd.concat(rows)


def charge_on_arrival(test: pd.DataFrame, s: Storage, profile: pd.DataFrame) -> pd.DataFrame:
    """Car without planning: charges at full power as soon as it is home, back up to the reference."""
    e, out = s.reference, []
    for home, use in zip(profile["home"], profile["use"]):
        e -= use
        charge = min(s.charge_kw, max(0.0, s.reference - e)) if home else 0.0
        e += charge
        out.append(charge)
    return pd.DataFrame({"Charge": out, "Discharge": 0.0}, index=test.index)


def storage_result(plan: pd.DataFrame, test: pd.DataFrame, gen: pd.DataFrame) -> dict:
    """Energy drawn and fed in, net cost (EUR, spot price only) and fossil shares of a plan."""
    price = test[dp.TARGET].reindex(plan.index)
    g = gen.reindex(plan.index)
    share = g["Fossil"] / g["Total"]
    weighted = lambda kwh: 100 * float((kwh * share).sum() / kwh.sum()) if kwh.sum() > 0 else np.nan
    return {"Drawn [kWh]": float(plan["Charge"].sum()), "Fed in [kWh]": float(plan["Discharge"].sum()),
            "Net cost [EUR]": float(((plan["Charge"] - plan["Discharge"]) * price).sum() / 1000),
            "Average price paid [EUR/MWh]": float((plan["Charge"] * price).sum() / plan["Charge"].sum()),
            "Fossil share when charging [%]": weighted(plan["Charge"]),
            "Fossil share when feeding in [%]": weighted(plan["Discharge"])}


# --- Uncertainty of individual forecasts -------------------------------------------------------------
#
# The bootstrap above describes how certain the yearly nMAE is. For a single forecast we build an
# empirical prediction interval from the errors of the final model settings on the validation folds
# (development period, never the test year). The errors are divided by the recent price volatility, so
# that the interval widens in volatile weeks and narrows in calm ones.

INTERVAL = (0.1, 0.9)                        # 80 % prediction interval


def season(index: pd.DatetimeIndex) -> np.ndarray:
    """'Summer' for April–September, 'Winter' for October–March (local time)."""
    return np.where(index.tz_convert(dp.TZ).month.isin([4, 5, 6, 7, 8, 9]), "Summer", "Winter")


def price_scale(price: pd.Series) -> pd.Series:
    """Recent volatility: mean absolute day-to-day price change over the last 7 days.

    The fixed 24-hour lag normally ends on D+1, except in the final hour of a 25-hour target day.
    """
    change = (price - price.shift(24)).abs()
    return change.rolling(168, min_periods=100).mean().shift(24)


def validation_errors(config: dict, dev: pd.DataFrame) -> pd.Series:
    """Errors (actual − forecast) of the final XGBoost settings on the five validation folds."""
    make = lambda: XGBRegressor(**{k: v for k, v in config["params"].items() if v is not None})
    preds = dm.cv_predict(make, config["features"], dev)
    return pd.concat([va[dp.TARGET] - p for p, (_, va) in zip(preds, dm.folds(dev))])


def _key(index: pd.DatetimeIndex) -> pd.MultiIndex:
    return pd.MultiIndex.from_arrays([season(index), index.tz_convert(dp.TZ).hour], names=["Season", "Hour"])


def interval_factors(errors: pd.Series, scale: pd.Series, q: tuple[float, float] = INTERVAL) -> pd.DataFrame:
    """Lower and upper quantile of the scaled errors per half-year and hour of the day."""
    e = errors / scale.reindex(errors.index)
    return e.groupby(_key(e.index)).quantile(list(q)).unstack().set_axis(["low", "high"], axis=1)


def prediction_interval(pred: pd.Series, factors: pd.DataFrame, scale: pd.Series) -> pd.DataFrame:
    """Lower and upper bound of the interval around each forecast (EUR/MWh)."""
    f = factors.reindex(_key(pred.index))
    s = scale.reindex(pred.index).to_numpy()
    return pd.DataFrame({"low": pred.to_numpy() + f["low"].to_numpy() * s,
                         "high": pred.to_numpy() + f["high"].to_numpy() * s}, index=pred.index)


def interval_quality(band: pd.DataFrame, test: pd.DataFrame, by=None) -> pd.DataFrame:
    """Coverage (share of actual prices inside the interval) and mean width, overall or per group."""
    y = test[dp.TARGET]
    df = pd.DataFrame({"inside": (y >= band["low"]) & (y <= band["high"]), "width": band["high"] - band["low"]})
    g = df.groupby(by if by is not None else np.zeros(len(df)))
    return pd.DataFrame({"Coverage [%]": 100 * g["inside"].mean(), "Mean width [EUR/MWh]": g["width"].mean()})

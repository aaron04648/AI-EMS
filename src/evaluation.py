"""Evaluation of the final D+2 model on the test holdout (used by notebooks/04_evaluation.ipynb).

The final XGBoost and the configuration of the second run are read from data/processed/model_d2/
(written by 03_modeling.ipynb). The holdout 01.11.2025 – 30.10.2026 was not used for any decision;
it is evaluated here exactly once.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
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

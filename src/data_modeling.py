"""Data modeling for the D+2 Swiss day-ahead price forecast (used by notebooks/03_modeling.ipynb).

The model predicts the change of the price against the previous day (price − CH lag 24h); the
forecast is CH lag 24h + predicted change. All periods are given in local time (Europe/Zurich):

* development period 18.02.2024 – 31.10.2025: training and expanding-window cross-validation
  (initial window 02/2024 – 01/2025, five validation folds of 1–2 months up to 10/2025);
* test holdout 01.11.2025 – 30.10.2026: not touched here, evaluated once in 04_evaluation.ipynb.

The pretest, the variable importance and the second run all use the development period only.
"""
from __future__ import annotations

import json
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression, QuantileRegressor
from sklearn.metrics import r2_score
from xgboost import XGBRegressor

import data_preparation as dp

ROOT = dp.ROOT
MODEL_DIR = ROOT / "data" / "processed" / "model_d2"


def local(date: str) -> pd.Timestamp:
    """Midnight of a local (Europe/Zurich) date as a UTC timestamp."""
    return pd.Timestamp(date, tz=dp.TZ).tz_convert("UTC")


DATA_START = "2024-02-18"           # first day with complete weather forecasts
CUTOFF = "2026-10-30"               # report cutoff
HOLDOUT_START = local("2025-11-01")
FOLDS = [(local(a), local(b)) for a, b in [("2025-02-01", "2025-04-01"), ("2025-04-01", "2025-06-01"),
                                           ("2025-06-01", "2025-08-01"), ("2025-08-01", "2025-10-01"),
                                           ("2025-10-01", "2025-11-01")]]
FOLD_LABELS = ["Feb–Mar 2025", "Apr–May 2025", "Jun–Jul 2025", "Aug–Sep 2025", "Oct 2025"]

# Predictor sets
BASE = [c for c in dp.KEEP if "(D+2)" not in c]                  # 11 kept predictors without weather
WX = [c for c in dp.KEEP if "(D+2)" in c]                        # 3 kept weather forecasts
WX_ALL = dp.GROUPS["Weather CH (D+2)"][:3] + dp.GROUPS["Weather abroad (D+2)"]
CYCLIC = ["Hour sin", "Hour cos", "Month sin", "Month cos"]
CALENDAR = ["Hour", "Weekday", "Month"]
WEEKDAY_DUMMIES = [f"Weekday_{d}" for d in range(1, 7)]


def with_delta(cols: list[str]) -> list[str]:
    """Columns plus their 24 h changes (Δ)."""
    return cols + [f"Δ {c}" for c in cols]


FEATURES = BASE + with_delta(WX)                                 # 17 inputs of the base model
TEST_CANDIDATES = [c for c in dp.TEST if c != "Wind 100m FR (D+2)"] + ["Wind 100m FR (D+2)"]

# Extra inputs of the second run (step 5); all are known on day D at 12:00
EXTRA_GROUPS = {
    "All weather series (D+2)": with_delta([c for c in WX_ALL if c not in WX]),
    "Day type of D+1 and holidays": ["Holiday CH D+1", "Holiday DE", "Holiday DE D+1", "Day type change"],
    "Price shape of D+1": ["D+1 mean", "D+1 min", "D+1 max", "D+1 std", "lag24 minus D+1 mean",
                           "lag168 minus lag24"],
    "More price lags": ["CH lag 48h", "AT lag 24h", "IT-North lag 24h"],
    "Same day type lag": ["Same day type lag", "Same day type minus lag24"],
}
EXTRA = [c for cols in EXTRA_GROUPS.values() for c in cols]


def load_candidates() -> pd.DataFrame:
    """The table written by 02_data_preparation.ipynb (index UTC)."""
    df = pd.read_csv(dp.DATASET_CSV, index_col=0)
    df.index = pd.to_datetime(df.index, utc=True)
    return df


def extra_features(candidates: pd.DataFrame) -> pd.DataFrame:
    """Calendar and price features of the day before the target day (D+1), known on day D at 12:00.

    D+1 is fully known after the auction on day D, so its daily statistics and its day type may be
    used. "Same day type lag" is the price of the same hour on the most recent day (1–7 days back)
    of the same type (workday vs weekend/Swiss holiday): for a Monday this is the Friday.
    """
    idx = candidates.index
    t = idx.tz_convert(dp.TZ)
    price = candidates[dp.TARGET]
    day = pd.Series(pd.to_datetime(t.date), index=idx)
    daily = price.groupby(day.values).agg(["mean", "min", "max", "std"])
    d1 = daily.reindex((day - pd.Timedelta(days=1)).values)
    weekday = pd.Series(t.day_of_week, index=idx)
    hol_ch, hol_de = candidates["Holiday CH"], candidates["Holiday DE"]
    day_type = ((weekday >= 5) | (hol_ch == 1)).astype(int)
    out = pd.DataFrame({
        "Holiday CH D+1": hol_ch.shift(24), "Holiday DE": hol_de, "Holiday DE D+1": hol_de.shift(24),
        "Day type change": day_type - day_type.shift(24),
        "D+1 mean": d1["mean"].to_numpy(), "D+1 min": d1["min"].to_numpy(),
        "D+1 max": d1["max"].to_numpy(), "D+1 std": d1["std"].to_numpy(),
    }, index=idx)
    out["lag24 minus D+1 mean"] = candidates["CH lag 24h"] - out["D+1 mean"]
    out["lag168 minus lag24"] = candidates["CH lag 168h"] - candidates["CH lag 24h"]
    for c in ["CH lag 48h", "AT lag 24h", "IT-North lag 24h"]:
        out[c] = candidates[c]
    same = pd.Series(np.nan, index=idx)
    for k in range(1, 8):
        mask = same.isna() & (day_type.shift(24 * k) == day_type)
        same[mask] = price.shift(24 * k)[mask]
    out["Same day type lag"] = same
    out["Same day type minus lag24"] = same - candidates["CH lag 24h"]
    return out


def development_table(candidates: pd.DataFrame, hourly: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """One table for the pretest, the variable importance and the second run, ending before the holdout.

    Columns: the 14 kept predictors, all 15 weather forecasts and the TSO forecasts (each with its
    24 h change), the calendar as plain numbers, weekday dummies, the "test in model" candidates and
    the extra features of the day before the target day (see extra_features).
    Returns the table and the names of the TSO columns (comparison only).
    """
    tso = dp.tso_features(hourly)
    tso_cols = [c for c in tso if c.startswith("Residual load")] + ["Solar CH TSO", "Wind DE TSO"]
    forecasts = candidates[WX_ALL].join(tso[tso_cols])
    delta = (forecasts - forecasts.shift(24)).add_prefix("Δ ")
    t = candidates.index.tz_convert(dp.TZ)
    calendar = pd.DataFrame({"Hour": t.hour, "Weekday": t.day_of_week, "Month": t.month}, index=candidates.index)
    dummies = pd.get_dummies(calendar["Weekday"], prefix="Weekday", drop_first=True, dtype=float)
    others = [c for c in dict.fromkeys(BASE + TEST_CANDIDATES + [dp.TARGET]) if c not in forecasts]
    data = candidates[others].join(forecasts).join(delta).join(calendar).join(dummies)
    data = data.join(extra_features(candidates))
    data = data.loc[DATA_START:].dropna()
    return data[data.index < HOLDOUT_START], tso_cols


def delta_target(d: pd.DataFrame) -> pd.Series:
    return d[dp.TARGET] - d["CH lag 24h"]


def nmae(pred: pd.Series, y: pd.Series) -> float:
    """MAE in % of the mean absolute price."""
    return 100 * float(np.abs(pred - y).mean() / y.abs().mean())


def rmae(pred: pd.Series, y: pd.Series, lag168: pd.Series) -> float:
    """MAE relative to the naive forecast "same hour one week earlier" (Lago et al., 2021)."""
    return float(np.abs(pred - y).mean() / np.abs(lag168 - y).mean())


def xgb(**params) -> XGBRegressor:
    """XGBoost with the settings of the pretest (L1 / MAE loss); params override them."""
    base = dict(n_estimators=600, learning_rate=0.03, max_depth=5, min_child_weight=50, reg_lambda=10,
                subsample=0.8, colsample_bytree=0.8, objective="reg:absoluteerror",
                importance_type="total_gain", random_state=0, n_jobs=-1)
    return XGBRegressor(**{**base, **params})


def linear() -> LinearRegression:
    return LinearRegression()


def median_regression() -> QuantileRegressor:
    """Linear regression that minimises the absolute error (median regression)."""
    return QuantileRegressor(quantile=0.5, alpha=0, solver="highs")


def predict(model, cols: list[str], train: pd.DataFrame, test: pd.DataFrame) -> pd.Series:
    """Fit on the price change and return the price forecast (CH lag 24h + predicted change)."""
    model.fit(train[cols], delta_target(train))
    return pd.Series(test["CH lag 24h"].to_numpy() + model.predict(test[cols]), index=test.index)


def folds(d: pd.DataFrame):
    """Expanding window: train on everything before the fold, validate on the fold."""
    for start, end in FOLDS:
        yield d[d.index < start], d[(d.index >= start) & (d.index < end)]


def cv_predict(make, cols: list[str], d: pd.DataFrame) -> list[pd.Series]:
    """Price forecasts for each validation fold, each from a model trained on everything before it."""
    return [predict(make(), cols, tr, va) for tr, va in folds(d)]


def cv_metrics(preds: list[pd.Series], d: pd.DataFrame) -> dict:
    """Mean nMAE and rMAE over the folds, nMAE per fold and the standard deviation of the daily nMAE."""
    n, r, daily = [], [], []
    for pred, (_, va) in zip(preds, folds(d)):
        y = va[dp.TARGET]
        n.append(nmae(pred, y))
        r.append(rmae(pred, y, va["CH lag 168h"]))
        daily.append(100 * np.abs(pred - y).tz_convert(dp.TZ).resample("D").mean() / y.abs().mean())
    return {"nMAE": float(np.mean(n)), "rMAE": float(np.mean(r)), "folds": n,
            "daily_sd": float(pd.concat(daily).std())}


def cv_score(make, cols: list[str], d: pd.DataFrame) -> dict:
    """Cross-validated scores of a model (see cv_metrics)."""
    return cv_metrics(cv_predict(make, cols, d), d)


def naive_cv(d: pd.DataFrame) -> dict:
    """The naive forecast "price as on the previous day" on the same folds."""
    return cv_metrics([va["CH lag 24h"] for _, va in folds(d)], d)


def naive_mean_cv(d: pd.DataFrame) -> dict:
    """The naive forecast "mean price of the training data" on the same folds."""
    return cv_metrics([pd.Series(tr[dp.TARGET].mean(), index=va.index) for tr, va in folds(d)], d)


def tune_xgb(cols: list[str], d: pd.DataFrame, depths=(4, 6, 8), leaves=(20, 50),
             trees=(300, 600, 1000), **fixed) -> pd.DataFrame:
    """Grid over tree depth, minimum leaf size (min_child_weight) and number of trees.

    One model per depth/leaf combination and fold is fitted with the largest number of trees; the
    smaller numbers are evaluated with the first trees of the same model (iteration_range).
    Returns the mean validation nMAE and rMAE per combination, best first.
    """
    rows = []
    for depth, leaf in product(depths, leaves):
        n = {t: [] for t in trees}
        r = {t: [] for t in trees}
        for tr, va in folds(d):
            m = xgb(**{**fixed, "max_depth": depth, "min_child_weight": leaf, "n_estimators": max(trees)})
            m.fit(tr[cols], delta_target(tr))
            for t in trees:
                pred = va["CH lag 24h"].to_numpy() + m.predict(va[cols], iteration_range=(0, t))
                pred = pd.Series(pred, index=va.index)
                n[t].append(nmae(pred, va[dp.TARGET]))
                r[t].append(rmae(pred, va[dp.TARGET], va["CH lag 168h"]))
        rows += [{"max_depth": depth, "min_child_weight": leaf, "n_estimators": t,
                  "nMAE": float(np.mean(n[t])), "rMAE": float(np.mean(r[t]))} for t in trees]
    return pd.DataFrame(rows).sort_values("nMAE").reset_index(drop=True)


def forward_selection(make, cols: list[str], candidates: list[list[str]], d: pd.DataFrame,
                      start: float) -> tuple[list[str], float, pd.DataFrame]:
    """Add each candidate group on its own; keep it only if the mean validation nMAE drops."""
    cols, best, rows = list(cols), start, []
    for group in candidates:
        score = cv_score(make, cols + group, d)["nMAE"]
        kept = score < best
        rows.append({"Candidate": " + ".join(group), "nMAE": score, "Kept": kept})
        if kept:
            cols, best = cols + group, score
    return cols, best, pd.DataFrame(rows)


def importance(train: pd.DataFrame, cols: list[str], xgb_model: XGBRegressor) -> pd.DataFrame:
    """XGBoost total gain (in %) and drop-one ΔR² of the linear regression, with ranks."""
    y = delta_target(train)
    gain = pd.Series(xgb_model.feature_importances_ * 100, index=cols)
    r2_full = r2_score(y, LinearRegression().fit(train[cols], y).predict(train[cols]))
    delta_r2 = pd.Series({c: r2_full - r2_score(y, LinearRegression().fit(train[cols].drop(columns=c), y)
                                                .predict(train[cols].drop(columns=c))) for c in cols})
    out = pd.DataFrame({"XGBoost total gain [%]": gain, "LR ΔR²": delta_r2})
    out["Rank XGBoost"] = out.iloc[:, 0].rank(ascending=False).astype(int)
    out["Rank LR"] = out.iloc[:, 1].rank(ascending=False).astype(int)
    out.attrs["r2_full"] = r2_full
    return out.sort_values("Rank XGBoost")


def feature_group(col: str) -> str:
    """Assign any base, test, or extra input column to a high-level predictor group."""
    if col in ("Same day type lag", "Same day type minus lag24"):
        return "Same-day-type lag"
    if col in ("D+1 mean", "D+1 min", "D+1 max", "D+1 std", "lag24 minus D+1 mean", "lag168 minus lag24"):
        return "Price shape of D+1"
    if "lag" in col or col.startswith("CH mean"):
        return "Price lags (CH & neighbours)"
    if "Wind" in col:
        return "Weather D+2: wind"
    if "Radiation" in col:
        return "Weather D+2: radiation"
    if "Temperature" in col or "Precipitation" in col:
        return "Weather D+2: temp & precip"
    if col in ("Hour", "Weekday", "Month", "Weekend", "Day type change") or col in CYCLIC or col.startswith(("Weekday_", "Holiday")):
        return "Calendar & holidays"
    if "Gas" in col or "CO2" in col:
        return "Fuels (gas & CO2)"
    return "Hydro & nuclear"


def permutation_mae_importance(model, train: pd.DataFrame, cols: list[str], n_repeats: int = 10,
                               seed: int = 0) -> pd.Series:
    """Increase in training MAE [EUR/MWh] when each feature is randomly permuted (matches L1 loss)."""
    y = delta_target(train).to_numpy()
    X = train[cols]
    base_mae = float(np.abs(y - model.predict(X)).mean())
    rng = np.random.default_rng(seed)
    scores = {}
    for col in cols:
        diffs = []
        arr = X[col].to_numpy()
        for _ in range(n_repeats):
            X_perm = X.copy()
            X_perm[col] = rng.permutation(arr)
            diffs.append(float(np.abs(y - model.predict(X_perm)).mean()) - base_mae)
        scores[col] = float(np.mean(diffs))
    return pd.Series(scores, name="Permutation ΔMAE [EUR/MWh]")


def save_model(model: XGBRegressor, cols: list[str], params: dict, scores: dict, path: Path = MODEL_DIR) -> None:
    """Store the final model and its configuration for 04_evaluation.ipynb (not versioned)."""
    path.mkdir(parents=True, exist_ok=True)
    model.save_model(path / "xgboost.json")
    config = {"features": cols, "params": params, "cv": scores,
              "target": "price change against the previous day (price − CH lag 24h)",
              "trained_until": str(HOLDOUT_START), "holdout": f"{HOLDOUT_START} – {CUTOFF}"}
    (path / "config.json").write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")

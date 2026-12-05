"""
Multi-horizon, calibrated forecaster.

For each horizon h (days), from features at day t (momentum, trend, volatility,
volume, BTC context, classic chart patterns and the calendar / halving cycle):

  1. Direction: an ensemble of a gradient-boosted classifier and a regularised
     logistic regression estimates P(close[t+h] > close[t]).
  2. Size: a gradient-boosted median regressor predicts the volatility-scaled
     log return z = log(close[t+h] / close[t]) / (vol_t * sqrt(h)).
  3. Calibration: crypto returns are mostly noise, so raw model outputs are
     over-confident. Both outputs are shrunk toward "no edge" by a factor learned
     on out-of-sample predictions: a model that has not earned confidence in the
     backtest does not get to show it. The factor is also capped by what the most
     recent fold alone supports, so confidence earned in an old regime is dropped.
  4. Range: the spread of outcomes comes from the out-of-sample residuals of the
     calibrated median (split-conformal), so an 80% band is meant to contain the
     outcome ~80% of the time, and the backtest reports how often it actually did.

Everything is scored with a purged walk-forward backtest: each fold is predicted by
models trained only on days whose outcome was known before the fold starts, and
calibrated only on earlier folds. The first fold is used for calibration only.
"""

import warnings
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from forecasting.application.errors import NotEnoughHistoryError

from .features import FEATURE_LABELS, build_features, daily_volatility, horizon_volatility

MODEL_VERSION = "3.0"
HORIZONS = (1, 3, 7, 14, 30)
QUANTILES = (0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95)
MIN_TRAIN_ROWS = 365
BACKTEST_FOLDS = 6  # the first fold only calibrates
BACKTEST_SHARE = 0.4
RECENCY_HALF_LIFE_DAYS = 540
CONFIDENT_MARGIN = 0.08
SHRINK_GRID = np.linspace(0, 1, 21)


def _gb_classifier():
    return HistGradientBoostingClassifier(
        max_iter=100, learning_rate=0.03, max_depth=3, min_samples_leaf=60,
        l2_regularization=2.0, max_features=0.5, early_stopping=False, random_state=7,
    )


def _lr_classifier():
    return make_pipeline(
        SimpleImputer(strategy="median"), StandardScaler(),
        LogisticRegression(C=0.03, max_iter=500),
    )


def _gb_regressor():
    return HistGradientBoostingRegressor(
        loss="absolute_error", max_iter=100, learning_rate=0.03, max_depth=3,
        min_samples_leaf=60, l2_regularization=2.0, max_features=0.5,
        early_stopping=False, random_state=7,
    )


def _recency_weights(n: int) -> np.ndarray:
    age = np.arange(n)[::-1]
    return 0.5 ** (age / RECENCY_HALF_LIFE_DAYS)


@dataclass
class _Fitted:
    gb: object
    lr: object
    reg: object

    def predict(self, X: pd.DataFrame):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            p = 0.5 * (self.gb.predict_proba(X)[:, 1] + self.lr.predict_proba(X)[:, 1])
            return p, self.reg.predict(X)


def _fit(X: pd.DataFrame, y_up: pd.Series, z: pd.Series) -> _Fitted:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        # Boosted models are fit unweighted (weighted binning in sklearn is very slow);
        # the linear model carries the recency weighting.
        gb = _gb_classifier().fit(X, y_up)
        lr = _lr_classifier().fit(
            X, y_up, logisticregression__sample_weight=_recency_weights(len(X)))
        reg = _gb_regressor().fit(X, z)
    return _Fitted(gb, lr, reg)


@dataclass
class _Calibration:
    prob_shrink: float  # 0 = always the base rate, 1 = raw model
    median_shrink: float  # 0 = "no move", 1 = raw model
    residuals: np.ndarray  # out-of-sample z residuals around the shrunk median

    @classmethod
    def learn(cls, p_raw, base, y, z_hat, z_true):
        brier = [np.mean((base + k * (p_raw - base) - y) ** 2) for k in SHRINK_GRID]
        mae = [np.mean(np.abs(k * z_hat - z_true)) for k in SHRINK_GRID]
        kp, kz = SHRINK_GRID[int(np.argmin(brier))], SHRINK_GRID[int(np.argmin(mae))]
        return cls(float(kp), float(kz), z_true - kz * z_hat)

    def prob(self, p_raw, base):
        return np.clip(base + self.prob_shrink * (p_raw - base), 0.01, 0.99)


CONSERVATIVE_CALIBRATION = True


def _learn_calibration(folds: list[dict]) -> _Calibration:
    """Shrinkage learned on all earlier folds, capped by what the most recent fold alone supports.

    A model that was useful years ago but not lately must not keep its confidence:
    markets change regime, and an over-confident wrong call is the costliest error.
    """
    def cat(key, fs):
        return np.concatenate([f[key] for f in fs])

    cal = _Calibration.learn(cat("p", folds), cat("base", folds), cat("y", folds),
                             cat("z_hat", folds), cat("z", folds))
    if CONSERVATIVE_CALIBRATION and len(folds) >= 2:
        last = folds[-1]
        recent = _Calibration.learn(last["p"], last["base"], last["y"], last["z_hat"], last["z"])
        if recent.prob_shrink < cal.prob_shrink:
            cal.prob_shrink = recent.prob_shrink
        if recent.median_shrink < cal.median_shrink:
            # residuals were measured around the old median: re-measure them
            all_z, all_zh = cat("z", folds), cat("z_hat", folds)
            cal.median_shrink = recent.median_shrink
            cal.residuals = all_z - cal.median_shrink * all_zh
    return cal


@dataclass
class HorizonResult:
    horizon: int
    prob_up: float
    expected_return: float
    quantiles: dict  # quantile -> log return
    metrics: dict
    calibration: dict
    backtest_points: list = field(default_factory=list)


def _horizon(X: pd.DataFrame, close: pd.Series, h: int, dates) -> HorizonResult:
    fwd = np.log(close.shift(-h) / close)
    scale = horizon_volatility(close, h) * np.sqrt(h)
    z = fwd / scale
    labelled = fwd.notna() & scale.notna() & (scale > 0) & X["ret_30"].notna()
    idx = np.flatnonzero(labelled.to_numpy())
    if len(idx) < MIN_TRAIN_ROWS + 200:
        raise NotEnoughHistoryError(f"Only {len(idx)} usable days of history.")

    Xl, yl, zl, fl = X.iloc[idx], (fwd.iloc[idx] > 0).astype(int), z.iloc[idx], fwd.iloc[idx]
    sl = scale.iloc[idx].to_numpy()

    # ---- purged walk-forward: out-of-sample raw predictions per fold ----
    n = len(idx)
    test_start = max(MIN_TRAIN_ROWS, int(n * (1 - BACKTEST_SHARE)))
    edges = np.linspace(test_start, n, BACKTEST_FOLDS + 1).astype(int)
    folds = []
    for a, b in zip(edges[:-1], edges[1:]):
        train_end = a - h  # purge: training outcomes must be known before the fold starts
        if b <= a:
            continue
        model = _fit(Xl.iloc[:train_end], yl.iloc[:train_end], zl.iloc[:train_end])
        p, zh = model.predict(Xl.iloc[a:b])
        folds.append({
            "pos": np.arange(a, b), "p": p, "z_hat": zh,
            "base": np.full(b - a, yl.iloc[:train_end].mean()),
            "y": yl.iloc[a:b].to_numpy(), "z": zl.iloc[a:b].to_numpy(),
            "r": fl.iloc[a:b].to_numpy(),
        })

    def cat(key, fs):
        return np.concatenate([f[key] for f in fs])

    # ---- score folds 2..k, each calibrated only on the folds before it ----
    scored = {k: [] for k in ("pos", "p", "p_raw", "base", "y", "r", "med", "covered")}
    for i in range(1, len(folds)):
        prior, cur = folds[:i], folds[i]
        cal = _learn_calibration(prior)
        lo, hi = np.quantile(cal.residuals, [0.1, 0.9])
        zm = cal.median_shrink * cur["z_hat"]
        scored["pos"].append(cur["pos"])
        scored["p"].append(cal.prob(cur["p"], cur["base"]))
        scored["p_raw"].append(cur["p"])
        scored["base"].append(cur["base"])
        scored["y"].append(cur["y"])
        scored["r"].append(cur["r"])
        scored["med"].append((zm + np.median(cal.residuals)) * sl[cur["pos"]])
        scored["covered"].append((cur["z"] >= zm + lo) & (cur["z"] <= zm + hi))
    s = {k: np.concatenate(v) for k, v in scored.items()}

    pred_up = (s["p"] >= 0.5).astype(int)
    majority = (s["base"] >= 0.5).astype(int)
    confident = np.abs(s["p"] - 0.5) >= CONFIDENT_MARGIN
    metrics = {
        "samples": int(len(s["y"])),
        "start_date": dates[idx[s["pos"][0]]].strftime("%Y-%m-%d"),
        "end_date": dates[idx[s["pos"][-1]]].strftime("%Y-%m-%d"),
        "accuracy": float((pred_up == s["y"]).mean()),
        "baseline_accuracy": float((majority == s["y"]).mean()),
        "up_rate": float(s["y"].mean()),
        "brier": float(np.mean((s["p"] - s["y"]) ** 2)),
        "raw_brier": float(np.mean((s["p_raw"] - s["y"]) ** 2)),
        "baseline_brier": float(np.mean((s["base"] - s["y"]) ** 2)),
        "confident_share": float(confident.mean()),
        "confident_accuracy": float((pred_up[confident] == s["y"][confident]).mean())
        if confident.any() else None,
        "band80_coverage": float(s["covered"].mean()),
        "median_abs_error": float(np.mean(np.abs(s["med"] - s["r"]))),
        "naive_abs_error": float(np.mean(np.abs(s["r"]))),
        # Holding only when the model says UP vs always holding, in log-return units
        # per day of exposure (overlapping windows, so divide by h).
        "strategy_return": float(np.sum(np.where(pred_up == 1, s["r"], 0.0)) / h),
        "buy_hold_return": float(np.sum(s["r"]) / h),
    }

    backtest_points = [
        {
            "date": dates[idx[pos]].strftime("%Y-%m-%d"),
            "prob_up": round(float(p), 4),
            "actual_return": round(float(np.expm1(r)), 5),
            "correct": bool(pu == y),
        }
        for pos, p, r, pu, y in zip(s["pos"], s["p"], s["r"], pred_up, s["y"])
    ]

    # ---- final: calibrate on all folds, train on everything, predict the last closed day ----
    cal = _learn_calibration(folds)
    final = _fit(Xl, yl, zl)
    p_now, z_now = final.predict(X.iloc[[-1]])
    base_now = float(yl.mean())
    prob_up = float(cal.prob(p_now, base_now)[0])
    s_now = float(scale.iloc[-1])
    zm = cal.median_shrink * float(z_now[0])
    outcomes = (zm + cal.residuals) * s_now
    q_log = {q: float(v) for q, v in zip(QUANTILES, np.quantile(outcomes, QUANTILES))}

    return HorizonResult(
        horizon=h,
        prob_up=prob_up,
        expected_return=float(np.mean(np.expm1(outcomes))),
        quantiles=q_log,
        metrics=metrics,
        calibration={"prob_shrink": cal.prob_shrink, "median_shrink": cal.median_shrink,
                     "raw_prob_up": float(p_now[0])},
        backtest_points=backtest_points,
    )


def _drivers(X: pd.DataFrame, close: pd.Series, h: int = 7, top: int = 6) -> list:
    """What pushes today's 7-day call up or down: logistic coefficient × today's z-score."""
    fwd = np.log(close.shift(-h) / close)
    m = fwd.notna() & X["ret_30"].notna()
    lr = _lr_classifier()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        lr.fit(X[m], (fwd[m] > 0).astype(int),
               logisticregression__sample_weight=_recency_weights(int(m.sum())))
    imputer, scaler, clf = lr.named_steps.values()
    z_now = scaler.transform(imputer.transform(X.iloc[[-1]]))[0]
    contrib = clf.coef_[0] * z_now
    order = np.argsort(-np.abs(contrib))[:top]
    return [
        {
            "feature": X.columns[i],
            "label": FEATURE_LABELS.get(X.columns[i], X.columns[i]),
            "value": None if pd.isna(X.iloc[-1, i]) else float(X.iloc[-1, i]),
            "impact": float(contrib[i]),
        }
        for i in order
    ]


@dataclass
class ForecastOutput:
    base_date: pd.Timestamp
    base_price: float
    daily_volatility: float
    horizons: list
    drivers: list


def forecast(df: pd.DataFrame, market: pd.DataFrame | None = None) -> ForecastOutput:
    """`df` and `market` (BTC, for altcoin context) are daily candles, oldest first, with `date`."""
    df = df.set_index("date")
    if market is not None:
        market = market.set_index("date")
    X = build_features(df, market)
    close = df["close"]
    vol = daily_volatility(close)
    return ForecastOutput(
        base_date=df.index[-1],
        base_price=float(close.iloc[-1]),
        daily_volatility=float(vol.iloc[-1]),
        horizons=[_horizon(X, close, h, df.index) for h in HORIZONS],
        drivers=_drivers(X, close),
    )

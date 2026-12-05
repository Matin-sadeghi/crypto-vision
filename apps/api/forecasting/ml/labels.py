"""Targets: future return over h days and a three-class label.

    r_h(D)  = log(close[D+h] / close[D])                  (Future Return = exp(r) - 1)
    sigma_h = daily volatility known at D * sqrt(h)
    tau     = max(k * sigma_h, round-trip cost)
    BULLISH if r > tau, BEARISH if r < -tau, else NEUTRAL

The width k is set from the *training* data only so that, historically, about a third of
days are NEUTRAL; the floor at the trading cost means a "bullish" label always means a
move worth trading after costs. It adapts to each coin's volatility through sigma_h.
"""

import numpy as np
import pandas as pd

from .config import ROUND_TRIP_COST

BEAR, NEUTRAL, BULL = 0, 1, 2
NEUTRAL_SHARE = 1 / 3


def forward_returns(close: pd.DataFrame, vol: pd.DataFrame, h: int) -> pd.DataFrame:
    """Long frame indexed (date, asset) with r (log return), sigma (h-day vol) and z."""
    fwd = np.log(close.shift(-h) / close)
    # a gap in the candles makes the h-day window ambiguous: leave it unlabelled
    sigma = vol * np.sqrt(h)
    out = pd.DataFrame({
        "r": fwd.stack(future_stack=True),
        "sigma": sigma.stack(future_stack=True),
    })
    out.index.names = ["date", "asset"]
    out["z"] = out["r"] / out["sigma"]
    return out.dropna()


def fit_width(z_train: pd.Series) -> float:
    return float(np.quantile(np.abs(z_train.dropna()), NEUTRAL_SHARE))


def make_labels(fr: pd.DataFrame, k: float) -> pd.Series:
    tau = np.maximum(k * fr["sigma"], ROUND_TRIP_COST)
    y = np.where(fr["r"] > tau, BULL, np.where(fr["r"] < -tau, BEAR, NEUTRAL))
    return pd.Series(y, index=fr.index, name="y")


def thresholds(sigma: float, k: float) -> float:
    return float(max(k * sigma, ROUND_TRIP_COST))

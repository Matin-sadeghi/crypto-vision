"""Evaluation: classification, probability quality, selective signals and trading.

Everything is computed on out-of-sample rows only. Nothing is filtered after the fact:
every row of a test period counts, and abstentions are reported as coverage.
"""

import numpy as np
import pandas as pd
from sklearn.metrics import (balanced_accuracy_score, confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score)

from .config import FEE_PER_SIDE, MARKET_ASSET, SLIPPAGE_PER_SIDE
from .ensemble import EPS, log_loss
from .labels import BEAR, BULL

CLASS_NAMES = ["BEARISH", "NEUTRAL", "BULLISH"]


def brier(p: np.ndarray, y: np.ndarray) -> float:
    onehot = np.eye(3)[y]
    return float(np.mean(np.sum((p - onehot) ** 2, axis=1)))


def calibration_curve(p: np.ndarray, y: np.ndarray, bins: int = 10) -> dict:
    out = {}
    edges = np.linspace(0, 1, bins + 1)
    for c, name in enumerate(CLASS_NAMES):
        pc, hit = p[:, c], (y == c).astype(float)
        rows = []
        ece = 0.0
        for lo, hi in zip(edges[:-1], edges[1:]):
            m = (pc >= lo) & (pc < hi if hi < 1 else pc <= hi)
            if m.sum() == 0:
                continue
            rows.append({"bin": f"{lo:.1f}-{hi:.1f}", "predicted": float(pc[m].mean()),
                         "observed": float(hit[m].mean()), "n": int(m.sum())})
            ece += m.mean() * abs(pc[m].mean() - hit[m].mean())
        out[name] = {"curve": rows, "ece": float(ece)}
    return out


def classification(p: np.ndarray, y: np.ndarray, prior: np.ndarray | None = None) -> dict:
    pred = p.argmax(axis=1)
    labels = [0, 1, 2]
    res = {
        "n": int(len(y)),
        "accuracy": float((pred == y).mean()),
        "balanced_accuracy": float(balanced_accuracy_score(y, pred)),
        "precision_macro": float(precision_score(y, pred, labels=labels, average="macro", zero_division=0)),
        "recall_macro": float(recall_score(y, pred, labels=labels, average="macro", zero_division=0)),
        "f1_macro": float(f1_score(y, pred, labels=labels, average="macro", zero_division=0)),
        "per_class": {
            CLASS_NAMES[c]: {
                "precision": float(precision_score(y, pred, labels=[c], average="macro", zero_division=0)),
                "recall": float(recall_score(y, pred, labels=[c], average="macro", zero_division=0)),
                "f1": float(f1_score(y, pred, labels=[c], average="macro", zero_division=0)),
                "support": int((y == c).sum()),
            } for c in labels},
        "log_loss": log_loss(p, y),
        "brier": brier(p, y),
        "confusion_matrix": confusion_matrix(y, pred, labels=labels).tolist(),
        "class_distribution": {CLASS_NAMES[c]: float((y == c).mean()) for c in labels},
    }
    try:
        res["roc_auc_ovr"] = float(roc_auc_score(y, p, multi_class="ovr", labels=labels))
    except ValueError:
        res["roc_auc_ovr"] = None
    if prior is not None:
        res["log_loss_skill"] = 1 - res["log_loss"] / log_loss(prior, y)
        res["brier_skill"] = 1 - res["brier"] / brier(prior, y)
    return res


def directional(p: np.ndarray, r: np.ndarray) -> float:
    up = p[:, BULL] > p[:, BEAR]
    moved = r != 0
    return float(((up == (r > 0)) & moved).sum() / max(moved.sum(), 1))


def selective(d: np.ndarray, y: np.ndarray, r: np.ndarray, cost: float) -> dict:
    on = d != 0
    n = int(on.sum())
    if n == 0:
        return {"signals": 0, "coverage": 0.0, "directional_accuracy": None, "precision": None,
                "avg_net_return": None, "bullish_signals": 0, "bearish_signals": 0}
    target = np.where(d == 1, BULL, BEAR)
    net = d * np.expm1(r) - cost
    return {
        "signals": n,
        "coverage": n / len(d),
        "directional_accuracy": float((np.sign(r[on]) == d[on]).mean()),
        "precision": float((y[on] == target[on]).mean()),
        "avg_net_return": float(net[on].mean()),
        "bullish_signals": int((d == 1).sum()),
        "bearish_signals": int((d == -1).sum()),
    }


# ---------------------------------------------------------------- trading simulation
def simulate(rows: pd.DataFrame, close: pd.DataFrame, h: int, long_only: bool = False) -> dict:
    """Staggered-tranche simulation.

    Each day's call opens a position of size 1/h (per coin) held for h days, so overlapping
    calls are handled without leverage. Costs: fee + slippage on every open and close.
    The portfolio is equal-weighted over coins; a coin with no call holds cash.
    `rows` has columns date, asset, d (+1 long, -1 short, 0 none).
    """
    side_cost = FEE_PER_SIDE + SLIPPAGE_PER_SIDE
    dates = pd.DatetimeIndex(sorted(rows["date"].unique()))
    if len(dates) == 0:
        return {}
    full = pd.date_range(dates.min(), dates.max() + pd.Timedelta(days=h))
    assets = sorted(rows["asset"].unique())
    d = rows.pivot_table(index="date", columns="asset", values="d", aggfunc="first").reindex(full).fillna(0)
    if long_only:
        d = d.clip(lower=0)
    ret = close[assets].pct_change(fill_method=None).reindex(full).fillna(0)
    # exposure on day t = sum of calls made on days t-h .. t-1, each 1/h
    expo = d.shift(1).rolling(h, min_periods=1).sum().fillna(0) / h
    turnover = (d.abs() / h) + (d.shift(h).abs().fillna(0) / h)  # open today + close the one from h days ago
    pnl = expo * ret - turnover.shift(1).fillna(0) * side_cost
    live = rows.pivot_table(index="date", columns="asset", values="d", aggfunc="size").reindex(full).notna()
    live = live | live.shift(h).fillna(False).astype(bool)
    n_live = live.sum(axis=1).replace(0, np.nan)
    port = (pnl.where(live, 0).sum(axis=1) / n_live).fillna(0)
    bh = (ret.where(live, 0).sum(axis=1) / n_live).fillna(0)

    # trade-level stats
    c = close[assets]
    trades = []
    for _, row in rows[rows["d"] != 0].iterrows():
        if long_only and row["d"] < 0:
            continue
        a, t0 = row["asset"], row["date"]
        t1 = t0 + pd.Timedelta(days=h)
        if t1 in c.index and pd.notna(c.at[t1, a]) and pd.notna(c.at[t0, a]):
            trades.append(row["d"] * (c.at[t1, a] / c.at[t0, a] - 1) - 2 * side_cost)
    trades = np.array(trades)
    return {**_curve_stats(port, "strategy"), **_curve_stats(bh, "buy_hold"),
            "trades": int(len(trades)),
            "win_rate": float((trades > 0).mean()) if len(trades) else None,
            "profit_factor": float(trades[trades > 0].sum() / max(-trades[trades < 0].sum(), EPS))
            if len(trades) else None,
            "avg_trade": float(trades.mean()) if len(trades) else None,
            "exposure": float(expo.abs().where(live, 0).sum(axis=1).div(n_live).fillna(0).mean()),
            "costs_paid": float((turnover.shift(1).fillna(0) * side_cost).where(live, 0).sum(axis=1)
                                .div(n_live).fillna(0).sum()),
            "equity": _thin(port), "buy_hold_equity": _thin(bh)}


def _curve_stats(daily: pd.Series, prefix: str) -> dict:
    eq = (1 + daily).cumprod()
    dd = eq / eq.cummax() - 1
    sd = daily.std()
    years = max(len(daily) / 365, 1e-9)
    return {
        f"{prefix}_total_return": float(eq.iloc[-1] - 1),
        f"{prefix}_cagr": float(eq.iloc[-1] ** (1 / years) - 1) if eq.iloc[-1] > 0 else -1.0,
        f"{prefix}_sharpe": float(daily.mean() / sd * np.sqrt(365)) if sd > 0 else 0.0,
        f"{prefix}_max_drawdown": float(dd.min()),
    }


def _thin(daily: pd.Series, points: int = 300) -> list:
    eq = (1 + daily).cumprod()
    step = max(1, len(eq) // points)
    s = eq.iloc[::step]
    return [{"date": d.strftime("%Y-%m-%d"), "value": round(float(v), 5)} for d, v in s.items()]


# ---------------------------------------------------------------- statistics
def block_bootstrap_mean(x: np.ndarray, block: int, reps: int = 2000, seed: int = 0) -> dict:
    """Moving-block bootstrap of the mean of a daily series (keeps autocorrelation)."""
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    n = len(x)
    if n < 2 * block:
        return {"mean": float(x.mean()) if n else None, "lo": None, "hi": None, "p_le_zero": None}
    rng = np.random.default_rng(seed)
    k = int(np.ceil(n / block))
    starts = rng.integers(0, n - block + 1, size=(reps, k))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(reps, -1)[:, :n]
    means = x[idx].mean(axis=1)
    return {"mean": float(x.mean()), "lo": float(np.quantile(means, 0.05)),
            "hi": float(np.quantile(means, 0.95)), "p_le_zero": float((means <= 0).mean())}


def holm(pvalues: dict) -> dict:
    """Holm-Bonferroni adjusted p-values (controls the chance of any false 'edge')."""
    items = sorted((v, k) for k, v in pvalues.items() if v is not None)
    m, out, running = len(items), {}, 0.0
    for i, (p, k) in enumerate(items):
        running = max(running, min(1.0, (m - i) * p))
        out[k] = running
    return out


# ---------------------------------------------------------------- regimes
def market_regime(close: pd.DataFrame) -> pd.Series:
    """BTC trend regime known at each date: bull / bear / sideways (no look-ahead)."""
    b = close[MARKET_ASSET]
    s50, s200 = b.rolling(50).mean(), b.rolling(200).mean()
    reg = np.where((b > s200) & (s50 > s200), "bull", np.where((b < s200) & (s50 < s200), "bear", "sideways"))
    return pd.Series(reg, index=close.index).where(s200.notna())


def strip(d):
    """Remove private helper keys before JSON serialisation."""
    if isinstance(d, dict):
        return {k: strip(v) for k, v in d.items() if not str(k).startswith("_")}
    if isinstance(d, list):
        return [strip(v) for v in d]
    if isinstance(d, (np.floating,)):
        return float(d)
    if isinstance(d, (np.integer,)):
        return int(d)
    return d

"""Adapter between the numeric engine and the API: turns model output into chart-ready payloads."""

from datetime import timedelta

import numpy as np
import pandas as pd

from .engine import model as engine
from .engine.features import indicator_series
from .engine.patterns import pattern_report

HISTORY_DAYS = 365
BACKTEST_POINTS = 400
UP_THRESHOLD, DOWN_THRESHOLD = 0.55, 0.45
SIGNAL_WEIGHTS = {1: 1.0, 3: 1.5, 7: 2.0, 14: 1.5, 30: 1.0}
QUANTILE_KEYS = {0.05: "p05", 0.1: "p10", 0.25: "p25", 0.5: "p50", 0.75: "p75", 0.9: "p90", 0.95: "p95"}


def _f(x, digits=6):
    return None if x is None or (isinstance(x, float) and not np.isfinite(x)) else round(float(x), digits)


def _direction(p: float) -> str:
    if p >= UP_THRESHOLD:
        return "UP"
    if p <= DOWN_THRESHOLD:
        return "DOWN"
    return "NEUTRAL"


def _strength(p: float) -> str:
    edge = abs(p - 0.5)
    return "strong" if edge >= 0.15 else "moderate" if edge >= 0.08 else "weak"


def _signal(horizons: list[dict]) -> dict:
    total = sum(SIGNAL_WEIGHTS[h["horizon"]] for h in horizons)
    score = sum(SIGNAL_WEIGHTS[h["horizon"]] * (h["prob_up"] - 0.5) * 2 for h in horizons) / total * 100
    if score >= 15:
        label = "Bullish"
    elif score >= 5:
        label = "Lean bullish"
    elif score > -5:
        label = "Neutral"
    elif score > -15:
        label = "Lean bearish"
    else:
        label = "Bearish"

    # Demonstrated skill: Brier skill score vs. always predicting the base rate, out of sample.
    skills = [1 - h["metrics"]["brier"] / h["metrics"]["baseline_brier"] for h in horizons]
    skill = float(np.mean(skills))
    edges = [h["metrics"]["accuracy"] - h["metrics"]["baseline_accuracy"] for h in horizons]
    if skill > 0.01:
        reliability = "Proven edge"
    elif skill > 0.002:
        reliability = "Slight edge"
    else:
        reliability = "No proven edge"
    return {
        "score": round(score, 1),
        "label": label,
        "skill_score": round(skill, 4),
        "accuracy_edge": round(float(np.mean(edges)), 4),
        "reliability": reliability,
    }


def _path(base_date, base_price: float, horizons: list[engine.HorizonResult]) -> list[dict]:
    """Day-by-day forecast cone: each quantile interpolated between the modelled horizons."""
    days = [0] + [h.horizon for h in horizons]
    out = []
    for day in range(0, horizons[-1].horizon + 1):
        row = {"date": (base_date + timedelta(days=day)).strftime("%Y-%m-%d"), "day": day}
        for q, key in QUANTILE_KEYS.items():
            ys = [0.0] + [h.quantiles[q] for h in horizons]
            row[key] = _f(base_price * np.exp(np.interp(day, days, ys)))
        out.append(row)
    return out


def _technicals(df: pd.DataFrame, ind: pd.DataFrame) -> list[dict]:
    c = df["close"]
    last = ind.iloc[-1]
    price = float(c.iloc[-1])
    out = []

    rsi = float(last["rsi"])
    out.append({
        "key": "rsi", "label": "RSI (14)", "value": _f(rsi, 2),
        "state": "bearish" if rsi >= 70 else "bullish" if rsi <= 30 else "neutral",
        "note": "Overbought" if rsi >= 70 else "Oversold" if rsi <= 30 else "In the normal range",
    })
    hist = float(last["macd_hist"])
    out.append({
        "key": "macd", "label": "MACD", "value": _f(hist / price * 100, 3),
        "state": "bullish" if hist > 0 else "bearish",
        "note": "Momentum above signal line" if hist > 0 else "Momentum below signal line",
    })
    for key, label in (("sma50", "50-day average"), ("sma200", "200-day average")):
        v = last[key]
        if pd.notna(v):
            diff = price / float(v) - 1
            out.append({
                "key": key, "label": f"Price vs {label}", "value": _f(diff * 100, 2),
                "state": "bullish" if diff > 0 else "bearish",
                "note": f"{abs(diff):.1%} {'above' if diff > 0 else 'below'} the {label}",
            })
    if pd.notna(last["sma50"]) and pd.notna(last["sma200"]):
        golden = last["sma50"] > last["sma200"]
        out.append({
            "key": "cross", "label": "50 / 200-day trend", "value": None,
            "state": "bullish" if golden else "bearish",
            "note": "Golden-cross regime (50 above 200)" if golden else "Death-cross regime (50 below 200)",
        })
    width = (last["bb_upper"] - last["bb_lower"])
    if width > 0:
        pos = (price - float(last["bb_lower"])) / float(width)
        out.append({
            "key": "bollinger", "label": "Bollinger position", "value": _f(pos * 100, 1),
            "state": "bearish" if pos > 1 else "bullish" if pos < 0 else "neutral",
            "note": "Above the upper band" if pos > 1 else "Below the lower band" if pos < 0
            else f"{pos:.0%} of the way from lower to upper band",
        })
    r = np.log(c).diff()
    vol30 = r.tail(30).std()
    pct = float((r.rolling(30).std().tail(365) <= vol30).mean())
    out.append({
        "key": "volatility", "label": "Volatility (30d, annualised)", "value": _f(vol30 * np.sqrt(365) * 100, 1),
        "state": "neutral",
        "percentile": _f(pct, 3),
        "note": f"Higher than {pct:.0%} of the last year",
    })
    return out


class EngineForecaster:
    version = engine.MODEL_VERSION
    horizons = engine.HORIZONS

    def run(self, candles: pd.DataFrame, market: pd.DataFrame | None) -> dict:
        out = engine.forecast(candles, market)
        horizons = []
        for h in out.horizons:
            prices = {QUANTILE_KEYS[q]: _f(out.base_price * np.exp(v)) for q, v in h.quantiles.items()}
            horizons.append({
                "horizon": h.horizon,
                "target_date": (out.base_date + timedelta(days=h.horizon)).strftime("%Y-%m-%d"),
                "prob_up": _f(h.prob_up, 4),
                "direction": _direction(h.prob_up),
                "strength": _strength(h.prob_up),
                "expected_return": _f(h.expected_return, 5),
                "median_return": _f(np.expm1(h.quantiles[0.5]), 5),
                "prices": prices,
                "metrics": {k: (_f(v, 5) if isinstance(v, float) else v) for k, v in h.metrics.items()},
                "calibration": {k: _f(v, 4) for k, v in h.calibration.items()},
            })
        return {
            "model_version": self.version,
            "base_date": out.base_date.strftime("%Y-%m-%d"),
            "base_price": out.base_price,
            "daily_volatility": _f(out.daily_volatility),
            "horizons": horizons,
            "path": _path(out.base_date, out.base_price, out.horizons),
            "signal": _signal(horizons),
            "patterns": pattern_report(candles),
            "drivers": [{**d, "value": _f(d["value"]), "impact": _f(d["impact"], 4)} for d in out.drivers],
            "backtest": {
                str(h.horizon): h.backtest_points[-BACKTEST_POINTS:] for h in out.horizons
            },
        }

    def chart_history(self, candles: pd.DataFrame) -> list[dict]:
        ind = indicator_series(candles)
        frame = pd.concat([candles, ind], axis=1).tail(HISTORY_DAYS)
        cols = ["open", "high", "low", "close", "volume", "sma20", "sma50", "sma200",
                "bb_upper", "bb_lower", "rsi", "macd", "macd_signal", "macd_hist"]
        return [
            {"date": row["date"].strftime("%Y-%m-%d"), **{c: _f(row[c], 8) for c in cols}}
            for _, row in frame.iterrows()
        ]

    def technicals(self, candles: pd.DataFrame) -> list[dict]:
        return _technicals(candles, indicator_series(candles))

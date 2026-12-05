"""Read models for the v4 API (kept out of the views so they can be tested directly)."""

import json
import threading
from functools import lru_cache

import numpy as np
from django.utils import timezone

from .config import ASSETS, DATA_DIR, HORIZONS, PRIMARY_HORIZON
from .data.collect import ASSET_NAMES, coverage
from .data.store import DataStore
from .features import GROUPS, build_panel, group_coverage
from .lifecycle import champion
from .metrics import strip
from .monitoring import WINDOWS, performance
from .production import asset_context

_lock = threading.Lock()


def _manifest_mtime() -> float:
    p = DataStore().manifest_path
    return p.stat().st_mtime if p.exists() else 0.0


@lru_cache(maxsize=2)
def _panel_cached(_mtime: float):
    return build_panel()


def panel():
    with _lock:
        return _panel_cached(_manifest_mtime())


def _f(x):
    if x is None:
        return None
    try:
        x = float(x)
    except (TypeError, ValueError):
        return x
    return None if not np.isfinite(x) else x


def _prediction_dict(p) -> dict:
    return {
        "horizon": p.horizon, "base_date": p.base_date.isoformat(), "target_date": p.target_date.isoformat(),
        "expires_at": p.expires_at.isoformat(), "base_price": p.base_price, "model_version": p.model_version,
        "probabilities": {"BEARISH": p.p_bearish, "NEUTRAL": p.p_neutral, "BULLISH": p.p_bullish},
        "predicted_class": p.predicted_class, "signal": p.signal, "confidence": p.confidence,
        "threshold": p.threshold, "expected_return": p.expected_return,
        "return_interval": {"level": 0.8, "low": p.return_low, "high": p.return_high},
        "price_interval": p.payload.get("price_interval"),
        "class_threshold_return": p.class_threshold_return, "data_quality": p.payload.get("data_quality"),
        "drivers": p.payload.get("drivers", []), "per_model": p.payload.get("per_model", {}),
        "prior": p.payload.get("prior"), "evaluation": p.payload.get("evaluation"),
        "stage2": p.payload.get("stage2"), "created_at": p.created_at.isoformat(),
        "approved": p.payload.get("approved", True),
        "status": p.status, "actual_return": p.actual_return, "actual_class": p.actual_class,
    }


def latest_predictions(symbol: str) -> list:
    from forecasting.infrastructure.models import MLPrediction
    mv = champion()
    if mv is None:
        return []
    qs = MLPrediction.objects.filter(symbol=symbol, model_version=mv.version)
    last = qs.order_by("-base_date").values_list("base_date", flat=True).first()
    if last is None:
        return []
    return [_prediction_dict(p) for p in qs.filter(base_date=last).order_by("horizon")]


def ensure_today(pan=None) -> None:
    """Forecast the latest closed candle on first request if the daily job has not yet."""
    from forecasting.infrastructure.models import MLPrediction
    from .service import predict_and_store
    mv = champion()
    if mv is None:
        return
    pan = pan or panel()
    last = pan.close.index.max().date()
    with _lock:
        if not MLPrediction.objects.filter(model_version=mv.version, base_date=last).exists():
            predict_and_store(pan)


def history(pan, symbol: str, days: int = 365) -> list:
    df = pan.candles[symbol].tail(days + 200).copy()
    c = df["close"]
    for n in (20, 50, 100, 200):
        df[f"ema{n}"] = c.ewm(span=n, adjust=False, min_periods=n).mean()
    sma20, sd20 = c.rolling(20).mean(), c.rolling(20).std()
    df["bb_upper"], df["bb_lower"] = sma20 + 2 * sd20, sma20 - 2 * sd20
    df = df.tail(days)
    cols = ["open", "high", "low", "close", "volume", "ema20", "ema50", "ema100", "ema200", "bb_upper", "bb_lower"]
    return [{"date": d.strftime("%Y-%m-%d"), **{k: _f(r[k]) for k in cols}} for d, r in df.iterrows()]


def market(pan, symbol: str) -> dict:
    c = pan.close[symbol].dropna()
    def chg(n):
        return float(c.iloc[-1] / c.iloc[-1 - n] - 1) if len(c) > n else None
    return {"symbol": symbol, "name": ASSET_NAMES.get(symbol, symbol), "price": float(c.iloc[-1]),
            "date": c.index[-1].strftime("%Y-%m-%d"), "change_1d": chg(1), "change_7d": chg(7), "change_30d": chg(30),
            "change_365d": chg(365)}


def freshness(symbol: str) -> list:
    rows = coverage()
    keep = []
    for r in rows:
        if r["key"] in (symbol,) or (r["key"] in ("BTC", "ETH") and r["dataset"] in ("spot_1d", "onchain")) \
                or r["dataset"] in ("fear_greed", "fred", "global", "news"):
            keep.append({k: r[k] for k in ("series", "dataset", "state", "source", "last", "age_hours", "rows",
                                           "history_days", "error", "note")})
    return keep


def asset_payload(symbol: str) -> dict:
    pan = panel()
    ensure_today(pan)
    mv = champion()
    return strip({
        "symbol": symbol, "market": market(pan, symbol), "predictions": latest_predictions(symbol),
        "primary_horizon": PRIMARY_HORIZON, "context": asset_context(pan, symbol),
        "history": history(pan, symbol), "freshness": freshness(symbol),
        "model": None if mv is None else {"version": mv.version, "data_end": mv.data_end.isoformat(),
                                          "promoted_at": mv.promoted_at.isoformat() if mv.promoted_at else None},
        "generated_at": timezone.now().isoformat(timespec="seconds"),
    })


def overview() -> dict:
    pan = panel()
    ensure_today(pan)
    rows = []
    for s in ASSETS:
        if s not in pan.candles:
            continue
        preds = {p["horizon"]: p for p in latest_predictions(s)}
        main = preds.get(PRIMARY_HORIZON)
        rows.append({"market": market(pan, s), "prediction": main,
                     "signals": {h: p["signal"] for h, p in preds.items()}})
    mv = champion()
    return strip({"assets": rows, "horizons": list(HORIZONS), "primary_horizon": PRIMARY_HORIZON,
                  "model_version": mv.version if mv else None})


def _report(tag: str) -> dict | None:
    p = DATA_DIR / "experiments" / tag / "report.json"
    return json.loads(p.read_text()) if p.exists() else None


def backtest_summary(report: dict) -> dict:
    out = {}
    for h, r in report["horizons"].items():
        sec = {}
        for name in ("development", "holdout"):
            if name not in r:
                continue
            d = r[name]
            models = {}
            for v, m in d["models"].items():
                t = m.get("trading", {}).get("long_short", {})
                models[v] = {k: m.get(k) for k in ("accuracy", "balanced_accuracy", "f1_macro", "precision_macro",
                                                   "recall_macro", "log_loss", "brier", "log_loss_skill",
                                                   "brier_skill", "roc_auc_ovr", "directional_accuracy")}
                models[v]["signals"] = m["signals"]
                models[v]["p_value_vs_prior"] = m["log_loss_gain_ci"]["p_le_zero"]
                models[v]["trading"] = {k: t.get(k) for k in (
                    "strategy_total_return", "strategy_sharpe", "strategy_max_drawdown", "win_rate",
                    "profit_factor", "trades", "costs_paid", "avg_trade")}
            ens = d["models"]["ensemble"]
            sec[name] = {"rows": d["rows"], "dates": d["dates"], "models": models, "baselines": d["baselines"],
                         "confusion_matrix": ens["confusion_matrix"], "per_class": ens["per_class"],
                         "class_distribution": ens["class_distribution"],
                         "calibration_curve": d["calibration_curve"], "return_forecast": ens.get("return_forecast"),
                         "equity": ens["trading"]["long_short"].get("equity"),
                         "buy_hold_equity": ens["trading"]["long_short"].get("buy_hold_equity"),
                         "long_only": {k: v for k, v in ens["trading"]["long_only"].items()
                                       if k not in ("equity", "buy_hold_equity")},
                         "by_regime": d["by_regime"], "by_year": d["by_year"], "by_asset": d["by_asset"]}
        out[h] = {"scored_period": r.get("scored_period"), "holdout_start": r.get("holdout_start"),
                  "folds": len(r.get("folds", [])), "stage2": (r.get("stage2") or [])[-1:],
                  "holdout_stage2": {k: v for k, v in (r.get("holdout_stage2") or {}).items()
                                     if k != "threshold_table"}, **sec}
    return out


def performance_payload() -> dict:
    from forecasting.infrastructure.models import MLModelVersion
    mv = champion()
    rep = _report(mv.report_tag) if mv else None
    abl = None
    p = DATA_DIR / "experiments" / "ablation" / "ablation.json"
    if p.exists():
        abl = json.loads(p.read_text())
    return strip({
        "live": {str(w): performance(w) for w in WINDOWS},
        "backtest": backtest_summary(rep) if rep else None,
        "multiple_testing": rep.get("holm_adjusted_p") if rep else None,
        "ablation": abl,
        "model": None if mv is None else {"version": mv.version, "data_end": mv.data_end.isoformat(),
                                          "config": mv.config, "decision": mv.decision},
        "versions": [{"version": v.version, "status": v.status, "data_end": v.data_end.isoformat(),
                      "created_at": v.created_at.isoformat(), "decision": v.decision}
                     for v in MLModelVersion.objects.all()[:20]],
    })


def coverage_payload() -> dict:
    from forecasting.infrastructure.models import MLEvent
    pan = panel()
    return strip({
        "series": coverage(), "groups": {g: {"description": GROUPS[g][0], "source": GROUPS[g][1], **c}
                                         for g, c in group_coverage(pan).items()},
        "events": [{"created_at": e.created_at.isoformat(), "kind": e.kind, "severity": e.severity,
                    "message": e.message} for e in MLEvent.objects.all()[:50]],
        "data_end": str(pan.close.index.max().date()),
    })

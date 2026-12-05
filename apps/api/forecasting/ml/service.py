"""Glue between the ML package and Django: daily cycle, storing predictions."""

import logging

import pandas as pd
from django.db import IntegrityError

from .data.collect import collect_all, coverage
from .data.store import DataStore
from .features import build_panel
from .lifecycle import approved_horizons, champion, decide, event, load_champion_bundle, train_candidate
from .monitoring import log_performance, resolve, run_checks
from .production import predict_latest

logger = logging.getLogger(__name__)


def freshness_for(symbol: str, cov: list[dict]) -> dict:
    """States of the series that feed `symbol`'s features."""
    return {c["series"]: c["state"] for c in cov
            if c["key"] in (symbol, "BTC", "ETH", "index") or c["dataset"] in ("fred", "onchain")
            if c["dataset"] not in ("news", "global", "open_interest", "long_short")}


def store_predictions(preds: list[dict]) -> int:
    from forecasting.infrastructure.models import MLPrediction
    n = 0
    for p in preds:
        official = not MLPrediction.objects.filter(symbol=p["symbol"], horizon=p["horizon"],
                                                   base_date=p["base_date"]).exists()
        payload = {k: p[k] for k in ("per_model", "prior", "drivers", "data_quality", "evaluation", "stage2",
                                     "price_interval", "decision_time", "approved")}
        try:
            _, created = MLPrediction.objects.get_or_create(
                symbol=p["symbol"], horizon=p["horizon"], base_date=p["base_date"], model_version=p["model_version"],
                defaults={
                    "target_date": p["target_date"], "expires_at": pd.Timestamp(p["expires_at"]).tz_localize("UTC"),
                    "base_price": p["base_price"], "official": official,
                    "p_bearish": p["probabilities"]["BEARISH"], "p_neutral": p["probabilities"]["NEUTRAL"],
                    "p_bullish": p["probabilities"]["BULLISH"], "predicted_class": p["predicted_class"],
                    "signal": p["signal"], "confidence": p["confidence"], "threshold": p["threshold"],
                    "expected_return": p["expected_return"], "return_low": p["return_interval"]["low"],
                    "return_high": p["return_interval"]["high"],
                    "class_threshold_return": p["class_threshold_return"],
                    "data_quality": p["data_quality"]["score"], "payload": payload})
            n += int(created)
        except IntegrityError:
            pass
    return n


def predict_and_store(panel=None) -> dict:
    bundle = load_champion_bundle()
    if bundle is None:
        return {"stored": 0, "error": "no champion model"}
    panel = panel or build_panel()
    cov = coverage()
    uniq = predict_latest(bundle, panel, lambda sym: freshness_for(sym, cov), approved_horizons(champion()))
    return {"stored": store_predictions(uniq), "predictions": len(uniq), "base_date": str(panel.close.index.max().date())}


def daily_cycle(collect: bool = True, intervals=("1d", "4h", "1h", "15m"), allow_retrain: bool = True) -> dict:
    out = {}
    if collect:
        rep = collect_all(intervals=intervals)
        out["collected"], out["collect_failed"] = len(rep.ok), rep.failed
        for f in rep.failed:
            event("data_error", f"Data source failed: {f}", "warning")
    out["resolved"] = resolve()
    log_performance()
    panel = build_panel()
    bundle = load_champion_bundle()
    checks = run_checks(panel, bundle)
    out["checks"] = {k: v for k, v in checks.items() if k in ("retrain", "reasons", "age_days")}
    if checks["retrain"] and allow_retrain:
        event("retrain", "Retraining: " + "; ".join(checks["reasons"]))
        cand = train_candidate(panel=panel)
        out["decision"] = decide(cand)
    out["predict"] = predict_and_store(panel)
    return out


def coverage_table() -> list[dict]:
    return coverage(DataStore())

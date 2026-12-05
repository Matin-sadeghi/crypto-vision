"""Continuous evaluation.

  resolve      score every stored prediction whose horizon has passed
  performance  live metrics per model and window (7 / 30 / 90 / 180 days), with baselines
  checks       degradation, feature drift (PSI), market-regime change, model age
  triggers     whether the model should be retrained (the retrain itself goes through
               champion / challenger, so a worse model is never released)
"""

import numpy as np
import pandas as pd
from django.utils import timezone

from .config import ROUND_TRIP_COST
from .data.store import DataStore
from .ensemble import EPS
from .lifecycle import age_days, champion, event
from .metrics import CLASS_NAMES, block_bootstrap_mean, market_regime

WINDOWS = (7, 30, 90, 180)
RETRAIN_AFTER_DAYS = 30
PSI_ALERT = 0.25
DRIFT_SHARE_ALERT = 0.3


def _closes(store: DataStore, symbol: str) -> dict:
    df = store.load("spot_1d", symbol)
    if df is None:
        return {}
    return dict(zip(pd.to_datetime(df["ts"]).dt.date, df["close"]))


def resolve(store: DataStore | None = None) -> int:
    from forecasting.infrastructure.models import MLPrediction
    store = store or DataStore()
    pending = MLPrediction.objects.filter(status="pending", expires_at__lte=timezone.now())
    cache, n = {}, 0
    for p in pending:
        if p.symbol not in cache:
            cache[p.symbol] = _closes(store, p.symbol)
        close = cache[p.symbol].get(p.target_date)
        if close is None:
            continue
        r = float(np.log(close / p.base_price))
        actual = "BULLISH" if r > p.class_threshold_return else "BEARISH" if r < -p.class_threshold_return else "NEUTRAL"
        p.status, p.actual_price, p.actual_return = "done", float(close), float(np.expm1(r))
        p.actual_class, p.class_correct = actual, actual == p.predicted_class
        if p.signal == "NO_SIGNAL":
            p.signal_correct, p.signal_net_return = None, None
        else:
            d = 1 if p.signal == "BULLISH" else -1
            p.signal_correct = bool(np.sign(r) == d)
            p.signal_net_return = float(d * np.expm1(r) - ROUND_TRIP_COST)
        p.within_interval = bool(p.return_low <= p.actual_return <= p.return_high)
        p.resolved_at = timezone.now()
        p.save()
        n += 1
    return n


def _metrics(rows: list, probs_of) -> dict:
    y = np.array([CLASS_NAMES.index(r.actual_class) for r in rows])
    P = np.array([probs_of(r) for r in rows], dtype=float)
    P = np.clip(P, EPS, 1)
    P = P / P.sum(axis=1, keepdims=True)
    prior = np.clip(np.array([r.payload.get("prior", [1 / 3] * 3) for r in rows], dtype=float), EPS, 1)
    ll = -np.log(P[np.arange(len(y)), y])
    llp = -np.log(prior[np.arange(len(y)), y])
    ret = np.array([np.log1p(r.actual_return) for r in rows])
    return {
        "n": len(rows),
        "accuracy": float((P.argmax(1) == y).mean()),
        "balanced_accuracy": float(np.mean([(P.argmax(1)[y == c] == c).mean() for c in range(3) if (y == c).any()])),
        "log_loss": float(ll.mean()), "prior_log_loss": float(llp.mean()),
        "log_loss_skill": float(1 - ll.mean() / llp.mean()),
        "brier": float(np.mean(np.sum((P - np.eye(3)[y]) ** 2, axis=1))),
        "directional_accuracy": float(((P[:, 2] > P[:, 0]) == (ret > 0))[ret != 0].mean()) if (ret != 0).any() else None,
        "prior_accuracy": float((prior.argmax(1) == y).mean()),
        "_ll_gain": llp - ll,
        "_dates": [r.target_date for r in rows],
    }


def performance(window_days: int, version: str | None = None) -> dict:
    """Live results of official predictions whose target date is within the last N days."""
    from forecasting.infrastructure.models import MLPrediction
    since = timezone.now().date() - pd.Timedelta(days=window_days)
    qs = MLPrediction.objects.filter(status="done", official=True, target_date__gte=since)
    if version:
        qs = qs.filter(model_version=version)
    rows = list(qs)
    out = {"window_days": window_days, "resolved": len(rows),
           "pending": MLPrediction.objects.filter(status="pending", official=True).count(), "horizons": {}}
    for h in sorted({r.horizon for r in rows}):
        hr = [r for r in rows if r.horizon == h]
        ens = _metrics(hr, lambda r: [r.p_bearish, r.p_neutral, r.p_bullish])
        sig = [r for r in hr if r.signal != "NO_SIGNAL"]
        res = {"ensemble": {k: v for k, v in ens.items() if not k.startswith("_")},
               "signals": {
                   "count": len(sig), "coverage": len(sig) / len(hr),
                   "accuracy": float(np.mean([r.signal_correct for r in sig])) if sig else None,
                   "avg_net_return": float(np.mean([r.signal_net_return for r in sig])) if sig else None,
                   "win_rate": float(np.mean([r.signal_net_return > 0 for r in sig])) if sig else None,
               },
               "interval_coverage": float(np.mean([r.within_interval for r in hr])),
               "buy_hold_avg_return": float(np.mean([r.actual_return for r in hr])),
               "models": {}}
        names = hr[0].payload.get("per_model", {}).keys()
        for m in names:
            mm = _metrics(hr, lambda r, m=m: r.payload["per_model"][m])
            res["models"][m] = {k: v for k, v in mm.items() if not k.startswith("_")}
        by_symbol = {}
        for s in sorted({r.symbol for r in hr}):
            sr = [r for r in hr if r.symbol == s]
            ss = [r for r in sr if r.signal != "NO_SIGNAL"]
            by_symbol[s] = {"n": len(sr), "accuracy": float(np.mean([r.class_correct for r in sr])),
                            "signals": len(ss),
                            "signal_accuracy": float(np.mean([r.signal_correct for r in ss])) if ss else None}
        res["by_symbol"] = by_symbol
        out["horizons"][str(h)] = res
    return out


def log_performance():
    from forecasting.infrastructure.models import MLPerformanceLog
    for w in WINDOWS:
        perf = performance(w)
        for h, res in perf["horizons"].items():
            MLPerformanceLog.objects.create(model_version="live", model_name="ensemble", horizon=int(h),
                                            window_days=w, metrics={**res["ensemble"], "signals": res["signals"]})
            for m, mm in res["models"].items():
                MLPerformanceLog.objects.create(model_version="live", model_name=m, horizon=int(h),
                                                window_days=w, metrics=mm)


# ---------------------------------------------------------------- checks
def degradation(min_rows: int = 60) -> dict | None:
    """Is the live ensemble significantly worse than the base rates over the last 90 days?"""
    from forecasting.infrastructure.models import MLPrediction
    since = timezone.now().date() - pd.Timedelta(days=90)
    rows = list(MLPrediction.objects.filter(status="done", official=True, target_date__gte=since))
    if len(rows) < min_rows:
        return None
    m = _metrics(rows, lambda r: [r.p_bearish, r.p_neutral, r.p_bullish])
    daily = pd.Series(m["_ll_gain"], index=pd.to_datetime(m["_dates"])).groupby(level=0).mean()
    ci = block_bootstrap_mean(daily.to_numpy(), block=7)
    res = {"rows": len(rows), "live_log_loss_skill": m["log_loss_skill"], "gain_ci90": [ci["lo"], ci["hi"]]}
    res["degraded"] = ci["hi"] is not None and ci["hi"] < 0
    return res


def psi(ref: dict, values: np.ndarray) -> float:
    edges = np.array(ref["edges"])
    e = np.array(ref["share"])
    v = values[np.isfinite(values)]
    if len(v) < 10:
        return np.nan
    counts, _ = np.histogram(np.clip(v, edges[0], edges[-1]), bins=edges)
    a = counts / counts.sum()
    a, e = np.clip(a, 1e-4, None), np.clip(e, 1e-4, None)
    return float(np.sum((a - e) * np.log(a / e)))


def feature_drift(bundle, panel, days: int = 30, horizon: int = 7) -> dict:
    hb = bundle.horizons.get(horizon) or next(iter(bundle.horizons.values()))
    X = panel.X
    recent = X[X.index.get_level_values("date") > X.index.get_level_values("date").max() - pd.Timedelta(days=days)]
    scores = {c: psi(ref, recent[c].to_numpy(dtype=float)) for c, ref in hb.drift_reference.items() if c in recent}
    scores = {c: s for c, s in scores.items() if np.isfinite(s)}
    # unusual compared with the feature's own history of 30-day windows (fallback: fixed cut)
    limit = {c: (hb.drift_reference[c].get("psi_p95") or PSI_ALERT) for c in scores}
    drifted = {c: s for c, s in scores.items() if s > max(limit[c], PSI_ALERT)}
    return {"features": len(scores), "drifted": len(drifted),
            "share": len(drifted) / max(len(scores), 1),
            "top": dict(sorted(drifted.items(), key=lambda kv: -kv[1])[:10])}


def regime_change(panel) -> dict:
    reg = market_regime(panel.close).dropna()
    now, week = reg.iloc[-1], reg.iloc[-8] if len(reg) > 8 else reg.iloc[0]
    return {"current": now, "week_ago": week, "changed": now != week}


def run_checks(panel, bundle) -> dict:
    """All checks; records events; returns whether a retrain is warranted and why."""
    from forecasting.infrastructure.models import MLEvent
    reasons = []
    mv = champion()
    if mv is None or bundle is None:
        return {"retrain": True, "reasons": ["no champion model"]}
    age = age_days(mv)
    if age > RETRAIN_AFTER_DAYS:
        reasons.append(f"model data is {age} days old")
    deg = degradation()
    if deg and deg["degraded"]:
        reasons.append("live forecasts significantly worse than base rates (90 days)")
        event("degradation", "Live log loss worse than the base rates over 90 days", "critical", **deg)
    drift = feature_drift(bundle, panel)
    if drift["share"] > DRIFT_SHARE_ALERT:
        reasons.append(f"{drift['share']:.0%} of features drifted beyond their historical 95th percentile")
        event("drift", f"{drift['drifted']} of {drift['features']} features drifted", "warning", **drift)
    reg = regime_change(panel)
    recent = MLEvent.objects.filter(kind="regime_change", created_at__gte=timezone.now() - pd.Timedelta(days=7))
    if reg["changed"] and not recent.exists():
        event("regime_change", f"BTC market regime changed: {reg['week_ago']} -> {reg['current']}", "warning", **reg)
        if age > 14:
            reasons.append("market regime changed")
    return {"retrain": bool(reasons), "reasons": reasons, "age_days": age, "degradation": deg, "drift": drift,
            "regime": reg}

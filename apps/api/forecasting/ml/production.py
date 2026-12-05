"""Production bundle: train on all labelled data, predict the latest closed day.

The bundle for each horizon holds
  - base models trained on every labelled row (data up to the latest candle that has an
    outcome), the class width k, the HMM, the return-quantile models;
  - the stage 2 (stacker + calibrator + abstention threshold) learned from the
    experiment's *out-of-sample* stage-1 predictions (development folds + holdout);
  - the conformal margin for the return interval;
  - training feature distributions for drift monitoring;
  - the experiment's evaluation summary (shown next to every forecast).
"""

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from .backtest import (class_means, conformal_margin, design, fit_quantiles, predict_quantiles, regime_features,
                       usable_columns)
from .config import DATA_DIR, MARKET_ASSET, MAX_SHOWN_PROBABILITY, ROUND_TRIP_COST, ExperimentConfig
from .data.store import DataStore
from .ensemble import MetaModel
from .features import GROUPS, Panel
from .labels import BEAR, BULL, fit_width, forward_returns, make_labels, thresholds
from .metrics import CLASS_NAMES
from .models import fit_model, predict_proba

MODELS_DIR = DATA_DIR / "models"
DRIFT_BINS = 10


@dataclass
class HorizonBundle:
    horizon: int
    k: float
    columns: list
    group_columns: dict
    use_regime: bool
    models: dict
    prior: np.ndarray
    quantiles: list
    class_mean_z: np.ndarray
    meta: MetaModel
    margin: float
    trained_until: str
    drift_reference: dict
    summary: dict = field(default_factory=dict)


@dataclass
class Bundle:
    version: str
    created: str
    data_end: str
    config: dict
    horizons: dict  # h -> HorizonBundle
    report_tag: str

    def save(self) -> Path:
        d = MODELS_DIR / self.version
        d.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, d / "bundle.joblib", compress=3)
        return d

    @staticmethod
    def load(version: str) -> "Bundle":
        return joblib.load(MODELS_DIR / version / "bundle.joblib")


def _psi(edges, share, values) -> float:
    v = values[np.isfinite(values)]
    if len(v) < 10:
        return float("nan")
    counts, _ = np.histogram(np.clip(v, edges[0], edges[-1]), bins=edges)
    a, e = np.clip(counts / counts.sum(), 1e-4, None), np.clip(np.asarray(share), 1e-4, None)
    return float(np.sum((a - e) * np.log(a / e)))


def _drift_reference(X: pd.DataFrame, window_days: int = 30) -> dict:
    """Per feature: quantile bins of the training data and the 95th percentile of the PSI of
    historical 30-day windows against them. A recent window only counts as drift when it is
    more unusual than 95% of past windows (a fixed PSI cut would fire for every slow-moving
    feature, e.g. macro data, every day)."""
    dates = X.index.get_level_values("date")
    starts = pd.date_range(dates.min() + pd.Timedelta(days=365), dates.max() - pd.Timedelta(days=window_days),
                           freq=f"{window_days}D")
    ref = {}
    for c in X.columns:
        v = X[c].to_numpy(dtype=float)
        ok = np.isfinite(v)
        if ok.sum() < 200:
            continue
        edges = np.unique(np.quantile(v[ok], np.linspace(0, 1, DRIFT_BINS + 1)))
        if len(edges) < 3:
            continue
        counts, _ = np.histogram(v[ok], bins=edges)
        share = (counts / counts.sum()).tolist()
        hist = []
        for s0 in starts:
            m = np.asarray((dates >= s0) & (dates < s0 + pd.Timedelta(days=window_days)))
            psi = _psi(edges, share, v[m])
            if np.isfinite(psi):
                hist.append(psi)
        ref[c] = {"edges": edges.tolist(), "share": share,
                  "psi_p95": float(np.quantile(hist, 0.95)) if len(hist) >= 10 else None}
    return ref


def summarize(report_h: dict) -> dict:
    """The few numbers shown with every forecast: how this horizon did out of sample."""
    def pick(sec):
        if sec not in report_h:
            return None
        m = report_h[sec]["models"]["ensemble"]
        t = m["trading"]["long_short"]
        return {"rows": report_h[sec]["rows"], "accuracy": m["accuracy"], "balanced_accuracy": m["balanced_accuracy"],
                "directional_accuracy": m["directional_accuracy"], "log_loss_skill": m["log_loss_skill"],
                "brier_skill": m["brier_skill"], "signal_coverage": m["signals"]["coverage"],
                "signal_accuracy": m["signals"]["directional_accuracy"],
                "signal_avg_net_return": m["signals"]["avg_net_return"],
                "sharpe": t.get("strategy_sharpe"), "buy_hold_sharpe": t.get("buy_hold_sharpe"),
                "prior_accuracy": report_h[sec]["baselines"]["class_prior"]["accuracy"],
                "interval_coverage": m.get("return_forecast", {}).get("interval_coverage"),
                "p_value_vs_prior": m["log_loss_gain_ci"]["p_le_zero"]}
    return {"development": pick("development"), "holdout": pick("holdout"),
            "scored_period": report_h.get("scored_period"), "holdout_start": report_h.get("holdout_start")}


def train_bundle(panel: Panel, cfg: ExperimentConfig, materials: dict, report: dict, version: str) -> Bundle:
    horizons = {}
    for h in cfg.horizons:
        mat = materials[h]
        fr = forward_returns(panel.close, panel.vol, h)
        rows = panel.X.index.intersection(fr.index)
        fr = fr.loc[rows]
        last_labelled = rows.get_level_values("date").max()
        k = fit_width(fr["z"])
        regime = regime_features(panel, last_labelled) if mat["use_regime"] else None
        X = design(panel, rows, mat["columns"], regime)
        keep = usable_columns(X)
        X = X[keep]
        y = make_labels(fr, k).to_numpy()
        z = fr["z"].to_numpy()
        models = {m: fit_model(m, X, y) for m in mat["models"]}
        meta = MetaModel(mat["models"], h).fit(mat["probs"], mat["y"], mat["r"], mat["date"], mat["prior"])
        gcols = {g: [c for c in cols if c in keep] for g, cols in panel.groups.items()}
        if regime is not None:
            gcols["regime"] = [c for c in regime.columns if c in keep]
        horizons[h] = HorizonBundle(
            horizon=h, k=k, columns=keep, group_columns={g: c for g, c in gcols.items() if c},
            use_regime=mat["use_regime"], models=models, prior=np.bincount(y, minlength=3) / len(y),
            quantiles=fit_quantiles(X, z), class_mean_z=class_means(z, y), meta=meta,
            margin=conformal_margin(mat["q"], mat["z"]), trained_until=str(last_labelled.date()),
            drift_reference=_drift_reference(X), summary=summarize(report["horizons"][str(h)]))
    return Bundle(version=version, created=pd.Timestamp.utcnow().isoformat(timespec="seconds"),
                  data_end=str(panel.close.index.max().date()), config=asdict(cfg), horizons=horizons,
                  report_tag=cfg.tag)


def new_version(cfg: ExperimentConfig, data_end: str) -> str:
    h = hashlib.sha1(json.dumps(asdict(cfg), sort_keys=True, default=str).encode()).hexdigest()[:6]
    return f"4.{pd.Timestamp(data_end).strftime('%Y%m%d')}.{h}"


# ---------------------------------------------------------------- prediction
def _confidence(p_top: float, theta, signal: int, dq: float) -> str:
    if dq < 0.6:
        return "insufficient_data"
    if signal == 0:
        return "low"
    return "high" if theta is not None and p_top >= theta + 0.06 else "medium"


def data_quality(row: pd.Series, group_columns: dict, freshness: dict) -> dict:
    """Share of each feature group available for this row, and an overall score in [0, 1]
    that is also lowered when a source feeding the model is stale."""
    groups = {g: float(row[cols].notna().mean()) for g, cols in group_columns.items() if cols}
    score = float(np.mean(list(groups.values()))) if groups else 0.0
    stale = [s for s, st in freshness.items() if st in ("stale", "missing")]
    score *= max(0.5, 1 - 0.05 * len(stale))
    return {"score": round(score, 3), "groups": {g: round(v, 3) for g, v in groups.items()}, "stale_sources": stale}


def _drivers(hb: HorizonBundle, X: pd.DataFrame, top: int = 8) -> list:
    """Local feature contributions (LightGBM SHAP values) toward BULLISH minus BEARISH."""
    m = hb.models.get("lightgbm")
    if m is None:
        return []
    contrib = m.predict(X.to_numpy(dtype=float), pred_contrib=True)
    n = X.shape[1] + 1
    c = np.asarray(contrib)[0]
    bull, bear = c[BULL * n:BULL * n + n - 1], c[BEAR * n:BEAR * n + n - 1]
    score = bull - bear
    group_of = {col: g for g, cols in hb.group_columns.items() for col in cols}
    order = np.argsort(-np.abs(score))[:top]
    return [{"feature": X.columns[i], "group": group_of.get(X.columns[i], "other"),
             "value": None if pd.isna(X.iat[0, i]) else float(X.iat[0, i]), "impact": float(score[i])}
            for i in order if abs(score[i]) > 0]


def predict_latest(bundle: Bundle, panel: Panel, freshness=None, approved: set | None = None) -> list[dict]:
    """`freshness(symbol) -> {series: state}` (optional) feeds the data-quality score.
    Horizons not in `approved` (failed the release gate) are served as base rates only."""
    freshness = freshness or (lambda symbol: {})
    out = []
    last_date = panel.close.index.max()
    regimes = {}
    for hb in bundle.horizons.values():
        if hb.use_regime and hb.trained_until not in regimes:
            regimes[hb.trained_until] = regime_features(panel, pd.Timestamp(hb.trained_until))
    for asset in panel.candles:
        key = (last_date, asset)
        if key not in panel.X.index:
            continue
        price = float(panel.close.at[last_date, asset])
        sigma_d = float(panel.vol.at[last_date, asset])
        for h, hb in bundle.horizons.items():
            regime = regimes.get(hb.trained_until) if hb.use_regime else None
            rows = pd.MultiIndex.from_tuples([key], names=["date", "asset"])
            X = design(panel, rows, [c for c in hb.columns if not c.startswith("hmm_")], regime)
            X = X.reindex(columns=hb.columns)
            probs = {m: predict_proba(mod, X) for m, mod in hb.models.items()}
            prior = hb.prior[None, :]
            ok = approved is None or h in approved
            if ok:
                p = hb.meta.predict(probs, prior)[0]
                signal = int(hb.meta.signals(p[None, :])[0])
            else:
                p, signal = hb.prior.copy(), 0
            sigma_h = sigma_d * np.sqrt(h)
            q = predict_quantiles(hb.quantiles, X)[0]
            lo, hi = sigma_h * (q[0] - hb.margin), sigma_h * (q[2] + hb.margin)
            exp_log = sigma_h * float(p @ hb.class_mean_z)
            tau = thresholds(sigma_h, hb.k)
            dq = data_quality(X.iloc[0], hb.group_columns, freshness(asset))
            theta = hb.meta.threshold.get("theta")
            top = int(p.argmax())
            out.append({
                "symbol": asset, "horizon": h, "base_date": str(last_date.date()),
                "decision_time": (last_date + pd.Timedelta(days=1)).isoformat(),
                "expires_at": (last_date + pd.Timedelta(days=1 + h)).isoformat(),
                "target_date": str((last_date + pd.Timedelta(days=h)).date()),
                "base_price": price,
                "probabilities": {CLASS_NAMES[i]: round(float(min(p[i], MAX_SHOWN_PROBABILITY)), 4) for i in range(3)},
                "predicted_class": CLASS_NAMES[top],
                "signal": {1: "BULLISH", -1: "BEARISH", 0: "NO_SIGNAL"}[signal],
                "threshold": theta,
                "confidence": _confidence(float(p[top]), theta, signal, dq["score"]) if ok else "low",
                "approved": ok,
                "expected_return": float(np.expm1(exp_log)),
                "return_interval": {"level": 0.8, "low": float(np.expm1(lo)), "high": float(np.expm1(hi))},
                "price_interval": {"low": price * float(np.exp(lo)), "high": price * float(np.exp(hi))},
                "class_threshold_return": tau,
                "data_quality": dq,
                "per_model": {m: [round(float(v), 4) for v in pr[0]] for m, pr in probs.items()},
                "prior": [round(float(v), 4) for v in hb.prior],
                "drivers": _drivers(hb, X) if ok else [],
                "model_version": bundle.version,
                "evaluation": hb.summary,
                "stage2": {"calibration": hb.meta.calibration_choice.get("chosen"),
                           "prior_blend": hb.meta.calibration_choice.get("prior_blend"),
                           "weights": hb.meta.stacker.weights() if hb.meta.stacker else {}},
            })
    return out


def btc_influence(panel: Panel, asset: str) -> dict | None:
    if asset == MARKET_ASSET:
        return None
    r = np.log(panel.close[[asset, MARKET_ASSET]]).diff().dropna()
    if len(r) < 120:
        return None
    w = r.tail(90)
    beta = float(w[asset].cov(w[MARKET_ASSET]) / w[MARKET_ASSET].var())
    corr90, corr30 = float(w[asset].corr(w[MARKET_ASSET])), float(r.tail(30)[asset].corr(r.tail(30)[MARKET_ASSET]))
    return {"beta_90d": beta, "corr_90d": corr90, "corr_30d": corr30, "r2_90d": corr90 ** 2,
            "btc_ret_7d": float(np.expm1(np.log(panel.close[MARKET_ASSET]).diff(7).iloc[-1]))}


def asset_context(panel: Panel, asset: str, store: DataStore | None = None) -> dict:
    """Plain-language inputs for the analysis page (values only, no forecasting)."""
    X = panel.X.xs(asset, level="asset")
    last = X.iloc[-1]
    def g(c):
        v = last.get(c)
        return None if v is None or pd.isna(v) else float(v)
    tech = {k: g(k) for k in ("rsi_14", "stoch_rsi_14", "macd_hist", "px_ema20", "px_ema50", "px_ema100", "px_ema200",
                              "adx", "di_spread", "bb_pos", "bb_width", "atr_14", "vwap_dist_20", "poc_dist_90",
                              "obv_slope_20", "vol_30", "vol_pctile_365", "mom_z_30")}
    deriv = {k: g(k) for k in ("funding_1d", "funding_7d", "funding_z_90", "basis_1d", "basis_7d", "oi_chg_1",
                               "oi_chg_7", "oi_chg_30", "fut_taker_buy_7", "fut_spot_volume_z_180", "oi_to_volume_z_180")}
    senti = {k: g(k) for k in ("fng", "fng_chg_7", "fng_dev_30")}
    store = store or DataStore()
    for name in ("long_short", "open_interest"):
        df = store.load(name, asset)
        if df is not None and not df.empty:
            lastrow = df.sort_values("ts").iloc[-1]
            if name == "long_short":
                deriv["long_short_ratio"] = float(lastrow["long_short_ratio"])
            else:
                deriv["binance_oi_usd"] = float(lastrow["oi_usd"])
    news = store.load("news", "headlines")
    if news is not None and not news.empty:
        recent = news[news["ts"] >= news["ts"].max() - pd.Timedelta(days=3)]
        mine = recent[recent["symbols"].fillna("").str.split(",").apply(lambda s: asset in s)]
        senti["news_3d_count"] = int(len(mine))
        senti["news_3d_score"] = float(mine["score"].mean()) if len(mine) else None
        senti["market_news_3d_score"] = float(recent["score"].mean()) if len(recent) else None
        senti["headlines"] = [{"title": t, "score": float(s), "time": str(ts), "feed": f}
                              for t, s, ts, f in mine.sort_values("ts", ascending=False)
                              .head(6)[["title", "score", "ts", "feed"]].itertuples(index=False)]
    c = panel.close[asset].dropna()
    s50, s200 = c.rolling(50).mean().iloc[-1], c.rolling(200).mean().iloc[-1]
    price = c.iloc[-1]
    trend = ("uptrend" if price > s200 and s50 > s200 else "downtrend" if price < s200 and s50 < s200
             else "sideways")
    from .metrics import market_regime
    return {"technical": tech, "derivatives": deriv, "sentiment": senti, "trend": trend,
            "market_regime": market_regime(panel.close).iloc[-1], "btc_influence": btc_influence(panel, asset),
            "groups": {g: GROUPS[g][0] for g in GROUPS}}

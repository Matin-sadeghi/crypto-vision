"""Experiment runner: purged walk-forward on the development period, a second stage
learned only from earlier folds, and one final score on the untouched holdout.

Stage 1 (every fold k):   base models trained on dates <= train_end(k) predict fold k.
Stage 2 (folds k >= W):   stacker, calibrator and abstention threshold are learned from
                          stage-1 predictions of folds < k only, then applied to fold k.
Holdout:                  base models retrained on the whole development period, stage 2
                          learned from all development folds, holdout scored once.

Every model (and the ensemble) goes through the identical stage 2, so comparisons are
like for like. Baselines are scored on exactly the same rows.
"""

import json
import logging
import time
import warnings
from dataclasses import asdict

import numpy as np
import pandas as pd

from .config import DATA_DIR, MARKET_ASSET, ROUND_TRIP_COST, ExperimentConfig
from .cv import split_holdout, walk_forward
from .ensemble import MetaModel, log_loss
from .features import Panel, build_panel
from .labels import BEAR, BULL, NEUTRAL, fit_width, forward_returns, make_labels
from .metrics import (block_bootstrap_mean, classification, directional, holm, market_regime, selective,
                      simulate, strip)
from .models import RegimeHMM, fit_model, predict_proba

logger = logging.getLogger(__name__)
QUANTILES = (0.1, 0.5, 0.9)
INTERVAL_LEVEL = 0.8
MIN_FEATURE_COVERAGE = 0.2


# ---------------------------------------------------------------- shared building blocks
def regime_features(panel: Panel, train_end: pd.Timestamp) -> pd.DataFrame:
    """HMM regime probabilities by date, from an HMM fit on dates <= train_end only."""
    obs = RegimeHMM.observations(panel.close[MARKET_ASSET].dropna())
    hmm = RegimeHMM().fit(obs[obs.index <= train_end])
    return hmm.filtered(obs)


def design(panel: Panel, rows: pd.MultiIndex, cols: list[str], regime: pd.DataFrame | None) -> pd.DataFrame:
    X = panel.X.loc[rows, cols]
    if regime is not None:
        reg = regime.reindex(rows.get_level_values("date"))
        reg.index = rows
        X = pd.concat([X, reg], axis=1)
    return X


def usable_columns(X: pd.DataFrame) -> list[str]:
    cov = X.notna().mean()
    return cov[cov >= MIN_FEATURE_COVERAGE].index.tolist()


def fit_quantiles(X: pd.DataFrame, z: np.ndarray):
    from lightgbm import LGBMRegressor
    zc = np.clip(z, -6, 6)
    out = []
    for q in QUANTILES:
        m = LGBMRegressor(objective="quantile", alpha=q, n_estimators=200, learning_rate=0.03, num_leaves=15,
                          max_depth=4, min_child_samples=150, subsample=0.7, subsample_freq=1,
                          colsample_bytree=0.5, reg_lambda=10, verbose=-1, n_jobs=4, random_state=7)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            m.fit(X.to_numpy(dtype=float), zc)
        out.append(m)
    return out


def predict_quantiles(models, X: pd.DataFrame) -> np.ndarray:
    q = np.column_stack([m.predict(X.to_numpy(dtype=float)) for m in models])
    return np.sort(q, axis=1)  # no crossing


def conformal_margin(q: np.ndarray, z: np.ndarray, level: float = INTERVAL_LEVEL) -> float:
    s = np.maximum(q[:, 0] - z, z - q[:, 2])
    n = len(s)
    return float(np.quantile(s, min(1.0, level * (1 + 1 / n))))


def class_means(z: np.ndarray, y: np.ndarray) -> np.ndarray:
    return np.array([float(np.mean(z[y == c])) if (y == c).any() else 0.0 for c in range(3)])


def fit_stage1(panel, rows_train, cols, regime, fr, k, models):
    Xtr = design(panel, rows_train, cols, regime)
    keep = usable_columns(Xtr)
    Xtr = Xtr[keep]
    ytr = make_labels(fr.loc[rows_train], k).to_numpy()
    ztr = fr.loc[rows_train, "z"].to_numpy()
    fitted = {m: fit_model(m, Xtr, ytr) for m in models}
    prior = np.bincount(ytr, minlength=3) / len(ytr)
    return {"models": fitted, "columns": keep, "prior": prior, "quantiles": fit_quantiles(Xtr, ztr),
            "class_mean_z": class_means(ztr, ytr)}


def predict_stage1(stage1, panel, rows, cols, regime) -> dict:
    X = design(panel, rows, cols, regime)[stage1["columns"]]
    return {"probs": {m: predict_proba(mod, X) for m, mod in stage1["models"].items()},
            "q": predict_quantiles(stage1["quantiles"], X)}


def _cat(blocks: list[dict], key: str):
    if isinstance(blocks[0][key], dict):
        return {m: np.concatenate([b[key][m] for b in blocks]) for m in blocks[0][key]}
    return np.concatenate([b[key] for b in blocks])


# ---------------------------------------------------------------- one horizon
def run_horizon(panel: Panel, h: int, cfg: ExperimentConfig, regimes: pd.Series) -> tuple[dict, pd.DataFrame]:
    t0 = time.time()
    fr = forward_returns(panel.close, panel.vol, h)
    rows_all = panel.X.index.intersection(fr.index)
    fr = fr.loc[rows_all]
    dates = rows_all.get_level_values("date")
    last_date = panel.close.index.max()
    dev, hold, holdout_start = split_holdout(dates, last_date, h, cfg.holdout_days)
    use_regime = "regime" not in cfg.exclude_groups and (cfg.feature_groups is None or "regime" in cfg.feature_groups)
    groups = None if cfg.feature_groups is None else [g for g in cfg.feature_groups if g != "regime"]
    cols = panel.columns(groups, cfg.exclude_groups)

    folds = walk_forward(dates[dev].unique(), h, cfg.first_test_date, cfg.fold_days, cfg.embargo_days)
    models = list(cfg.models)
    blocks = []
    import hashlib
    import joblib
    key = hashlib.sha1(json.dumps([h, models, cols, use_regime, cfg.first_test_date, cfg.fold_days,
                                   cfg.embargo_days, cfg.holdout_days, str(last_date), len(rows_all)]).encode()).hexdigest()[:16]
    cache = DATA_DIR / "cache" / f"stage1_{key}.joblib"
    if cache.exists():
        blocks = joblib.load(cache)
        folds = []
    for f in folds:
        tr = rows_all[dev & np.asarray(dates <= f.train_end)]
        te = rows_all[dev & np.asarray((dates >= f.test_start) & (dates <= f.test_end))]
        if len(tr) < 500 or len(te) == 0:
            continue
        k = fit_width(fr.loc[tr, "z"])
        regime = regime_features(panel, f.train_end) if use_regime else None
        s1 = fit_stage1(panel, tr, cols, regime, fr, k, models)
        pr = predict_stage1(s1, panel, te, cols, regime)
        blocks.append({
            "fold": np.full(len(te), f.index), "date": te.get_level_values("date").to_numpy(),
            "asset": te.get_level_values("asset").to_numpy(),
            "y": make_labels(fr.loc[te], k).to_numpy(), "r": fr.loc[te, "r"].to_numpy(),
            "z": fr.loc[te, "z"].to_numpy(), "sigma": fr.loc[te, "sigma"].to_numpy(),
            "k": np.full(len(te), k), "prior": np.tile(s1["prior"], (len(te), 1)),
            "probs": pr["probs"], "q": pr["q"], "cmz": np.tile(s1["class_mean_z"], (len(te), 1)),
            "meta": {"fold": f.index, "train_end": str(f.train_end.date()), "test_start": str(f.test_start.date()),
                     "test_end": str(f.test_end.date()), "train_rows": int(len(tr)), "test_rows": int(len(te)),
                     "k": k, "features": len(s1["columns"])},
        })
        logger.info("h=%d fold %d done (%d train / %d test) %.0fs", h, f.index, len(tr), len(te), time.time() - t0)

    if not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(blocks, cache)
    if len(blocks) <= cfg.warmup_folds:
        raise RuntimeError(f"h={h}: only {len(blocks)} folds; need more than {cfg.warmup_folds}")

    # ---- stage 2 on folds >= warmup, learned from earlier folds only
    variants = ["ensemble"] + models
    scored = {v: [] for v in variants}
    stage2_info = []
    for i in range(cfg.warmup_folds, len(blocks)):
        prior_b, cur = blocks[:i], blocks[i]
        P = {k_: _cat(prior_b, k_) for k_ in ("probs", "y", "r", "date", "q", "z", "prior")}
        for v in variants:
            ms = models if v == "ensemble" else [v]
            meta = MetaModel(ms, h).fit({m: P["probs"][m] for m in ms}, P["y"], P["r"], P["date"], P["prior"])
            p = meta.predict({m: cur["probs"][m] for m in ms}, cur["prior"])
            scored[v].append({"p": p, "d": meta.signals(p)})
            if v == "ensemble":
                margin = conformal_margin(P["q"], P["z"])
                stage2_info.append({"fold": int(cur["meta"]["fold"]), "weights": meta.stacker.weights(),
                                    "calibration": meta.calibration_choice["chosen"],
                                    "prior_blend": meta.calibration_choice["prior_blend"],
                                    "theta": meta.threshold.get("theta"), "margin": margin})
                cur["margin"] = np.full(len(cur["y"]), margin)
    S = blocks[cfg.warmup_folds:]
    base = {k_: _cat(S, k_) for k_ in ("date", "asset", "y", "r", "z", "sigma", "prior", "q", "cmz", "margin", "k")}
    out = {v: {"p": np.concatenate([s["p"] for s in scored[v]]), "d": np.concatenate([s["d"] for s in scored[v]])}
           for v in variants}

    report = {"horizon": h, "folds": [b["meta"] for b in blocks], "warmup_folds": cfg.warmup_folds,
              "stage2": stage2_info, "holdout_start": str(holdout_start.date()),
              "scored_period": [str(pd.Timestamp(base["date"].min()).date()),
                                str(pd.Timestamp(base["date"].max()).date())]}
    report["development"] = evaluate(panel, h, base, out, regimes)

    oos = pd.DataFrame({"date": base["date"], "asset": base["asset"], "horizon": h, "y": base["y"],
                        "r": base["r"], "sigma": base["sigma"],
                        "p_bear": out["ensemble"]["p"][:, BEAR], "p_neutral": out["ensemble"]["p"][:, NEUTRAL],
                        "p_bull": out["ensemble"]["p"][:, BULL], "signal": out["ensemble"]["d"],
                        "q10": base["sigma"] * (base["q"][:, 0] - base["margin"]),
                        "q90": base["sigma"] * (base["q"][:, 2] + base["margin"]), "set": "development"})

    # ---- final holdout: one shot
    if cfg.score_holdout and hold.any():
        dev_rows = rows_all[dev]
        hold_rows = rows_all[hold]
        k = fit_width(fr.loc[dev_rows, "z"])
        regime = regime_features(panel, dates[dev].max()) if use_regime else None
        s1 = fit_stage1(panel, dev_rows, cols, regime, fr, k, models)
        pr = predict_stage1(s1, panel, hold_rows, cols, regime)
        A = {k_: _cat(blocks, k_) for k_ in ("probs", "y", "r", "date", "q", "z", "prior")}
        H = {"date": hold_rows.get_level_values("date").to_numpy(), "asset": hold_rows.get_level_values("asset").to_numpy(),
             "y": make_labels(fr.loc[hold_rows], k).to_numpy(), "r": fr.loc[hold_rows, "r"].to_numpy(),
             "z": fr.loc[hold_rows, "z"].to_numpy(), "sigma": fr.loc[hold_rows, "sigma"].to_numpy(),
             "prior": np.tile(s1["prior"], (len(hold_rows), 1)), "q": pr["q"],
             "cmz": np.tile(s1["class_mean_z"], (len(hold_rows), 1)),
             "margin": np.full(len(hold_rows), conformal_margin(A["q"], A["z"])), "k": np.full(len(hold_rows), k)}
        hout = {}
        for v in variants:
            ms = models if v == "ensemble" else [v]
            meta = MetaModel(ms, h).fit({m: A["probs"][m] for m in ms}, A["y"], A["r"], A["date"], A["prior"])
            p = meta.predict({m: pr["probs"][m] for m in ms}, H["prior"])
            hout[v] = {"p": p, "d": meta.signals(p)}
            if v == "ensemble":
                report["holdout_stage2"] = {"weights": meta.stacker.weights(),
                                            "calibration": meta.calibration_choice,
                                            "threshold": {k_: v_ for k_, v_ in meta.threshold.items() if k_ != "table"},
                                            "threshold_table": meta.threshold.get("table")}
        report["holdout"] = evaluate(panel, h, H, hout, regimes)
        oos = pd.concat([oos, pd.DataFrame({
            "date": H["date"], "asset": H["asset"], "horizon": h, "y": H["y"], "r": H["r"], "sigma": H["sigma"],
            "p_bear": hout["ensemble"]["p"][:, BEAR], "p_neutral": hout["ensemble"]["p"][:, NEUTRAL],
            "p_bull": hout["ensemble"]["p"][:, BULL], "signal": hout["ensemble"]["d"],
            "q10": H["sigma"] * (H["q"][:, 0] - H["margin"]), "q90": H["sigma"] * (H["q"][:, 2] + H["margin"]),
            "set": "holdout"})], ignore_index=True)
    # out-of-sample stage-1 predictions (development folds + holdout) for the production stage 2
    material = {k_: _cat(blocks, k_) for k_ in ("probs", "y", "r", "date", "q", "z", "prior")}
    if cfg.score_holdout and hold.any():
        material = {
            "probs": {m: np.concatenate([material["probs"][m], pr["probs"][m]]) for m in models},
            "y": np.concatenate([material["y"], H["y"]]), "r": np.concatenate([material["r"], H["r"]]),
            "date": np.concatenate([material["date"], H["date"]]), "q": np.vstack([material["q"], H["q"]]),
            "z": np.concatenate([material["z"], H["z"]]), "prior": np.vstack([material["prior"], H["prior"]])}
    material.update({"models": models, "columns": cols, "use_regime": use_regime})
    report["seconds"] = round(time.time() - t0, 1)
    return report, oos, material


# ---------------------------------------------------------------- evaluation of one row set
def _persistence(panel: Panel, B: dict, h: int) -> np.ndarray:
    """Baseline: the class of the *past* h-day move, with the same thresholds."""
    past = np.log(panel.close / panel.close.shift(h)).stack(future_stack=True)
    past.index.names = ["date", "asset"]
    idx = pd.MultiIndex.from_arrays([pd.DatetimeIndex(B["date"]), B["asset"]], names=["date", "asset"])
    pr = past.reindex(idx).to_numpy()
    tau = np.maximum(B["k"] * B["sigma"], ROUND_TRIP_COST)
    return np.where(pr > tau, BULL, np.where(pr < -tau, BEAR, NEUTRAL))


def evaluate(panel: Panel, h: int, B: dict, out: dict, regimes: pd.Series) -> dict:
    y, r = B["y"], B["r"]
    prior = B["prior"]
    res = {"rows": int(len(y)), "dates": int(len(np.unique(B["date"]))), "models": {}, "baselines": {}}
    dates = pd.DatetimeIndex(B["date"])

    def trading(d):
        rows = pd.DataFrame({"date": dates, "asset": B["asset"], "d": d})
        return {"long_short": simulate(rows, panel.close, h), "long_only": simulate(rows, panel.close, h, long_only=True)}

    for v, o in out.items():
        p, d = o["p"], o["d"]
        m = classification(p, y, prior)
        m["directional_accuracy"] = directional(p, r)
        m["signals"] = selective(d, y, r, ROUND_TRIP_COST)
        # bootstrap: daily average log-loss improvement over the prior
        ll_m = -np.log(np.clip(p[np.arange(len(y)), y], 1e-6, 1))
        ll_b = -np.log(np.clip(prior[np.arange(len(y)), y], 1e-6, 1))
        daily = pd.Series(ll_b - ll_m, index=dates).groupby(level=0).mean()
        m["log_loss_gain_ci"] = block_bootstrap_mean(daily.to_numpy(), block=max(2 * h, 10))
        m["trading"] = trading(d) if v == "ensemble" else {"long_short": _short(simulate(
            pd.DataFrame({"date": dates, "asset": B["asset"], "d": d}), panel.close, h))}
        res["models"][v] = m

    # expected return and interval quality (ensemble)
    pe = out["ensemble"]["p"]
    exp_r = B["sigma"] * (pe * B["cmz"]).sum(axis=1)
    lo = B["sigma"] * (B["q"][:, 0] - B["margin"])
    hi = B["sigma"] * (B["q"][:, 2] + B["margin"])
    res["models"]["ensemble"]["return_forecast"] = {
        "interval_level": INTERVAL_LEVEL,
        "interval_coverage": float(((r >= lo) & (r <= hi)).mean()),
        "interval_mean_width": float(np.mean(hi - lo)),
        "expected_return_mae": float(np.mean(np.abs(exp_r - r))),
        "zero_forecast_mae": float(np.mean(np.abs(r))),
        "expected_return_corr": float(np.corrcoef(exp_r, r)[0, 1]) if np.std(exp_r) > 0 else 0.0,
    }

    # baselines on the same rows
    majority = np.eye(3)[prior.argmax(axis=1)] * 0.97 + 0.01
    mb = classification(np.clip(majority, 1e-6, 1), y, prior)
    mb["directional_accuracy"] = float((r > 0).mean()) if prior[0, BULL] >= prior[0, BEAR] else float((r < 0).mean())
    res["baselines"]["majority_class"] = _short(mb)
    pc = classification(prior, y, prior)
    pc["directional_accuracy"] = mb["directional_accuracy"]
    res["baselines"]["class_prior"] = _short(pc)
    rng = np.random.default_rng(0)
    rand = np.array([rng.choice(3, p=pr) for pr in prior])
    res["baselines"]["random_guess"] = {
        "accuracy": float((rand == y).mean()),
        "balanced_accuracy": float(np.mean([(rand[y == c] == c).mean() for c in range(3) if (y == c).any()])),
        "directional_accuracy": 0.5,
    }
    pers = _persistence(panel, B, h)
    ok = ~np.isnan(pers.astype(float))
    pers_p = np.clip(np.eye(3)[pers.astype(int)], 1e-6, 1)
    pm = classification(pers_p[ok], y[ok])
    pd_ = np.where(pers == BULL, 1, np.where(pers == BEAR, -1, 0))
    pm["signals"] = selective(pd_, y, r, ROUND_TRIP_COST)
    pm["trading"] = {"long_short": _short(simulate(pd.DataFrame({"date": dates, "asset": B["asset"], "d": pd_}),
                                                   panel.close, h))}
    res["baselines"]["persistence_momentum"] = _short(pm)
    bh = res["models"]["ensemble"]["trading"]["long_short"]
    res["baselines"]["buy_and_hold"] = {k: bh.get(k) for k in
                                        ("buy_hold_total_return", "buy_hold_cagr", "buy_hold_sharpe",
                                         "buy_hold_max_drawdown")}

    # breakdowns for the ensemble and the prior
    reg = regimes.reindex(dates).to_numpy()
    res["by_regime"] = _breakdown(reg, out, B)
    res["by_year"] = _breakdown(dates.year.astype(str).to_numpy(), out, B)
    res["by_asset"] = _breakdown(np.asarray(B["asset"]), out, B)
    from .metrics import calibration_curve
    res["calibration_curve"] = calibration_curve(pe, y)
    return res


def _short(m: dict) -> dict:
    drop = {"equity", "buy_hold_equity", "confusion_matrix", "per_class"}
    return {k: v for k, v in m.items() if k not in drop}


def _breakdown(keys: np.ndarray, out: dict, B: dict) -> dict:
    res = {}
    y, r, prior = B["y"], B["r"], B["prior"]
    for key in pd.unique(keys):
        if key is None or (isinstance(key, float) and np.isnan(key)):
            continue
        m = keys == key
        if m.sum() < 30:
            continue
        row = {"rows": int(m.sum()), "class_distribution": {
            "BEARISH": float((y[m] == BEAR).mean()), "NEUTRAL": float((y[m] == NEUTRAL).mean()),
            "BULLISH": float((y[m] == BULL).mean())}, "models": {}}
        for v, o in out.items():
            p = o["p"][m]
            ll, llb = log_loss(p, y[m]), log_loss(prior[m], y[m])
            s = selective(o["d"][m], y[m], r[m], ROUND_TRIP_COST)
            row["models"][v] = {"accuracy": float((p.argmax(1) == y[m]).mean()),
                                "log_loss_skill": 1 - ll / llb, "directional_accuracy": directional(p, r[m]),
                                "signal_coverage": s["coverage"], "signal_accuracy": s["directional_accuracy"],
                                "signal_avg_net_return": s["avg_net_return"]}
        row["prior_accuracy"] = float((prior[m].argmax(1) == y[m]).mean())
        res[str(key)] = row
    return res


# ---------------------------------------------------------------- full experiment
def run_experiment(cfg: ExperimentConfig, panel: Panel | None = None, save: bool = True,
                   materials: dict | None = None) -> dict:
    """Runs every horizon; if `materials` is a dict it receives each horizon's out-of-sample
    stage-1 predictions (used to fit the production stage 2)."""
    panel = panel or build_panel(assets=cfg.assets)
    regimes = market_regime(panel.close)
    report = {"config": asdict(cfg), "created": pd.Timestamp.utcnow().isoformat(timespec="seconds"),
              "data_end": str(panel.close.index.max().date()),
              "features": {g: len(c) for g, c in panel.groups.items()
                           if (cfg.feature_groups is None or g in cfg.feature_groups) and g not in cfg.exclude_groups},
              "horizons": {}}
    oos_frames = []
    for h in cfg.horizons:
        rep, oos, mat = run_horizon(panel, h, cfg, regimes)
        if materials is not None:
            materials[h] = mat
        report["horizons"][str(h)] = rep
        oos_frames.append(oos)

    # multiple-testing correction across every (model, horizon) "beats the prior" claim
    pv = {f"{v}@{h}": rep["development"]["models"][v]["log_loss_gain_ci"]["p_le_zero"]
          for h, rep in report["horizons"].items() for v in rep["development"]["models"]}
    report["holm_adjusted_p"] = holm(pv)
    report = strip(report)
    if save:
        out_dir = DATA_DIR / "experiments" / cfg.tag
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "report.json").write_text(json.dumps(report, indent=1, default=str))
        pd.concat(oos_frames, ignore_index=True).to_parquet(out_dir / "oos_predictions.parquet", index=False)
    return report

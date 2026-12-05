"""Ablation and redundancy analysis, on the development period only (the final holdout
is never used to decide which features to keep).

  ablation    re-run the walk-forward with each feature group removed; the change in
              out-of-sample log loss (per-date block bootstrap CI) says what the group adds.
  redundancy  pairs of features that carry the same information (|Spearman rho| >= 0.9).
"""

import json
from dataclasses import replace

import numpy as np
import pandas as pd

from .backtest import run_horizon
from .config import DATA_DIR, ExperimentConfig
from .features import Panel, build_panel
from .metrics import block_bootstrap_mean, market_regime, strip


def _row_ll(oos: pd.DataFrame) -> pd.Series:
    p = oos[["p_bear", "p_neutral", "p_bull"]].to_numpy()
    ll = -np.log(np.clip(p[np.arange(len(p)), oos["y"].to_numpy().astype(int)], 1e-6, 1))
    return pd.Series(ll, index=pd.MultiIndex.from_arrays([oos["date"], oos["asset"]]))


def ablation(panel: Panel | None = None, h: int = 7, models=("logreg", "lightgbm"),
             groups: list[str] | None = None, tag: str = "ablation") -> dict:
    panel = panel or build_panel()
    regimes = market_regime(panel.close)
    base_cfg = ExperimentConfig(horizons=(h,), models=tuple(models), score_holdout=False, exclude_groups=(),
                                tag=tag)
    groups = groups or list(panel.groups) + ["regime"]
    ref_rep, ref_oos, _ = run_horizon(panel, h, base_cfg, regimes)
    ref_ll = _row_ll(ref_oos[ref_oos["set"] == "development"])

    def summary(rep):
        m = rep["development"]["models"]["ensemble"]
        return {"log_loss": m["log_loss"], "log_loss_skill": m["log_loss_skill"],
                "directional_accuracy": m["directional_accuracy"], "balanced_accuracy": m["balanced_accuracy"],
                "signal_coverage": m["signals"]["coverage"], "signal_avg_net_return": m["signals"]["avg_net_return"]}

    out = {"horizon": h, "models": list(models), "reference": summary(ref_rep), "groups": {}}
    for g in groups:
        cfg = replace(base_cfg, exclude_groups=(g,))
        rep, oos, _ = run_horizon(panel, h, cfg, regimes)
        ll = _row_ll(oos[oos["set"] == "development"]).reindex(ref_ll.index)
        # positive = removing the group made the forecasts worse = the group helps
        daily = (ll - ref_ll).groupby(level=0).mean().dropna()
        ci = block_bootstrap_mean(daily.to_numpy(), block=max(2 * h, 10))
        s = summary(rep)
        out["groups"][g] = {**s, "delta_log_loss_when_removed": ci["mean"], "ci90": [ci["lo"], ci["hi"]],
                            "verdict": ("helps" if ci["lo"] is not None and ci["lo"] > 0 else
                                        "hurts" if ci["hi"] is not None and ci["hi"] < 0 else "no clear effect")}
    out["redundancy"] = redundancy(panel)
    out = strip(out)
    d = DATA_DIR / "experiments" / tag
    d.mkdir(parents=True, exist_ok=True)
    (d / "ablation.json").write_text(json.dumps(out, indent=1, default=str))
    return out


def redundancy(panel: Panel, threshold: float = 0.9, sample: int = 8000) -> list[dict]:
    X = panel.X
    X = X.sample(min(sample, len(X)), random_state=0) if len(X) > sample else X
    rho = X.rank().corr()
    group_of = {c: g for g, cols in panel.groups.items() for c in cols}
    pairs = []
    cols = rho.columns
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            v = rho.iat[i, j]
            if pd.notna(v) and abs(v) >= threshold:
                pairs.append({"a": cols[i], "b": cols[j], "rho": float(v),
                              "group_a": group_of.get(cols[i]), "group_b": group_of.get(cols[j])})
    return sorted(pairs, key=lambda p: -abs(p["rho"]))

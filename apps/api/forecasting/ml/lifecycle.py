"""Model registry and champion / challenger.

A new bundle is always registered as a *candidate*.

  (A) per horizon: the horizon is *approved* only if its holdout log-loss skill is
      >= -ABS_TOLERANCE (not worse than the historical base rates). An unapproved horizon
      still exists in the bundle but is served as base rates only, with no signal.
  (B) the candidate replaces the champion only if it approves at least one horizon and its
      average holdout and development skill (unapproved horizons counted as 0, i.e. base
      rates) are not lower than the champion's by more than REL_TOLERANCE.
Otherwise it is *rejected* and the champion stays. Every decision is stored with its numbers.
"""

import logging

import numpy as np
import pandas as pd
from django.db import transaction
from django.utils import timezone

from .backtest import run_experiment
from .config import ExperimentConfig, PRIMARY_HORIZON
from .features import build_panel
from .production import Bundle, new_version, train_bundle

logger = logging.getLogger(__name__)
ABS_TOLERANCE = 0.005
REL_TOLERANCE = 0.003


def champion():
    from forecasting.infrastructure.models import MLModelVersion
    return MLModelVersion.objects.filter(status="champion").order_by("-promoted_at").first()


def load_champion_bundle() -> Bundle | None:
    ch = champion()
    if ch is None:
        return None
    try:
        return Bundle.load(ch.version)
    except FileNotFoundError:
        event("missing_artifact", f"Champion {ch.version} has no bundle on disk", "critical")
        return None


def event(kind: str, message: str, severity: str = "info", **details):
    from forecasting.infrastructure.models import MLEvent
    from .metrics import strip
    MLEvent.objects.create(kind=kind, message=message, severity=severity, details=strip(details))
    logger.log(logging.WARNING if severity != "info" else logging.INFO, "%s: %s", kind, message)


def train_candidate(cfg: ExperimentConfig | None = None, panel=None) -> "MLModelVersion":  # noqa: F821
    from forecasting.infrastructure.models import MLModelVersion
    panel = panel or build_panel()
    data_end = str(panel.close.index.max().date())
    cfg = cfg or ExperimentConfig()
    version = new_version(cfg, data_end)
    cfg.tag = f"model_{version}"
    materials = {}
    report = run_experiment(cfg, panel, materials=materials)
    bundle = train_bundle(panel, cfg, materials, report, version)
    bundle.save()
    summary = {str(h): hb.summary for h, hb in bundle.horizons.items()}
    mv, _ = MLModelVersion.objects.update_or_create(
        version=version, defaults={"status": "candidate", "data_end": data_end, "config": bundle.config,
                                   "summary": summary, "report_tag": cfg.tag})
    event("trained", f"Trained candidate {version}", version=version)
    return mv


def _horizon_skill(summary: dict, section: str) -> dict:
    return {h: float(v[section]["log_loss_skill"]) for h, v in summary.items()
            if v and v.get(section) and v[section].get("log_loss_skill") is not None}


def approved_horizons(mv) -> set[int]:
    if mv is None:
        return set()
    return {int(h) for h in (mv.decision or {}).get("approved_horizons", [])}


def decide(candidate) -> dict:
    """Promote or reject `candidate` against the current champion. Returns the decision."""
    cur = champion()
    if cur is not None and cur.pk == candidate.pk:
        cur = None
    hold = _horizon_skill(candidate.summary, "holdout")
    dev = _horizon_skill(candidate.summary, "development")
    approved = sorted(int(h) for h, v in hold.items() if v >= -ABS_TOLERANCE)

    def served(skills):  # unapproved horizons are served as base rates: skill 0
        return [skills.get(h, 0.0) if int(h) in approved else 0.0 for h in hold]

    decision = {"candidate": candidate.version, "candidate_holdout_skill": hold,
                "candidate_development_skill": dev, "approved_horizons": approved,
                "unapproved_horizons": sorted(int(h) for h in hold if int(h) not in approved),
                "abs_tolerance": ABS_TOLERANCE, "champion": cur.version if cur else None}
    reasons = []
    if not approved:
        reasons.append(f"no horizon has holdout log-loss skill >= -{ABS_TOLERANCE}")
    if cur is not None:
        ch_hold = _horizon_skill(cur.summary, "holdout")
        ch_dev = _horizon_skill(cur.summary, "development")
        ch_ok = approved_horizons(cur)
        ch_served = [ch_hold.get(h, 0.0) if int(h) in ch_ok else 0.0 for h in ch_hold]
        ch_served_dev = [ch_dev.get(h, 0.0) if int(h) in ch_ok else 0.0 for h in ch_dev]
        decision.update({"champion_holdout_skill": ch_hold, "champion_development_skill": ch_dev})
        if ch_served and np.mean(served(hold)) < np.mean(ch_served) - REL_TOLERANCE:
            reasons.append("average served holdout skill lower than the champion's")
        if ch_served_dev and np.mean(served(dev)) < np.mean(ch_served_dev) - REL_TOLERANCE:
            reasons.append("average served development skill lower than the champion's")
    decision["promoted"] = not reasons
    decision["reasons"] = reasons
    now = timezone.now()
    with transaction.atomic():
        if not reasons:
            if cur is not None:
                cur.status, cur.retired_at = "retired", now
                cur.save(update_fields=["status", "retired_at"])
            candidate.status, candidate.promoted_at = "champion", now
        else:
            candidate.status = "rejected"
        candidate.decision = decision
        candidate.save(update_fields=["status", "promoted_at", "decision"])
    if reasons:
        event("rejected", f"Candidate {candidate.version} rejected; champion "
              f"{cur.version if cur else '(none)'} kept: " + "; ".join(reasons), "warning", **decision)
    else:
        event("promoted", f"{candidate.version} promoted to champion; approved horizons {approved}, "
              f"base rates only for {decision['unapproved_horizons']}", **decision)
    return decision


def primary_summary(version_summary: dict) -> dict | None:
    return version_summary.get(str(PRIMARY_HORIZON))


def age_days(mv) -> int:
    return int((pd.Timestamp(timezone.now().date()) - pd.Timestamp(mv.data_end)).days)

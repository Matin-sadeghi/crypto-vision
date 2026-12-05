import json

from django.core.management.base import BaseCommand

from forecasting.ml.backtest import run_experiment
from forecasting.ml.config import ExperimentConfig


class Command(BaseCommand):
    help = "Walk-forward experiment (+ one-shot holdout score). Writes data/experiments/<tag>/report.json."

    def add_arguments(self, parser):
        parser.add_argument("--tag", default="main")
        parser.add_argument("--horizons", default="1,3,7,14")
        parser.add_argument("--models", default="logreg,random_forest,lightgbm,xgboost,catboost")
        parser.add_argument("--exclude", default="cycle")
        parser.add_argument("--no-holdout", action="store_true")

    def handle(self, *args, tag, horizons, models, exclude, no_holdout, **opts):
        cfg = ExperimentConfig(horizons=tuple(int(h) for h in horizons.split(",")), models=tuple(models.split(",")),
                               exclude_groups=tuple(g for g in exclude.split(",") if g), tag=tag,
                               score_holdout=not no_holdout)
        rep = run_experiment(cfg)
        for h, r in rep["horizons"].items():
            for sec in ("development", "holdout"):
                if sec in r:
                    m = r[sec]["models"]["ensemble"]
                    self.stdout.write(f"h={h:>2} {sec:11} acc={m['accuracy']:.3f} bal={m['balanced_accuracy']:.3f} "
                                      f"LL-skill={m['log_loss_skill']:+.4f} dir={m['directional_accuracy']:.3f} "
                                      f"signals={m['signals']['coverage']:.1%}")
        self.stdout.write(json.dumps(rep["holm_adjusted_p"]))

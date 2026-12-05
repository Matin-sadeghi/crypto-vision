from django.core.management.base import BaseCommand

from forecasting.ml.ablation import ablation


class Command(BaseCommand):
    help = "Remove each feature group in turn (development period only) and measure the effect."

    def add_arguments(self, parser):
        parser.add_argument("--horizon", type=int, default=7)
        parser.add_argument("--models", default="logreg,lightgbm")
        parser.add_argument("--tag", default="ablation")

    def handle(self, *args, horizon, models, tag, **opts):
        out = ablation(h=horizon, models=tuple(models.split(",")), tag=tag)
        ref = out["reference"]
        self.stdout.write(f"reference LL-skill={ref['log_loss_skill']:+.4f}")
        for g, r in sorted(out["groups"].items(), key=lambda kv: -(kv[1]["delta_log_loss_when_removed"] or 0)):
            self.stdout.write(f"  -{g:12} dLL={r['delta_log_loss_when_removed']:+.5f} CI={r['ci90']} {r['verdict']}")

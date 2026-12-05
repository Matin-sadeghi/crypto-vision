import json

from django.core.management.base import BaseCommand

from forecasting.ml.features import build_panel
from forecasting.ml.lifecycle import load_champion_bundle
from forecasting.ml.monitoring import log_performance, resolve, run_checks


class Command(BaseCommand):
    help = "Score expired predictions, log live performance, run drift / degradation / regime checks."

    def handle(self, *args, **opts):
        self.stdout.write(f"resolved {resolve()} prediction(s)")
        log_performance()
        checks = run_checks(build_panel(), load_champion_bundle())
        self.stdout.write(json.dumps(checks, indent=1, default=str))

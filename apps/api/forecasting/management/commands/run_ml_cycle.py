import json

from django.core.management.base import BaseCommand

from forecasting.ml.service import daily_cycle


class Command(BaseCommand):
    help = "Daily: collect data, score expired forecasts, check health, retrain if needed, forecast."

    def add_arguments(self, parser):
        parser.add_argument("--no-collect", action="store_true")
        parser.add_argument("--no-retrain", action="store_true")

    def handle(self, *args, no_collect, no_retrain, **opts):
        out = daily_cycle(collect=not no_collect, allow_retrain=not no_retrain)
        self.stdout.write(json.dumps(out, indent=1, default=str))

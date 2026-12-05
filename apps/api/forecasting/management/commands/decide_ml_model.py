import json

from django.core.management.base import BaseCommand

from forecasting.infrastructure.models import MLModelVersion
from forecasting.ml.lifecycle import decide


class Command(BaseCommand):
    help = "Re-run the release decision for a registered model version (e.g. after the gate rules change)."

    def add_arguments(self, parser):
        parser.add_argument("version")

    def handle(self, *args, version, **opts):
        self.stdout.write(json.dumps(decide(MLModelVersion.objects.get(version=version)), indent=1, default=str))

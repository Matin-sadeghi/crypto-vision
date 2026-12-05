from django.core.management.base import BaseCommand

from forecasting.ml.service import predict_and_store


class Command(BaseCommand):
    help = "Store today's forecasts from the champion model."

    def handle(self, *args, **opts):
        self.stdout.write(str(predict_and_store()))

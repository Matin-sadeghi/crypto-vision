import csv
from datetime import date

from django.core.management.base import BaseCommand, CommandError

from forecasting.domain.entities import PredictionRecord
from forecasting.infrastructure.repositories import DjangoForecastRepository

LEGACY_VERSION = "1.0"


class Command(BaseCommand):
    help = "Import predictions.csv from the old terminal crypto_predictor.py (7-day UP/DOWN calls)."

    def add_arguments(self, parser):
        parser.add_argument("csv_path")

    def handle(self, *args, csv_path, **options):
        try:
            with open(csv_path, newline="") as fh:
                rows = list(csv.DictReader(fh))
        except OSError as exc:
            raise CommandError(str(exc)) from exc

        records = []
        for row in rows:
            base_date, target_date = date.fromisoformat(row["base_date"]), date.fromisoformat(row["target_date"])
            records.append(PredictionRecord(
                symbol=row["symbol"].upper(),
                horizon=(target_date - base_date).days,
                base_date=base_date,
                base_price=float(row["base_price"]),
                target_date=target_date,
                prob_up=float(row["prob_up"]),
                direction=row["prediction"].upper(),
                median_price=None, low_price=None, high_price=None,
                model_version=LEGACY_VERSION,
            ))
        DjangoForecastRepository().save_predictions(records)
        self.stdout.write(self.style.SUCCESS(
            f"Imported {len(records)} prediction(s) as model v{LEGACY_VERSION}; "
            "they are scored automatically once their target date closes."
        ))

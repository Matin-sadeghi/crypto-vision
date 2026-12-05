from dataclasses import asdict
from datetime import date

from django.db import IntegrityError

from forecasting.domain.entities import PredictionRecord

from .models import ForecastSnapshot, Prediction

_FIELDS = [f for f in PredictionRecord.__dataclass_fields__ if f != "id"]


def _to_entity(row: Prediction) -> PredictionRecord:
    return PredictionRecord(id=row.pk, **{f: getattr(row, f) for f in _FIELDS})


class DjangoForecastRepository:
    def get_snapshot(self, symbol: str, base_date: date, model_version: str) -> dict | None:
        row = ForecastSnapshot.objects.filter(
            symbol=symbol, base_date=base_date, model_version=model_version
        ).first()
        return row.payload if row else None

    def save_snapshot(self, symbol: str, base_date: date, model_version: str, payload: dict) -> None:
        ForecastSnapshot.objects.update_or_create(
            symbol=symbol, base_date=base_date, model_version=model_version,
            defaults={"payload": payload},
        )

    def save_predictions(self, records: list[PredictionRecord]) -> None:
        for record in records:
            data = asdict(record)
            data.pop("id")
            key = {k: data.pop(k) for k in ("symbol", "horizon", "base_date", "model_version")}
            # One official call per coin, day and horizon: the first one stands. A newer
            # model version must not add a second (possibly luckier) call for the same day.
            if Prediction.objects.filter(
                symbol=key["symbol"], horizon=key["horizon"], base_date=key["base_date"]
            ).exclude(model_version=key["model_version"]).exists():
                continue
            try:
                Prediction.objects.get_or_create(**key, defaults=data)
            except IntegrityError:  # saved concurrently by another request
                pass

    def list_predictions(self, symbol: str | None = None) -> list[PredictionRecord]:
        qs = Prediction.objects.all()
        if symbol:
            qs = qs.filter(symbol=symbol)
        return [_to_entity(row) for row in qs]

    def update_prediction(self, record: PredictionRecord) -> None:
        Prediction.objects.filter(pk=record.id).update(
            status=record.status,
            actual_price=record.actual_price,
            actual_change_pct=record.actual_change_pct,
            correct=record.correct,
            within_band=record.within_band,
        )

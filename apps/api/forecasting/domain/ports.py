from datetime import date
from typing import Protocol

import pandas as pd

from forecasting.domain.entities import PredictionRecord


class MarketDataProvider(Protocol):
    def daily_candles(self, symbol: str) -> pd.DataFrame:
        """Closed daily candles, oldest first: date, open, high, low, close, volume."""
        ...


class Forecaster(Protocol):
    version: str
    horizons: tuple[int, ...]

    def run(self, candles: pd.DataFrame, market: pd.DataFrame | None) -> dict:
        ...

    def chart_history(self, candles: pd.DataFrame) -> list[dict]:
        ...

    def technicals(self, candles: pd.DataFrame) -> list[dict]:
        ...


class ForecastRepository(Protocol):
    def get_snapshot(self, symbol: str, base_date: date, model_version: str) -> dict | None:
        ...

    def save_snapshot(self, symbol: str, base_date: date, model_version: str, payload: dict) -> None:
        ...

    def save_predictions(self, records: list[PredictionRecord]) -> None:
        ...

    def list_predictions(self, symbol: str | None = None) -> list[PredictionRecord]:
        ...

    def update_prediction(self, record: PredictionRecord) -> None:
        ...

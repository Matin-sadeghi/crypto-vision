import threading
from collections import defaultdict
from datetime import date, datetime, timezone

from forecasting.application.catalog import MARKET_SYMBOL, get_asset
from forecasting.application.use_cases.market_overview import market_summary
from forecasting.domain.entities import PredictionRecord
from forecasting.domain.ports import Forecaster, ForecastRepository, MarketDataProvider

# One computation per coin at a time inside this process; others wait and reuse it.
_locks: dict[str, threading.Lock] = defaultdict(threading.Lock)


def _records(symbol: str, payload: dict) -> list[PredictionRecord]:
    base_date = date.fromisoformat(payload["base_date"])
    return [
        PredictionRecord(
            symbol=symbol,
            horizon=h["horizon"],
            base_date=base_date,
            base_price=payload["base_price"],
            target_date=date.fromisoformat(h["target_date"]),
            prob_up=h["prob_up"],
            direction=h["direction"],
            median_price=h["prices"]["p50"],
            low_price=h["prices"]["p10"],
            high_price=h["prices"]["p90"],
            model_version=payload["model_version"],
        )
        for h in payload["horizons"]
    ]


class GetForecastUseCase:
    def __init__(self, provider: MarketDataProvider, repo: ForecastRepository, forecaster: Forecaster):
        self.provider = provider
        self.repo = repo
        self.forecaster = forecaster

    def forecast_payload(self, symbol: str, candles=None) -> dict:
        """The model part of a forecast, computed once per closed day and stored."""
        candles = candles if candles is not None else self.provider.daily_candles(symbol)
        base_date = candles["date"].iloc[-1].date()
        version = self.forecaster.version

        payload = self.repo.get_snapshot(symbol, base_date, version)
        if payload is not None:
            return payload
        with _locks[symbol]:
            payload = self.repo.get_snapshot(symbol, base_date, version)
            if payload is not None:
                return payload
            market = None if symbol == MARKET_SYMBOL else self.provider.daily_candles(MARKET_SYMBOL)
            payload = self.forecaster.run(candles, market)
            payload["generated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            self.repo.save_snapshot(symbol, base_date, version, payload)
            self.repo.save_predictions(_records(symbol, payload))
        return payload

    def execute(self, symbol: str) -> dict:
        asset = get_asset(symbol)
        candles = self.provider.daily_candles(asset.symbol)
        payload = self.forecast_payload(asset.symbol, candles)
        return {
            "symbol": asset.symbol,
            "name": asset.name,
            "market": market_summary(asset.symbol, asset.name, candles),
            "history": self.forecaster.chart_history(candles),
            "technicals": self.forecaster.technicals(candles),
            **payload,
        }

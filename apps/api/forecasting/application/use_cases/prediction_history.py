from collections import defaultdict
from dataclasses import asdict

from forecasting.application.catalog import get_asset
from forecasting.application.errors import MarketDataUnavailableError
from forecasting.domain.entities import PredictionRecord
from forecasting.domain.ports import ForecastRepository, MarketDataProvider


def _score(rows: list[PredictionRecord]) -> dict:
    done = [r for r in rows if r.status == "done"]
    called = [r for r in done if r.direction != "NEUTRAL"]
    banded = [r for r in done if r.within_band is not None]
    return {
        "total": len(rows),
        "resolved": len(done),
        "pending": len(rows) - len(done),
        "directional": len(called),
        "correct": sum(1 for r in called if r.correct),
        "accuracy": (sum(1 for r in called if r.correct) / len(called)) if called else None,
        "band_hits": sum(1 for r in banded if r.within_band),
        "band_coverage": (sum(1 for r in banded if r.within_band) / len(banded)) if banded else None,
    }


class PredictionHistoryUseCase:
    """Lists saved forecasts and scores the ones whose target date has closed."""

    def __init__(self, provider: MarketDataProvider, repo: ForecastRepository):
        self.provider = provider
        self.repo = repo

    def resolve_pending(self, symbol: str | None = None) -> int:
        rows = [r for r in self.repo.list_predictions(symbol) if r.status == "pending"]
        candles_by_symbol: dict = {}
        resolved = 0
        for r in rows:
            if r.symbol not in candles_by_symbol:
                try:
                    df = self.provider.daily_candles(r.symbol)
                    candles_by_symbol[r.symbol] = dict(zip(df["date"].dt.date, df["close"]))
                except MarketDataUnavailableError:
                    candles_by_symbol[r.symbol] = None
            closes = candles_by_symbol[r.symbol]
            if not closes or r.target_date not in closes:
                continue
            actual = float(closes[r.target_date])
            change = actual / r.base_price - 1
            r.status = "done"
            r.actual_price = actual
            r.actual_change_pct = round(change * 100, 3)
            r.correct = None if r.direction == "NEUTRAL" else (change > 0) == (r.direction == "UP")
            if r.low_price is not None and r.high_price is not None:
                r.within_band = r.low_price <= actual <= r.high_price
            self.repo.update_prediction(r)
            resolved += 1
        return resolved

    def execute(self, symbol: str | None = None) -> dict:
        if symbol:
            symbol = get_asset(symbol).symbol
        self.resolve_pending(symbol)
        rows = self.repo.list_predictions(symbol)

        by_horizon, by_symbol = defaultdict(list), defaultdict(list)
        for r in rows:
            by_horizon[r.horizon].append(r)
            by_symbol[r.symbol].append(r)

        def as_dict(r: PredictionRecord) -> dict:
            d = asdict(r)
            d["base_date"] = r.base_date.isoformat()
            d["target_date"] = r.target_date.isoformat()
            return d

        return {
            "summary": _score(rows),
            "by_horizon": [{"horizon": h, **_score(v)} for h, v in sorted(by_horizon.items())],
            "by_symbol": [{"symbol": s, **_score(v)} for s, v in sorted(by_symbol.items())],
            "predictions": [as_dict(r) for r in rows],
        }

from concurrent.futures import ThreadPoolExecutor

import numpy as np

from forecasting.application.catalog import supported_assets
from forecasting.application.errors import MarketDataUnavailableError
from forecasting.domain.ports import MarketDataProvider

SPARKLINE_DAYS = 30


def _pct(close, n):
    return float(close.iloc[-1] / close.iloc[-1 - n] - 1) if len(close) > n else None


def market_summary(symbol: str, name: str, candles) -> dict:
    close = candles["close"]
    last_year = candles.tail(365)
    daily = np.log(close).diff()
    return {
        "symbol": symbol,
        "name": name,
        "date": candles["date"].iloc[-1].strftime("%Y-%m-%d"),
        "price": float(close.iloc[-1]),
        "change_1d": _pct(close, 1),
        "change_7d": _pct(close, 7),
        "change_30d": _pct(close, 30),
        "change_365d": _pct(close, 365),
        "high_52w": float(last_year["high"].max()),
        "low_52w": float(last_year["low"].min()),
        "volume_1d": float(candles["volume"].iloc[-1] * close.iloc[-1]),
        "volatility_30d": float(daily.tail(30).std() * np.sqrt(365)),
        "sparkline": [
            {"date": d.strftime("%Y-%m-%d"), "close": float(c)}
            for d, c in zip(candles["date"].tail(SPARKLINE_DAYS), close.tail(SPARKLINE_DAYS))
        ],
    }


class MarketOverviewUseCase:
    def __init__(self, provider: MarketDataProvider):
        self.provider = provider

    def execute(self) -> list[dict]:
        assets = supported_assets()

        def load(asset):
            try:
                return market_summary(asset.symbol, asset.name, self.provider.daily_candles(asset.symbol))
            except MarketDataUnavailableError as exc:
                return {"symbol": asset.symbol, "name": asset.name, "error": str(exc)}

        with ThreadPoolExecutor(max_workers=len(assets)) as pool:
            return list(pool.map(load, assets))

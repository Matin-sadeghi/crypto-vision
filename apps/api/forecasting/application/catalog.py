from django.conf import settings

from forecasting.application.errors import UnknownSymbolError
from forecasting.domain.entities import Asset

DEFAULT_ASSETS = [
    ("BTC", "Bitcoin"),
    ("ETH", "Ethereum"),
    ("BNB", "BNB"),
    ("SOL", "Solana"),
    ("XRP", "XRP"),
    ("ADA", "Cardano"),
    ("DOGE", "Dogecoin"),
    ("AVAX", "Avalanche"),
]

MARKET_SYMBOL = "BTC"  # used as market context for every other coin


def supported_assets() -> list[Asset]:
    pairs = getattr(settings, "FORECAST_ASSETS", DEFAULT_ASSETS)
    return [Asset(symbol=s, name=n) for s, n in pairs]


def get_asset(symbol: str) -> Asset:
    symbol = symbol.strip().upper()
    for asset in supported_assets():
        if asset.symbol == symbol:
            return asset
    raise UnknownSymbolError(f"{symbol} is not a supported asset.")

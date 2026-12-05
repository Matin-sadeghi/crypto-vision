"""Daily candles from public exchange APIs (Binance first, KuCoin as fallback)."""

import logging
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests
from django.core.cache import cache

from forecasting.application.errors import MarketDataUnavailableError

logger = logging.getLogger(__name__)

# (connect, read) seconds: a source that cannot be reached should fail fast.
REQUEST_TIMEOUT = (4, 20)
CANDLE_CACHE_SECONDS = 10 * 60
# All the history the exchanges have (back to 2017 for BTC/ETH): in a walk-forward test on
# identical days, the longer history cut the worst-case error and helped every horizon >= 3d.
DEFAULT_HISTORY_DAYS = 4000
COLUMNS = ["date", "open", "high", "low", "close", "volume"]


def _fetch_binance(symbol: str, days: int) -> pd.DataFrame:
    url = "https://data-api.binance.vision/api/v3/klines"
    frames, end_time = [], None
    while sum(len(f) for f in frames) < days:
        params = {"symbol": f"{symbol}USDT", "interval": "1d", "limit": 1000}
        if end_time is not None:
            params["endTime"] = end_time
        r = requests.get(url, params=params, timeout=REQUEST_TIMEOUT)
        r.raise_for_status()
        rows = r.json()
        if not rows:
            break
        df = pd.DataFrame(rows).iloc[:, :7]
        df.columns = ["open_time", "open", "high", "low", "close", "volume", "close_time"]
        frames.append(df)
        if len(rows) < 1000:
            break
        end_time = int(df["open_time"].min()) - 1
    if not frames:
        return pd.DataFrame(columns=COLUMNS + ["close_time"])
    df = pd.concat(frames)
    df["date"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
    df["close_time"] = pd.to_datetime(df["close_time"], unit="ms", utc=True)
    return df[COLUMNS + ["close_time"]]


def _fetch_kucoin(symbol: str, days: int) -> pd.DataFrame:
    url = "https://api.kucoin.com/api/v1/market/candles"
    frames = []
    end_at = int(datetime.now(timezone.utc).timestamp())
    while sum(len(f) for f in frames) < days:
        start_at = end_at - 1500 * 86400
        r = requests.get(
            url,
            params={"type": "1day", "symbol": f"{symbol}-USDT", "startAt": start_at, "endAt": end_at},
            timeout=REQUEST_TIMEOUT,
        )
        r.raise_for_status()
        rows = r.json().get("data") or []
        if not rows:
            break
        # KuCoin: [time, open, close, high, low, volume, turnover], newest first
        df = pd.DataFrame(rows, columns=["t", "open", "close", "high", "low", "volume", "turnover"])
        frames.append(df)
        oldest = int(df["t"].astype(int).min())
        if oldest > start_at + 86400:  # listing date reached
            break
        end_at = oldest - 1
    if not frames:
        return pd.DataFrame(columns=COLUMNS + ["close_time"])
    df = pd.concat(frames)
    df["date"] = pd.to_datetime(df["t"].astype(int), unit="s", utc=True)
    df["close_time"] = df["date"] + timedelta(days=1) - timedelta(milliseconds=1)
    return df[COLUMNS + ["close_time"]]


SOURCES = (("binance", _fetch_binance), ("kucoin", _fetch_kucoin))


def _clean(df: pd.DataFrame) -> pd.DataFrame:
    for c in ["open", "high", "low", "close", "volume"]:
        df[c] = df[c].astype(float)
    now = datetime.now(timezone.utc)
    df = df[df["close_time"] < now]  # only fully closed days
    df = df.sort_values("date").drop_duplicates("date").reset_index(drop=True)
    df["date"] = df["date"].dt.tz_localize(None).dt.normalize()
    return df[COLUMNS]


class ExchangeMarketDataProvider:
    """Fetches closed daily candles, oldest first, with a short cache."""

    def __init__(self, history_days: int = DEFAULT_HISTORY_DAYS):
        self.history_days = history_days

    def daily_candles(self, symbol: str) -> pd.DataFrame:
        key = f"forecasting:candles:{symbol}:{self.history_days}"
        cached = cache.get(key)
        if cached is not None:
            return cached.copy()

        errors = []
        preferred = cache.get("forecasting:preferred-source")
        sources = sorted(SOURCES, key=lambda s: s[0] != preferred)
        for name, fetch in sources:
            try:
                df = _clean(fetch(symbol, self.history_days))
                if df.empty:
                    raise ValueError("no data")
                cache.set(key, df, CANDLE_CACHE_SECONDS)
                cache.set("forecasting:preferred-source", name, 60 * 60)
                return df.copy()
            except Exception as exc:  # try the next source
                logger.warning("candles %s from %s failed: %s", symbol, name, exc)
                errors.append(f"{name}: {exc}")
        raise MarketDataUnavailableError(f"Could not download {symbol}: " + " | ".join(errors))

"""Collectors for every external data source. Each returns a frame with `ts`, `available_at`
and value columns, or raises. Nothing is ever filled in: a missing source stays missing.

Point-in-time rules (`available_at`):
  candles / klines         at the close of the bar
  funding rate             at the funding time
  Binance futures stats    at the end of the period
  Fear & Greed             one day after its date (published once a day)
  FRED                     the observation date + a per-series publication lag
  CoinMetrics (on-chain)   one day after the day it describes, + 6 h ("flash" data)
"""

import logging
import time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from io import StringIO

import numpy as np
import pandas as pd
import requests

from .store import utcnow

logger = logging.getLogger(__name__)
TIMEOUT = (5, 30)
HEADERS = {"User-Agent": "crypto-vision-research/4.0"}

INTERVAL_MS = {"15m": 900_000, "1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}


def _get(url: str, params: dict | None = None, retries: int = 3):
    last = None
    for attempt in range(retries):
        try:
            r = requests.get(url, params=params, timeout=TIMEOUT, headers=HEADERS)
            if r.status_code == 429:
                time.sleep(5 * (attempt + 1))
                continue
            r.raise_for_status()
            return r
        except requests.RequestException as exc:
            last = exc
            time.sleep(1.5 * (attempt + 1))
    raise last or RuntimeError(f"GET {url} failed")


def _ms(ts: pd.Timestamp) -> int:
    return int(pd.Timestamp(ts).value // 1_000_000)


# ---------------------------------------------------------------- spot candles
def binance_klines(symbol: str, interval: str, start: pd.Timestamp, futures: bool = False) -> pd.DataFrame:
    """Binance klines from `start` to now (paged forward). Includes taker-buy volume."""
    url = ("https://fapi.binance.com/fapi/v1/klines" if futures
           else "https://data-api.binance.vision/api/v3/klines")
    step = INTERVAL_MS[interval]
    start_ms, rows = _ms(start), []
    now_ms = _ms(utcnow())
    while start_ms < now_ms:
        batch = _get(url, {"symbol": f"{symbol}USDT", "interval": interval,
                           "startTime": start_ms, "limit": 1000 if not futures else 1500}).json()
        if not batch:
            break
        rows.extend(batch)
        start_ms = int(batch[-1][0]) + step
        if len(batch) < 500:
            break
    if not rows:
        raise ValueError("no rows")
    df = pd.DataFrame(rows).iloc[:, :11]
    df.columns = ["open_time", "open", "high", "low", "close", "volume", "close_time",
                  "quote_volume", "trades", "taker_buy_base", "taker_buy_quote"]
    out = pd.DataFrame({
        "ts": pd.to_datetime(df["open_time"], unit="ms"),
        "available_at": pd.to_datetime(df["close_time"].astype("int64") + 1, unit="ms"),
    })
    for c in ["open", "high", "low", "close", "volume", "quote_volume", "taker_buy_base"]:
        out[c] = df[c].astype(float)
    out["trades"] = df["trades"].astype(float)
    return out


def bybit_klines(symbol: str, interval: str, start: pd.Timestamp) -> pd.DataFrame:
    iv = {"15m": "15", "1h": "60", "4h": "240", "1d": "D"}[interval]
    step = INTERVAL_MS[interval]
    end_ms, start_ms, rows = _ms(utcnow()), _ms(start), []
    while end_ms > start_ms:
        res = _get("https://api.bybit.com/v5/market/kline",
                   {"category": "spot", "symbol": f"{symbol}USDT", "interval": iv,
                    "start": start_ms, "end": end_ms, "limit": 1000}).json()
        batch = (res.get("result") or {}).get("list") or []
        if not batch:
            break
        rows.extend(batch)
        oldest = min(int(b[0]) for b in batch)
        end_ms = oldest - step
        if len(batch) < 1000:
            break
    if not rows:
        raise ValueError("no rows")
    df = pd.DataFrame(rows, columns=["t", "open", "high", "low", "close", "volume", "turnover"])
    t = pd.to_datetime(df["t"].astype("int64"), unit="ms")
    out = pd.DataFrame({"ts": t, "available_at": t + pd.Timedelta(milliseconds=step)})
    for c in ["open", "high", "low", "close", "volume"]:
        out[c] = df[c].astype(float)
    out["quote_volume"] = df["turnover"].astype(float)
    return out


def okx_klines(symbol: str, interval: str, start: pd.Timestamp) -> pd.DataFrame:
    bar = {"15m": "15m", "1h": "1H", "4h": "4Hutc", "1d": "1Dutc"}[interval]
    step = INTERVAL_MS[interval]
    after, start_ms, rows = None, _ms(start), []
    while True:
        params = {"instId": f"{symbol}-USDT", "bar": bar, "limit": 100}
        if after:
            params["after"] = after
        batch = _get("https://www.okx.com/api/v5/market/history-candles", params).json().get("data") or []
        if not batch:
            break
        rows.extend(batch)
        oldest = min(int(b[0]) for b in batch)
        if oldest <= start_ms:
            break
        after = oldest
        time.sleep(0.12)
    if not rows:
        raise ValueError("no rows")
    df = pd.DataFrame([r[:7] for r in rows], columns=["t", "open", "high", "low", "close", "volume", "vq"])
    t = pd.to_datetime(df["t"].astype("int64"), unit="ms")
    out = pd.DataFrame({"ts": t, "available_at": t + pd.Timedelta(milliseconds=step)})
    for c in ["open", "high", "low", "close", "volume"]:
        out[c] = df[c].astype(float)
    out["quote_volume"] = df["vq"].astype(float)
    return out[out["ts"] >= start]


SPOT_SOURCES = (("binance", binance_klines), ("bybit", bybit_klines), ("okx", okx_klines))


def only_closed(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["available_at"] <= utcnow()].reset_index(drop=True)


# ---------------------------------------------------------------- derivatives
def binance_funding(symbol: str, start: pd.Timestamp) -> pd.DataFrame:
    start_ms, rows = _ms(start), []
    while True:
        batch = _get("https://fapi.binance.com/fapi/v1/fundingRate",
                     {"symbol": f"{symbol}USDT", "startTime": start_ms, "limit": 1000}).json()
        if not batch:
            break
        rows.extend(batch)
        start_ms = int(batch[-1]["fundingTime"]) + 1
        if len(batch) < 1000:
            break
    if not rows:
        raise ValueError("no rows")
    df = pd.DataFrame(rows)
    t = pd.to_datetime(df["fundingTime"].astype("int64"), unit="ms")
    return pd.DataFrame({"ts": t, "available_at": t, "funding_rate": df["fundingRate"].astype(float)})


def binance_premium_index(symbol: str, start: pd.Timestamp) -> pd.DataFrame:
    """Daily perp-vs-index premium (a basis proxy), history back to the perp listing."""
    start_ms, rows = _ms(start), []
    while True:
        batch = _get("https://fapi.binance.com/fapi/v1/premiumIndexKlines",
                     {"symbol": f"{symbol}USDT", "interval": "1d", "startTime": start_ms,
                      "limit": 1500}).json()
        if not batch:
            break
        rows.extend(batch)
        start_ms = int(batch[-1][0]) + INTERVAL_MS["1d"]
        if len(batch) < 1500:
            break
    if not rows:
        raise ValueError("no rows")
    df = pd.DataFrame(rows).iloc[:, :7]
    df.columns = ["open_time", "open", "high", "low", "close", "v", "close_time"]
    return pd.DataFrame({
        "ts": pd.to_datetime(df["open_time"], unit="ms"),
        "available_at": pd.to_datetime(df["close_time"].astype("int64") + 1, unit="ms"),
        "premium_close": df["close"].astype(float),
        "premium_high": df["high"].astype(float),
        "premium_low": df["low"].astype(float),
    })


def binance_futures_stats(symbol: str) -> dict[str, pd.DataFrame]:
    """OI, long/short account ratio, taker ratio. Binance only serves the last 30 days,
    so these are collected forward from now on and cannot be backtested yet."""
    base = "https://fapi.binance.com/futures/data/"
    out = {}
    day = pd.Timedelta(days=1)
    oi = _get(base + "openInterestHist", {"symbol": f"{symbol}USDT", "period": "1d", "limit": 30}).json()
    if oi:
        t = pd.to_datetime([int(r["timestamp"]) for r in oi], unit="ms")
        out["open_interest"] = pd.DataFrame({
            "ts": t, "available_at": t + day,
            "oi": [float(r["sumOpenInterest"]) for r in oi],
            "oi_usd": [float(r["sumOpenInterestValue"]) for r in oi]})
    ls = _get(base + "globalLongShortAccountRatio", {"symbol": f"{symbol}USDT", "period": "1d", "limit": 30}).json()
    if ls:
        t = pd.to_datetime([int(r["timestamp"]) for r in ls], unit="ms")
        out["long_short"] = pd.DataFrame({
            "ts": t, "available_at": t + day,
            "long_short_ratio": [float(r["longShortRatio"]) for r in ls],
            "long_account": [float(r["longAccount"]) for r in ls]})
    return out


def bybit_open_interest(symbol: str, start: pd.Timestamp) -> pd.DataFrame:
    """Bybit linear-perp open interest, daily, with multi-year history (paged by cursor)."""
    rows, cursor, start_ms = [], None, _ms(start)
    for _ in range(40):
        params = {"category": "linear", "symbol": f"{symbol}USDT", "intervalTime": "1d", "limit": 200}
        if cursor:
            params["cursor"] = cursor
        res = _get("https://api.bybit.com/v5/market/open-interest", params).json().get("result") or {}
        batch = res.get("list") or []
        rows.extend(batch)
        cursor = res.get("nextPageCursor")
        if not batch or not cursor or min(int(b["timestamp"]) for b in batch) <= start_ms:
            break
    if not rows:
        raise ValueError("no rows")
    t = pd.to_datetime([int(r["timestamp"]) for r in rows], unit="ms")
    df = pd.DataFrame({"ts": t, "available_at": t + pd.Timedelta(days=1),
                       "oi": [float(r["openInterest"]) for r in rows]})
    return df[df["ts"] >= start]


# ---------------------------------------------------------------- sentiment
def fear_greed() -> pd.DataFrame:
    data = _get("https://api.alternative.me/fng/", {"limit": 0, "format": "json"}).json()["data"]
    t = pd.to_datetime([int(d["timestamp"]) for d in data], unit="s")
    return pd.DataFrame({"ts": t, "available_at": t + pd.Timedelta(days=1),
                         "fng": [float(d["value"]) for d in data]})


NEWS_FEEDS = {
    "coindesk": "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "cointelegraph": "https://cointelegraph.com/rss",
    "decrypt": "https://decrypt.co/feed",
}

# A small finance/crypto polarity lexicon. Simple and transparent: it is a measurement,
# not a model, and is only used once enough history has been collected.
POS_WORDS = set("""surge surges surging soar soars rally rallies rallying gain gains jump jumps record high highs
bullish bull breakout approve approves approved approval adoption inflow inflows rebound rebounds recover recovers
recovery upgrade partnership launch launches buy buying accumulate accumulation boost boosts optimism positive
growth beat beats strong strength outperform""".split())
NEG_WORDS = set("""plunge plunges plunging crash crashes crashing drop drops fall falls falling slump slumps dump dumps
bearish bear selloff sell-off liquidation liquidations hack hacked exploit exploited lawsuit sue sues ban bans banned
reject rejects rejected outflow outflows fear fraud scam bankrupt bankruptcy collapse collapses loss losses weak
weakness decline declines risk warning investigation fine fined delist delisting""".split())


def _polarity(text: str) -> tuple[int, int]:
    words = [w.strip(".,:;!?\"'()[]").lower() for w in text.split()]
    return sum(w in POS_WORDS for w in words), sum(w in NEG_WORDS for w in words)


def news_headlines(symbols_names: dict[str, str]) -> pd.DataFrame:
    """Latest headlines from public RSS feeds, scored with the lexicon and tagged by coin."""
    rows = []
    fetched = utcnow()
    for feed, url in NEWS_FEEDS.items():
        try:
            root = ET.fromstring(_get(url).content)
        except Exception as exc:  # one feed down must not stop the others
            logger.warning("news feed %s failed: %s", feed, exc)
            continue
        for item in root.iter("item"):
            title = (item.findtext("title") or "").strip()
            desc = (item.findtext("description") or "")[:400]
            try:
                pub = pd.Timestamp(parsedate_to_datetime(item.findtext("pubDate"))).tz_convert(None)
            except Exception:
                pub = fetched
            text = f"{title} {desc}"
            pos, neg = _polarity(text)
            low = text.lower()
            tags = [s for s, n in symbols_names.items()
                    if f" {s.lower()} " in f" {low} " or n.lower() in low]
            rows.append({"ts": pub, "available_at": max(pub, fetched) if pub > fetched else pub,
                         "feed": feed, "title": title[:300], "pos": pos, "neg": neg,
                         "score": (pos - neg) / max(pos + neg, 1), "symbols": ",".join(tags)})
    if not rows:
        raise ValueError("no headlines")
    df = pd.DataFrame(rows)
    df["ts"] = df["ts"] + pd.to_timedelta(np.arange(len(df)) % 1000, unit="us")  # unique ts per headline
    return df


# ---------------------------------------------------------------- macro (FRED, no key needed)
FRED_SERIES = {
    # series: (description, publication lag in days, frequency)
    "DTWEXBGS": ("US dollar index (broad, trade-weighted)", 8, "d"),
    "DGS10": ("10-year Treasury yield", 2, "d"),
    "DGS2": ("2-year Treasury yield", 2, "d"),
    "DFF": ("Effective Fed funds rate", 2, "d"),
    "SP500": ("S&P 500", 2, "d"),
    "NASDAQCOM": ("Nasdaq Composite", 2, "d"),
    "VIXCLS": ("VIX", 2, "d"),
    "CPIAUCSL": ("CPI, all urban consumers", 46, "m"),  # released mid next month
}


def fred_series(series: str) -> pd.DataFrame:
    txt = _get("https://fred.stlouisfed.org/graph/fredgraph.csv", {"id": series}).text
    df = pd.read_csv(StringIO(txt))
    df.columns = ["ts", "value"]
    df["ts"] = pd.to_datetime(df["ts"])
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna()
    lag = FRED_SERIES[series][1]
    df["available_at"] = df["ts"] + pd.Timedelta(days=lag)
    if FRED_SERIES[series][2] == "m":  # value for month M is known ~mid M+1
        df["available_at"] = df["ts"] + pd.offsets.MonthBegin(1) + pd.Timedelta(days=lag - 31)
    return df[df["ts"] >= "2015-01-01"].reset_index(drop=True)


# ---------------------------------------------------------------- on-chain (CoinMetrics community)
COINMETRICS_METRICS = ("AdrActCnt", "TxCnt", "CapMVRVCur", "FlowInExNtv", "FlowOutExNtv", "SplyExNtv",
                       "CapMrktCurUSD")


def coinmetrics(asset: str, start: pd.Timestamp) -> pd.DataFrame:
    """Daily on-chain metrics. Recent values are 'flash' estimates and may be revised."""
    url = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
    params = {"assets": asset.lower(), "metrics": ",".join(COINMETRICS_METRICS), "frequency": "1d",
              "start_time": pd.Timestamp(start).strftime("%Y-%m-%d"), "page_size": 10000,
              "ignore_unsupported_errors": "true"}
    rows = []
    while True:
        res = _get(url, params).json()
        rows.extend(res.get("data") or [])
        nxt = res.get("next_page_url")
        if not nxt:
            break
        url, params = nxt, None
    if not rows:
        raise ValueError("no rows")
    df = pd.DataFrame(rows)
    t = pd.to_datetime(df["time"]).dt.tz_localize(None)
    out = pd.DataFrame({"ts": t, "available_at": t + pd.Timedelta(days=1, hours=6)})
    for m in COINMETRICS_METRICS:
        if m in df:
            out[m] = pd.to_numeric(df[m], errors="coerce")
    return out


# ---------------------------------------------------------------- market structure (forward only)
def coingecko_global() -> pd.DataFrame:
    d = _get("https://api.coingecko.com/api/v3/global").json()["data"]
    now = utcnow()
    pct = d.get("market_cap_percentage", {})
    return pd.DataFrame([{
        "ts": now.floor("h"), "available_at": now,
        "total_mcap_usd": float(d["total_market_cap"]["usd"]),
        "total_volume_usd": float(d["total_volume"]["usd"]),
        "btc_dominance": float(pct.get("btc", np.nan)),
        "eth_dominance": float(pct.get("eth", np.nan)),
        "mcap_change_24h": float(d.get("market_cap_change_percentage_24h_usd", np.nan)),
    }])

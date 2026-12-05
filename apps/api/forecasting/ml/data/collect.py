"""Data Collection Engine: incremental, fault-tolerant collection into the DataStore.

Each source fails independently: the error is recorded in the manifest and the run
continues. Nothing is ever synthesised to fill a gap.
"""

import logging
from dataclasses import dataclass, field

import pandas as pd

from ..config import ASSETS
from . import sources as src
from .store import DataStore, utcnow

logger = logging.getLogger(__name__)

HISTORY_START = {"1d": pd.Timestamp("2017-01-01")}
HISTORY_YEARS = {"4h": 5, "1h": 5, "15m": 3}
ASSET_NAMES = {"BTC": "Bitcoin", "ETH": "Ethereum", "BNB": "BNB", "SOL": "Solana", "XRP": "XRP",
               "ADA": "Cardano", "DOGE": "Dogecoin", "AVAX": "Avalanche"}
ONCHAIN_ASSETS = ("BTC", "ETH")  # CoinMetrics community coverage of the metrics we use

# How old the newest value may be before a series counts as stale (hours).
FRESHNESS_HOURS = {
    "spot_1d": 30, "spot_4h": 8, "spot_1h": 3, "spot_15m": 1, "futures_1d": 30, "funding": 12,
    "premium_1d": 30, "open_interest": 54, "long_short": 54, "bybit_oi": 54, "fear_greed": 54,
    "fred": 24 * 10, "onchain": 60, "global": 30, "news": 30,
}


@dataclass
class CollectReport:
    ok: list = field(default_factory=list)
    failed: list = field(default_factory=list)

    def add(self, name, err=None):
        (self.failed if err else self.ok).append(name if not err else f"{name}: {err}")


def _start(store: DataStore, dataset: str, key: str, default: pd.Timestamp, overlap: pd.Timedelta):
    old = store.load(dataset, key)
    if old is None or old.empty:
        return default
    return max(default, old["ts"].max() - overlap)


def _run(report: CollectReport, store: DataStore, dataset: str, key: str, fn, *, source: str, note: str = ""):
    try:
        df = fn()
        df = src.only_closed(df) if "available_at" in df else df
        store.save(dataset, key, df, source=source, note=note)
        report.add(f"{dataset}/{key}")
    except Exception as exc:
        logger.warning("collect %s/%s failed: %s", dataset, key, exc)
        store.record(dataset, key, status="error", source=source, error=str(exc), note=note)
        report.add(f"{dataset}/{key}", str(exc)[:200])


def collect_spot(store, report, symbol: str, interval: str):
    dataset = f"spot_{interval}"
    default = HISTORY_START.get(interval) or (utcnow() - pd.DateOffset(years=HISTORY_YEARS[interval])).floor("D")
    start = _start(store, dataset, symbol, default, pd.Timedelta(milliseconds=3 * src.INTERVAL_MS[interval]))
    errors = []
    for name, fetch in src.SPOT_SOURCES:
        try:
            df = src.only_closed(fetch(symbol, interval, start))
            if df.empty:
                raise ValueError("no closed bars")
            df["source"] = name
            store.save(dataset, symbol, df, source=name)
            report.add(f"{dataset}/{symbol}")
            return
        except Exception as exc:
            errors.append(f"{name}: {str(exc)[:150]}")
    store.record(dataset, symbol, status="error", error=" | ".join(errors))
    report.add(f"{dataset}/{symbol}", " | ".join(errors))


def collect_all(store: DataStore | None = None, assets=ASSETS, intervals=("1d", "4h", "1h", "15m"),
                groups=("spot", "derivatives", "sentiment", "macro", "onchain", "global", "news")) -> CollectReport:
    store = store or DataStore()
    report = CollectReport()
    d0 = HISTORY_START["1d"]

    if "spot" in groups:
        for s in assets:
            for iv in intervals:
                collect_spot(store, report, s, iv)

    if "derivatives" in groups:
        for s in assets:
            _run(report, store, "futures_1d", s, source="binance-futures", fn=lambda s=s: src.binance_klines(
                s, "1d", _start(store, "futures_1d", s, d0, pd.Timedelta(days=3)), futures=True))
            _run(report, store, "funding", s, source="binance-futures", fn=lambda s=s: src.binance_funding(
                s, _start(store, "funding", s, d0, pd.Timedelta(days=2))))
            _run(report, store, "premium_1d", s, source="binance-futures", fn=lambda s=s: src.binance_premium_index(
                s, _start(store, "premium_1d", s, d0, pd.Timedelta(days=3))))
            _run(report, store, "bybit_oi", s, source="bybit", fn=lambda s=s: src.bybit_open_interest(
                s, _start(store, "bybit_oi", s, pd.Timestamp("2020-01-01"), pd.Timedelta(days=3))))
            try:
                stats = src.binance_futures_stats(s)
                for name, df in stats.items():
                    store.save(name, s, df, source="binance-futures",
                               note="Binance serves only 30 days: history grows from the first collection")
                    report.add(f"{name}/{s}")
            except Exception as exc:
                for name in ("open_interest", "long_short"):
                    store.record(name, s, status="error", source="binance-futures", error=str(exc))
                report.add(f"futures_stats/{s}", str(exc)[:200])

    if "sentiment" in groups:
        _run(report, store, "fear_greed", "index", src.fear_greed, source="alternative.me")

    if "macro" in groups:
        for series, (desc, _, _) in src.FRED_SERIES.items():
            _run(report, store, "fred", series, lambda series=series: src.fred_series(series),
                 source="FRED", note=desc)

    if "onchain" in groups:
        for s in ONCHAIN_ASSETS:
            _run(report, store, "onchain", s, source="coinmetrics-community",
                 note="Recent days are 'flash' estimates and may be revised",
                 fn=lambda s=s: src.coinmetrics(s, _start(store, "onchain", s, d0, pd.Timedelta(days=7))))

    if "global" in groups:
        _run(report, store, "global", "coingecko", src.coingecko_global, source="coingecko",
             note="Only current values are free: dominance history grows from the first collection")

    if "news" in groups:
        _run(report, store, "news", "headlines",
             lambda: src.news_headlines({s: ASSET_NAMES.get(s, s) for s in assets}),
             source="rss", note="Headline lexicon sentiment, collected forward only")
    return report


def coverage(store: DataStore | None = None) -> list[dict]:
    """Per-series coverage and freshness for the dashboard and the data-quality score."""
    store = store or DataStore()
    now = utcnow()
    out = []
    for key, e in sorted(store.manifest().items()):
        last = pd.Timestamp(e["last_available_at"]) if e.get("last_available_at") else None
        age_h = None if last is None else (now - last).total_seconds() / 3600
        limit = FRESHNESS_HOURS.get(e["dataset"], 48)
        if e["key"] == "CPIAUCSL":  # monthly, published ~6 weeks after the month starts
            limit = 24 * 75
        if e.get("status") == "error" and last is None:
            state = "missing"
        elif age_h is not None and age_h > limit:
            state = "stale"
        elif e.get("status") == "error":
            state = "error"  # last attempt failed but stored data is still fresh
        else:
            state = "fresh"
        first = pd.Timestamp(e["first_ts"]) if e.get("first_ts") else None
        out.append({
            "series": key, "dataset": e["dataset"], "key": e["key"], "state": state,
            "source": e.get("source", ""), "sources": e.get("sources", []), "rows": e.get("rows", 0),
            "first": e.get("first_ts"), "last": e.get("last_ts"),
            "history_days": None if first is None or last is None else int((last - first).days),
            "age_hours": None if age_h is None else round(age_h, 1),
            "last_success": e.get("last_success"), "last_attempt": e.get("last_attempt"),
            "error": e.get("error", ""), "note": e.get("note", ""),
        })
    return out

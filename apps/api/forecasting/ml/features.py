"""Point-in-time feature panel: one row per (date D, asset), grouped for ablation.

Timing convention: row D is the decision made right after the daily candle of D closes,
i.e. at T = D + 1 day 00:00 UTC. Price features use candles up to and including D.
Every other source is joined "as of" T using its `available_at`, so a value is only
used if it could have been known at T. Nothing missing is filled in: a source that has
no data for a date leaves NaN there, and the data-quality score reports it.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from forecasting.infrastructure.engine.patterns import pattern_features

from .config import ASSETS, MARKET_ASSET
from .data.store import DataStore

DAY = pd.Timedelta(days=1)

# group -> (description, data source)
GROUPS = {
    "momentum": ("Returns, RSI, Stochastic, Stochastic RSI", "spot 1d"),
    "trend": ("EMA 20/50/100/200, SMA, MACD, slopes", "spot 1d"),
    "volatility": ("Realised / Parkinson volatility, ATR, Bollinger", "spot 1d"),
    "volume": ("Volume ratios, OBV, VWAP, volume profile, taker flow", "spot 1d"),
    "levels": ("Distance from highs / lows", "spot 1d"),
    "patterns": ("Candles, structure, breakouts, divergence, ADX, Ichimoku", "spot 1d"),
    "intraday": ("15m / 1h / 4h realised volatility, intraday trend", "spot 15m/1h/4h"),
    "derivatives": ("Funding, basis, open interest, futures volume and taker flow", "Binance / Bybit futures"),
    "sentiment": ("Fear & Greed index", "alternative.me"),
    "macro": ("DXY, US yields, Fed funds, S&P 500, Nasdaq, VIX, CPI", "FRED"),
    "market": ("BTC/ETH context, relative strength, breadth, correlation, dominance proxy", "spot 1d + CoinMetrics"),
    "onchain": ("MVRV, active addresses, transactions, exchange flows (BTC, ETH)", "CoinMetrics community"),
    "calendar": ("Day of week", "calendar"),
    "cycle": ("Bitcoin halving cycle phase", "calendar"),
}


@dataclass
class Panel:
    X: pd.DataFrame  # index (date, asset)
    groups: dict  # group -> list of columns
    close: pd.DataFrame  # date x asset
    vol: pd.DataFrame  # date x asset, daily volatility known at D
    candles: dict  # asset -> daily candles indexed by date

    def columns(self, include=None, exclude=()) -> list[str]:
        gs = [g for g in self.groups if (include is None or g in include) and g not in exclude]
        return [c for g in gs for c in self.groups[g]]


# ------------------------------------------------------------------ helpers
def _rsi(c: pd.Series, n: int = 14) -> pd.Series:
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def daily_vol(c: pd.Series) -> pd.Series:
    return np.log(c).diff().ewm(span=30, min_periods=20).std()


def _asof(dates: pd.DatetimeIndex, df: pd.DataFrame | None, cols: list[str]) -> pd.DataFrame:
    """Values of `cols` as known at decision time D + 1 day, for each date D."""
    out = pd.DataFrame(index=dates, columns=cols, dtype=float)
    if df is None or df.empty:
        return out
    right = df[["available_at", *cols]].copy()
    right["available_at"] = pd.to_datetime(right["available_at"]).astype("datetime64[ns]")
    right = right.dropna(subset=["available_at"]).sort_values("available_at")
    left = pd.DataFrame({"decision": (dates + DAY).astype("datetime64[ns]")}).sort_values("decision")
    m = pd.merge_asof(left, right, left_on="decision", right_on="available_at", direction="backward")
    m.index = dates
    return m[cols].astype(float)


def _candles(store: DataStore, dataset: str, asset: str) -> pd.DataFrame | None:
    df = store.load(dataset, asset)
    if df is None or df.empty:
        return None
    return df.set_index("ts").sort_index()


# ------------------------------------------------------------------ per-asset price features
def _price_features(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    c, h, low, o, v = df["close"], df["high"], df["low"], df["open"], df["volume"]
    logc, r = np.log(c), np.log(c).diff()
    g = {k: pd.DataFrame(index=df.index) for k in ("momentum", "trend", "volatility", "volume", "levels")}

    m = g["momentum"]
    for n in (1, 3, 7, 14, 30, 60, 90):
        m[f"ret_{n}"] = logc.diff(n)
    m["rsi_14"], m["rsi_7"] = _rsi(c, 14), _rsi(c, 7)
    lo14, hi14 = low.rolling(14).min(), h.rolling(14).max()
    m["stoch_14"] = (c - lo14) / (hi14 - lo14).replace(0, np.nan)
    rsi = m["rsi_14"]
    m["stoch_rsi_14"] = (rsi - rsi.rolling(14).min()) / (rsi.rolling(14).max() - rsi.rolling(14).min()).replace(0, np.nan)
    vol = daily_vol(c)
    m["mom_z_30"] = m["ret_30"] / (vol * np.sqrt(30))
    m["mom_z_7"] = m["ret_7"] / (vol * np.sqrt(7))

    t = g["trend"]
    for n in (20, 50, 100, 200):
        t[f"px_ema{n}"] = c / c.ewm(span=n, adjust=False, min_periods=n).mean() - 1
    for n in (50, 200):
        t[f"px_sma{n}"] = c / c.rolling(n).mean() - 1
    t["ema20_ema50"] = c.ewm(span=20, adjust=False).mean() / c.ewm(span=50, adjust=False).mean() - 1
    t["sma50_sma200"] = c.rolling(50).mean() / c.rolling(200).mean() - 1
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    sig = macd.ewm(span=9, adjust=False).mean()
    t["macd"], t["macd_hist"] = macd / c, (macd - sig) / c
    t["sma50_slope_10"] = c.rolling(50).mean().pct_change(10)
    t["ema200_slope_20"] = c.ewm(span=200, adjust=False, min_periods=200).mean().pct_change(20)

    vv = g["volatility"]
    vv["vol_ewm"] = vol
    for n in (7, 30, 90):
        vv[f"vol_{n}"] = r.rolling(n).std()
    vv["vol_ratio_7_30"] = vv["vol_7"] / vv["vol_30"]
    vv["vol_ratio_30_90"] = vv["vol_30"] / vv["vol_90"]
    vv["vol_pctile_365"] = vv["vol_30"].rolling(365, min_periods=120).rank(pct=True)
    vv["parkinson_20"] = np.sqrt((np.log(h / low) ** 2).rolling(20).mean() / (4 * np.log(2)))
    prev = c.shift()
    tr = pd.concat([h - low, (h - prev).abs(), (low - prev).abs()], axis=1).max(axis=1)
    vv["atr_14"] = tr.ewm(alpha=1 / 14, adjust=False).mean() / c
    sma20, sd20 = c.rolling(20).mean(), c.rolling(20).std()
    vv["bb_pos"] = (c - (sma20 - 2 * sd20)) / (4 * sd20).replace(0, np.nan)
    vv["bb_width"] = 4 * sd20 / sma20
    vv["skew_30"], vv["kurt_30"] = r.rolling(30).skew(), r.rolling(30).kurt()
    vv["range_1"] = (h - low) / c

    vo = g["volume"]
    qv = df["quote_volume"] if "quote_volume" in df else v * c
    vo["volume_ratio_7_30"] = v.rolling(7).mean() / v.rolling(30).mean()
    vo["volume_ratio_1_30"] = v / v.rolling(30).mean()
    vo["volume_trend_30_180"] = v.rolling(30).mean() / v.rolling(180, min_periods=90).mean()
    obv = (np.sign(c.diff()).fillna(0) * v).cumsum()
    vo["obv_slope_20"] = (obv - obv.shift(20)) / v.rolling(20).sum().replace(0, np.nan)
    vo["vwap_dist_20"] = c / (qv.rolling(20).sum() / v.rolling(20).sum()) - 1
    vo["vwap_dist_90"] = c / (qv.rolling(90).sum() / v.rolling(90).sum()) - 1
    vo["poc_dist_90"] = _poc_distance(c, h, low, v, 90)
    if "taker_buy_base" in df:
        vo["taker_buy_ratio_7"] = df["taker_buy_base"].rolling(7).sum() / v.rolling(7).sum()
    if "trades" in df:
        vo["trades_ratio_7_30"] = df["trades"].rolling(7).mean() / df["trades"].rolling(30).mean()
    vo["up_days_14"] = (r > 0).rolling(14).mean()
    vo["clv_5"] = (((c - low) - (h - c)) / (h - low).replace(0, np.nan)).rolling(5).mean()

    lv = g["levels"]
    for n in (30, 90, 365):
        lv[f"dist_high_{n}"] = c / h.rolling(n, min_periods=min(n, 60)).max() - 1
        lv[f"dist_low_{n}"] = c / low.rolling(n, min_periods=min(n, 60)).min() - 1
    lv["days_since_high_90"] = h.rolling(90, min_periods=60).apply(lambda x: len(x) - 1 - np.argmax(x), raw=True) / 90
    return g


def _poc_distance(c, h, low, v, n, bins=24):
    """Volume profile: distance from the price level that traded the most volume in n days."""
    tp = ((h + low + c) / 3).to_numpy()
    vol, cl = v.to_numpy(), c.to_numpy()
    out = np.full(len(c), np.nan)
    for i in range(n, len(c)):
        p, w = tp[i - n + 1:i + 1], vol[i - n + 1:i + 1]
        hist, edges = np.histogram(p, bins=bins, weights=w)
        k = int(np.argmax(hist))
        out[i] = cl[i] / ((edges[k] + edges[k + 1]) / 2) - 1
    return pd.Series(out, index=c.index)


def _intraday_features(store: DataStore, asset: str, dates: pd.DatetimeIndex) -> pd.DataFrame:
    f = pd.DataFrame(index=dates)
    h1 = _candles(store, "spot_1h", asset)
    if h1 is not None:
        r = np.log(h1["close"]).diff()
        day = h1.index.floor("D")
        g = pd.DataFrame({"r": r, "up": (r > 0).astype(float), "day": day})
        agg = g.groupby("day").agg(rv=("r", lambda x: np.sqrt((x ** 2).sum())), up=("up", "mean"),
                                   n=("r", "size"))
        agg = agg[agg["n"] >= 20]  # only complete-ish days
        f["rv_1h"] = agg["rv"].reindex(dates)
        f["rv_1h_ratio_7"] = f["rv_1h"] / f["rv_1h"].rolling(30, min_periods=10).mean()
        f["up_hours_share"] = agg["up"].reindex(dates)
        last6 = np.log(h1["close"]).diff(6)
        f["ret_last6h"] = last6.groupby(day).last().reindex(dates)
    h4 = _candles(store, "spot_4h", asset)
    if h4 is not None:
        c4 = h4["close"]
        day = h4.index.floor("D")
        rsi4 = _rsi(c4, 14)
        ema = c4 / c4.ewm(span=50, adjust=False, min_periods=50).mean() - 1
        f["rsi_4h"] = rsi4.groupby(day).last().reindex(dates)
        f["px_ema50_4h"] = ema.groupby(day).last().reindex(dates)
    m15 = _candles(store, "spot_15m", asset)
    if m15 is not None:
        r = np.log(m15["close"]).diff()
        day = m15.index.floor("D")
        g = pd.DataFrame({"r": r, "day": day}).groupby("day")["r"]
        rv = np.sqrt(g.apply(lambda x: (x ** 2).sum()))
        jump = g.apply(lambda x: x.abs().max()) / rv.replace(0, np.nan)
        cnt = g.size()
        f["rv_15m"] = rv.where(cnt >= 80).reindex(dates)
        f["jump_15m"] = jump.where(cnt >= 80).reindex(dates)
    return f


def _derivative_features(store: DataStore, asset: str, dates, spot: pd.DataFrame) -> pd.DataFrame:
    f = pd.DataFrame(index=dates)
    fr = store.load("funding", asset)
    if fr is not None and not fr.empty:
        fr = fr.sort_values("ts").copy()
        fr["funding_1d"] = fr["funding_rate"].rolling(3, min_periods=1).mean()
        fr["funding_7d"] = fr["funding_rate"].rolling(21, min_periods=10).mean()
        m90 = fr["funding_rate"].rolling(270, min_periods=60)
        fr["funding_z_90"] = (fr["funding_7d"] - m90.mean()) / m90.std()
        f = f.join(_asof(dates, fr, ["funding_1d", "funding_7d", "funding_z_90"]))
    pi = store.load("premium_1d", asset)
    if pi is not None and not pi.empty:
        pi = pi.sort_values("ts").copy()
        pi["basis_1d"] = pi["premium_close"]
        pi["basis_7d"] = pi["premium_close"].rolling(7).mean()
        f = f.join(_asof(dates, pi, ["basis_1d", "basis_7d"]))
    fut = store.load("futures_1d", asset)
    if fut is not None and not fut.empty:
        fut = fut.set_index("ts").sort_index()
        fqv = fut["quote_volume"].reindex(dates)
        sqv = (spot["quote_volume"] if "quote_volume" in spot else spot["volume"] * spot["close"]).reindex(dates)
        fsv = np.log(fqv.rolling(7).sum() / sqv.rolling(7).sum())
        f["fut_spot_volume_z_180"] = (fsv - fsv.rolling(180, min_periods=60).mean()) / fsv.rolling(180, min_periods=60).std()
        f["fut_taker_buy_7"] = (fut["taker_buy_base"].rolling(7).sum() / fut["volume"].rolling(7).sum()).reindex(dates)
        f["fut_volume_ratio_7_30"] = (fut["volume"].rolling(7).mean() / fut["volume"].rolling(30).mean()).reindex(dates)
    oi = store.load("bybit_oi", asset)
    if oi is not None and not oi.empty:
        oi = oi.sort_values("ts").copy()
        lo = np.log(oi["oi"].replace(0, np.nan))
        oi["oi_chg_1"], oi["oi_chg_7"], oi["oi_chg_30"] = lo.diff(1), lo.diff(7), lo.diff(30)
        f = f.join(_asof(dates, oi, ["oi", "oi_chg_1", "oi_chg_7", "oi_chg_30"]))
        if fut is not None:
            px = spot["close"].reindex(dates)
            fvol7 = fut["quote_volume"].rolling(7).mean().reindex(dates)
            otv = np.log(f["oi"] * px / fvol7)
            f["oi_to_volume_z_180"] = (otv - otv.rolling(180, min_periods=60).mean()) / otv.rolling(180, min_periods=60).std()
        f = f.drop(columns="oi")
    return f


def _onchain_features(store: DataStore, dates) -> pd.DataFrame:
    f = pd.DataFrame(index=dates)
    for a in ("BTC", "ETH"):
        oc = store.load("onchain", a)
        if oc is None or oc.empty:
            continue
        oc = oc.sort_values("ts").copy()
        p = a.lower()
        cols = []
        if "CapMVRVCur" in oc:
            mv = oc["CapMVRVCur"]
            oc[f"{p}_mvrv_z_365"] = (mv - mv.rolling(365, min_periods=120).mean()) / mv.rolling(365, min_periods=120).std()
            oc[f"{p}_mvrv_chg_30"] = np.log(mv / mv.shift(30))
            cols += [f"{p}_mvrv_z_365", f"{p}_mvrv_chg_30"]
        if "AdrActCnt" in oc:
            a7 = oc["AdrActCnt"].rolling(7).mean()
            oc[f"{p}_active_addr_7_365"] = np.log(a7 / oc["AdrActCnt"].rolling(365, min_periods=120).mean())
            oc[f"{p}_active_addr_chg_30"] = np.log(a7 / a7.shift(30))
            cols += [f"{p}_active_addr_7_365", f"{p}_active_addr_chg_30"]
        if "TxCnt" in oc:
            t7 = oc["TxCnt"].rolling(7).mean()
            oc[f"{p}_tx_7_365"] = np.log(t7 / oc["TxCnt"].rolling(365, min_periods=120).mean())
            cols.append(f"{p}_tx_7_365")
        if {"FlowInExNtv", "FlowOutExNtv", "SplyExNtv"} <= set(oc):
            net = (oc["FlowInExNtv"] - oc["FlowOutExNtv"]).rolling(7).sum()
            oc[f"{p}_exch_netflow_7"] = net / oc["SplyExNtv"]
            oc[f"{p}_exch_supply_chg_30"] = np.log(oc["SplyExNtv"] / oc["SplyExNtv"].shift(30))
            cols += [f"{p}_exch_netflow_7", f"{p}_exch_supply_chg_30"]
        f = f.join(_asof(dates, oc.replace([np.inf, -np.inf], np.nan), cols))
    return f


def _onchain_dominance(store: DataStore, dates) -> pd.DataFrame:
    """BTC share of (BTC + ETH) market cap: a dominance proxy with full history."""
    b, e = store.load("onchain", "BTC"), store.load("onchain", "ETH")
    f = pd.DataFrame(index=dates)
    if b is None or e is None or "CapMrktCurUSD" not in b or "CapMrktCurUSD" not in e:
        return f
    m = b[["ts", "available_at", "CapMrktCurUSD"]].merge(e[["ts", "CapMrktCurUSD"]], on="ts", suffixes=("_b", "_e"))
    m = m.sort_values("ts")
    m["btc_eth_dominance"] = m["CapMrktCurUSD_b"] / (m["CapMrktCurUSD_b"] + m["CapMrktCurUSD_e"])
    m["btc_eth_dominance_chg_30"] = m["btc_eth_dominance"].diff(30)
    m["btc_eth_dominance_chg_7"] = m["btc_eth_dominance"].diff(7)
    return f.join(_asof(dates, m, ["btc_eth_dominance_chg_7", "btc_eth_dominance_chg_30"]))


def _macro_features(store: DataStore, dates) -> pd.DataFrame:
    f = pd.DataFrame(index=dates)

    def series(name):
        df = store.load("fred", name)
        return None if df is None or df.empty else df.sort_values("ts").reset_index(drop=True)

    def add(name, cols_fn):
        df = series(name)
        if df is None:
            return
        cols = cols_fn(df)
        nonlocal f
        f = f.join(_asof(dates, df, cols))

    def dxy(df):
        df["dxy_ret_20"] = np.log(df["value"]).diff(20)
        df["dxy_z_250"] = (df["value"] - df["value"].rolling(250).mean()) / df["value"].rolling(250).std()
        return ["dxy_ret_20", "dxy_z_250"]

    # Only changes / rolling z-scores, never raw levels: a level such as "10y yield = 4.3%"
    # identifies an era, so a tree would learn *when* rather than *what*.
    def y10(df):
        df["us10y_chg_20"], df["us10y_chg_60"] = df["value"].diff(20), df["value"].diff(60)
        df["_us10y"] = df["value"]
        return ["us10y_chg_20", "us10y_chg_60", "_us10y"]

    def y2(df):
        df["us2y_chg_20"] = df["value"].diff(20)
        df["_us2y"] = df["value"]
        return ["us2y_chg_20", "_us2y"]

    def ff(df):
        df["fed_funds_chg_90"] = df["value"].diff(90)
        return ["fed_funds_chg_90"]

    def eq(prefix):
        def fn(df):
            lv = np.log(df["value"])
            df[f"{prefix}_ret_20"] = lv.diff(20)
            df[f"{prefix}_ret_5"] = lv.diff(5)
            df[f"{prefix}_vol_20"] = lv.diff().rolling(20).std()
            return [f"{prefix}_ret_20", f"{prefix}_ret_5", f"{prefix}_vol_20"]
        return fn

    def vix(df):
        df["vix_z_250"] = (df["value"] - df["value"].rolling(250).mean()) / df["value"].rolling(250).std()
        df["vix_chg_20"] = np.log(df["value"]).diff(20)
        return ["vix_z_250", "vix_chg_20"]

    def cpi(df):
        yoy = np.log(df["value"]).diff(12)
        df["cpi_yoy_chg_3"] = yoy.diff(3)
        return ["cpi_yoy_chg_3"]

    add("DTWEXBGS", dxy)
    add("DGS10", y10)
    add("DGS2", y2)
    add("DFF", ff)
    add("SP500", eq("spx"))
    add("NASDAQCOM", eq("ndx"))
    add("VIXCLS", vix)
    add("CPIAUCSL", cpi)
    if "_us10y" in f and "_us2y" in f:
        curve = f["_us10y"] - f["_us2y"]
        f["curve_chg_60"] = curve - curve.shift(60)
    return f.drop(columns=[c for c in ("_us10y", "_us2y") if c in f])


def _sentiment_features(store: DataStore, dates) -> pd.DataFrame:
    fg = store.load("fear_greed", "index")
    if fg is None or fg.empty:
        return pd.DataFrame(index=dates)
    fg = fg.sort_values("ts").copy()
    fg["fng_chg_7"] = fg["fng"].diff(7)
    fg["fng_dev_30"] = fg["fng"] - fg["fng"].rolling(30).mean()
    fg["fng_extreme"] = np.where(fg["fng"] <= 20, -1, np.where(fg["fng"] >= 80, 1, 0))
    return _asof(dates, fg, ["fng", "fng_chg_7", "fng_dev_30", "fng_extreme"])


def _calendar(dates) -> tuple[pd.DataFrame, pd.DataFrame]:
    cal = pd.DataFrame(index=dates)
    dow = dates.dayofweek
    cal["dow_sin"], cal["dow_cos"] = np.sin(2 * np.pi * dow / 7), np.cos(2 * np.pi * dow / 7)
    cal["weekend"] = (dow >= 5).astype(float)
    cyc = pd.DataFrame(index=dates)
    halvings = pd.to_datetime(["2016-07-09", "2020-05-11", "2024-04-20", "2028-04-15"])
    days = np.array([(d - halvings[halvings <= d].max()).days for d in dates])
    cyc["halving_sin"], cyc["halving_cos"] = np.sin(2 * np.pi * days / 1450), np.cos(2 * np.pi * days / 1450)
    return cal, cyc


# ------------------------------------------------------------------ panel
def build_panel(store: DataStore | None = None, assets=ASSETS) -> Panel:
    store = store or DataStore()
    candles = {}
    for a in assets:
        df = _candles(store, "spot_1d", a)
        if df is not None and len(df) > 400:
            candles[a] = df
    if MARKET_ASSET not in candles:
        raise RuntimeError("BTC daily candles are required (run collect_data first)")
    all_dates = pd.DatetimeIndex(sorted(set().union(*[c.index for c in candles.values()])))
    close = pd.DataFrame({a: c["close"] for a, c in candles.items()}).reindex(all_dates)
    lr = np.log(close).diff()
    vol = pd.DataFrame({a: daily_vol(close[a].dropna()) for a in candles}).reindex(all_dates)

    # cross-asset context (computed once on the date x asset matrix, all backward-looking)
    btc, eth = close[MARKET_ASSET], close.get("ETH")
    above50 = (close > close.rolling(50).mean()).where(close.notna())
    market_common = pd.DataFrame(index=all_dates)
    market_common["btc_ret_7"], market_common["btc_ret_30"] = np.log(btc).diff(7), np.log(btc).diff(30)
    market_common["btc_px_sma50"] = btc / btc.rolling(50).mean() - 1
    market_common["btc_px_sma200"] = btc / btc.rolling(200).mean() - 1
    market_common["btc_vol_30"] = lr[MARKET_ASSET].rolling(30).std()
    if eth is not None:
        market_common["eth_ret_7"] = np.log(eth).diff(7)
        market_common["ethbtc_ret_30"] = np.log(eth / btc).diff(30)
    market_common["breadth_above50"] = above50.mean(axis=1)
    ret30 = np.log(close).diff(30)
    ret7 = np.log(close).diff(7)
    market_common["universe_ret_7"] = ret7.mean(axis=1)
    market_common["alt_minus_btc_30"] = ret30.drop(columns=MARKET_ASSET).mean(axis=1) - ret30[MARKET_ASSET]
    market_common["dispersion_7"] = ret7.std(axis=1)
    rank30 = ret30.rank(axis=1, pct=True)
    market_common = market_common.join(_onchain_dominance(store, all_dates))

    macro = _macro_features(store, all_dates)
    senti = _sentiment_features(store, all_dates)
    onchain = _onchain_features(store, all_dates)
    cal, cyc = _calendar(all_dates)

    frames, groups = [], {}
    for a, df in candles.items():
        dates = df.index
        g = _price_features(df)
        pat = pattern_features(df[["open", "high", "low", "close", "volume"]])
        g["patterns"] = pat.drop(columns=[c for c in pat if c in ("drawdown_ath",)])
        g["intraday"] = _intraday_features(store, a, dates)
        g["derivatives"] = _derivative_features(store, a, dates, df)
        g["sentiment"] = senti.reindex(dates)
        g["macro"] = macro.reindex(dates)
        mk = market_common.reindex(dates).copy()
        own = lr[a].reindex(dates)
        mk["rel_ret_7"] = g["momentum"]["ret_7"] - mk["btc_ret_7"]
        mk["rel_ret_30"] = g["momentum"]["ret_30"] - mk["btc_ret_30"]
        mk["corr_btc_30"] = own.rolling(30).corr(lr[MARKET_ASSET].reindex(dates))
        mk["corr_btc_90"] = own.rolling(90).corr(lr[MARKET_ASSET].reindex(dates))
        b = lr[MARKET_ASSET].reindex(dates)
        mk["beta_btc_90"] = own.rolling(90).cov(b) / b.rolling(90).var()
        mk["xs_rank_ret_30"] = rank30[a].reindex(dates)
        if a == MARKET_ASSET:  # BTC's relation to itself carries no information
            for col in ("rel_ret_7", "rel_ret_30", "corr_btc_30", "corr_btc_90", "beta_btc_90"):
                mk[col] = np.nan
        g["market"] = mk
        g["onchain"] = onchain.reindex(dates)
        g["calendar"] = cal.reindex(dates)
        g["cycle"] = cyc.reindex(dates)
        row = pd.concat([g[k] for k in GROUPS if k in g], axis=1)
        row["asset"] = a
        frames.append(row.reset_index(names="date"))
        for k in GROUPS:
            if k in g:
                groups.setdefault(k, [])
                for col in g[k].columns:
                    if col not in groups[k]:
                        groups[k].append(col)

    X = pd.concat(frames, ignore_index=True).set_index(["date", "asset"]).sort_index()
    X = X.replace([np.inf, -np.inf], np.nan).astype(float)
    groups = {k: [c for c in v if c in X.columns] for k, v in groups.items()}
    groups = {k: v for k, v in groups.items() if v}
    return Panel(X=X, groups=groups, close=close, vol=vol, candles=candles)


def group_coverage(panel: Panel, start=None, end=None) -> dict:
    """Share of non-missing values per group, overall and over the last 30 days."""
    X = panel.X
    if start is not None:
        X = X[X.index.get_level_values("date") >= pd.Timestamp(start)]
    if end is not None:
        X = X[X.index.get_level_values("date") <= pd.Timestamp(end)]
    last = X[X.index.get_level_values("date") >= X.index.get_level_values("date").max() - pd.Timedelta(days=30)]
    return {g: {"overall": float(X[cols].notna().mean().mean()),
                "recent": float(last[cols].notna().mean().mean()),
                "features": len(cols)} for g, cols in panel.groups.items()}

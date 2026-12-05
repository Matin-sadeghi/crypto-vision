"""Technical features built from daily candles. Every value at row t uses data up to t's close only."""

import numpy as np
import pandas as pd

from .patterns import calendar_features, pattern_features


def _rsi(close: pd.Series, n: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + gain / loss.replace(0, np.nan))


def _atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    prev = df["close"].shift()
    tr = pd.concat(
        [df["high"] - df["low"], (df["high"] - prev).abs(), (df["low"] - prev).abs()], axis=1
    ).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def daily_volatility(close: pd.Series) -> pd.Series:
    """EWMA volatility of daily log returns; used to scale targets and forecast bands."""
    return np.log(close).diff().ewm(span=30, min_periods=20).std()


def horizon_volatility(close: pd.Series, h: int) -> pd.Series:
    """Expected volatility over the next h days, in daily units.

    Volatility mean-reverts: over a long horizon today's level matters less and the
    1-year level more (a GARCH-like blend of the two variances).
    """
    r = np.log(close).diff()
    short = r.ewm(span=30, min_periods=20).std()
    long = r.rolling(365, min_periods=120).std().fillna(short)
    w = np.exp(-h / 15)
    return np.sqrt(w * short**2 + (1 - w) * long**2)


def indicator_series(df: pd.DataFrame) -> pd.DataFrame:
    """Chart overlays: moving averages and Bollinger bands."""
    c = df["close"]
    sma20, std20 = c.rolling(20).mean(), c.rolling(20).std()
    ema12, ema26 = c.ewm(span=12, adjust=False).mean(), c.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    signal = macd.ewm(span=9, adjust=False).mean()
    return pd.DataFrame(
        {
            "sma20": sma20,
            "sma50": c.rolling(50).mean(),
            "sma200": c.rolling(200).mean(),
            "bb_upper": sma20 + 2 * std20,
            "bb_lower": sma20 - 2 * std20,
            "rsi": _rsi(c),
            "macd": macd,
            "macd_signal": signal,
            "macd_hist": macd - signal,
        },
        index=df.index,
    )


def build_features(df: pd.DataFrame, market: pd.DataFrame | None = None) -> pd.DataFrame:
    """`market` is BTC candles (aligned by date) used as context for altcoins."""
    f = pd.DataFrame(index=df.index)
    c, h, low, v = df["close"], df["high"], df["low"], df["volume"]
    logc = np.log(c)

    # momentum
    for n in (1, 3, 7, 14, 30, 60, 90):
        f[f"ret_{n}"] = logc.diff(n)
    f["rsi_14"] = _rsi(c, 14)
    f["rsi_7"] = _rsi(c, 7)
    low14, high14 = low.rolling(14).min(), h.rolling(14).max()
    f["stoch_14"] = (c - low14) / (high14 - low14).replace(0, np.nan)

    # trend
    for n in (7, 20, 50, 100, 200):
        f[f"px_sma{n}"] = c / c.rolling(n).mean() - 1
    f["sma20_sma50"] = c.rolling(20).mean() / c.rolling(50).mean() - 1
    f["sma50_sma200"] = c.rolling(50).mean() / c.rolling(200).mean() - 1
    ind = indicator_series(df)
    f["macd_hist"] = ind["macd_hist"] / c
    f["macd"] = ind["macd"] / c
    f["sma50_slope"] = c.rolling(50).mean().pct_change(10)

    # volatility & range
    vol = daily_volatility(c)
    f["vol_ewm"] = vol
    daily = logc.diff()
    f["vol_7"] = daily.rolling(7).std()
    f["vol_30"] = daily.rolling(30).std()
    f["vol_90"] = daily.rolling(90).std()
    f["vol_ratio_7_30"] = f["vol_7"] / f["vol_30"]
    f["vol_ratio_30_90"] = f["vol_30"] / f["vol_90"]
    f["vol_pctile_365"] = f["vol_30"].rolling(365, min_periods=120).rank(pct=True)
    f["atr_14"] = _atr(df) / c
    f["range"] = (h - low) / c
    f["bb_pos"] = (c - ind["bb_lower"]) / (ind["bb_upper"] - ind["bb_lower"]).replace(0, np.nan)
    f["bb_width"] = (ind["bb_upper"] - ind["bb_lower"]) / c.rolling(20).mean()
    f["skew_30"] = daily.rolling(30).skew()

    # location in the recent range
    for n in (30, 90, 365):
        f[f"dist_high_{n}"] = c / h.rolling(n, min_periods=min(n, 60)).max() - 1
        f[f"dist_low_{n}"] = c / low.rolling(n, min_periods=min(n, 60)).min() - 1

    # volume / participation
    f["volume_ratio_7_30"] = v.rolling(7).mean() / v.rolling(30).mean()
    f["volume_ratio_1_30"] = v / v.rolling(30).mean()
    obv = (np.sign(c.diff()).fillna(0) * v).cumsum()
    f["obv_slope_20"] = (obv - obv.shift(20)) / v.rolling(20).sum().replace(0, np.nan)
    f["up_days_14"] = (daily > 0).rolling(14).mean()

    # market context: BTC trend and relative strength
    if market is not None:
        mc = market["close"].reindex(df.index)
        mlog = np.log(mc)
        f["mkt_ret_7"] = mlog.diff(7)
        f["mkt_ret_30"] = mlog.diff(30)
        f["mkt_px_sma50"] = mc / mc.rolling(50).mean() - 1
        f["rel_ret_7"] = f["ret_7"] - f["mkt_ret_7"]
        f["rel_ret_30"] = f["ret_30"] - f["mkt_ret_30"]
        f["mkt_corr_30"] = daily.rolling(30).corr(mlog.diff())

    # chart patterns (candles, structure, support/resistance, breakouts, divergence,
    # ADX, Ichimoku, squeeze, double tops/bottoms) and calendar / halving cycle.
    # Added in v3 after a walk-forward comparison on 8 coins: they improved the
    # out-of-sample Brier score in both a 40% and a 60% test window.
    f = pd.concat([f, pattern_features(df), calendar_features(df)], axis=1)

    return f.replace([np.inf, -np.inf], np.nan)


FEATURE_LABELS = {
    "ret_1": "1-day return",
    "ret_3": "3-day return",
    "ret_7": "7-day return",
    "ret_14": "14-day return",
    "ret_30": "30-day return",
    "ret_60": "60-day return",
    "ret_90": "90-day return",
    "rsi_14": "RSI (14)",
    "rsi_7": "RSI (7)",
    "stoch_14": "Stochastic %K",
    "px_sma7": "Price vs 7-day average",
    "px_sma20": "Price vs 20-day average",
    "px_sma50": "Price vs 50-day average",
    "px_sma100": "Price vs 100-day average",
    "px_sma200": "Price vs 200-day average",
    "sma20_sma50": "20/50-day average cross",
    "sma50_sma200": "50/200-day average cross",
    "macd_hist": "MACD histogram",
    "macd": "MACD line",
    "sma50_slope": "50-day trend slope",
    "vol_ewm": "Volatility (EWMA)",
    "vol_7": "7-day volatility",
    "vol_30": "30-day volatility",
    "vol_90": "90-day volatility",
    "vol_ratio_7_30": "Short vs medium volatility",
    "vol_ratio_30_90": "Medium vs long volatility",
    "vol_pctile_365": "Volatility percentile (1y)",
    "atr_14": "Average true range",
    "range": "Daily range",
    "bb_pos": "Position in Bollinger band",
    "bb_width": "Bollinger band width",
    "skew_30": "Return skew (30d)",
    "dist_high_30": "Distance from 30-day high",
    "dist_low_30": "Distance from 30-day low",
    "dist_high_90": "Distance from 90-day high",
    "dist_low_90": "Distance from 90-day low",
    "dist_high_365": "Distance from 1-year high",
    "dist_low_365": "Distance from 1-year low",
    "volume_ratio_7_30": "Volume, 7d vs 30d",
    "volume_ratio_1_30": "Volume today vs 30d",
    "obv_slope_20": "On-balance volume trend",
    "up_days_14": "Share of up days (14d)",
    "mkt_ret_7": "BTC 7-day return",
    "mkt_ret_30": "BTC 30-day return",
    "mkt_px_sma50": "BTC vs its 50-day average",
    "rel_ret_7": "Strength vs BTC (7d)",
    "rel_ret_30": "Strength vs BTC (30d)",
    "mkt_corr_30": "Correlation with BTC (30d)",
    "cdl_body": "Today's candle body",
    "cdl_upper_wick": "Upper wick",
    "cdl_lower_wick": "Lower wick",
    "cdl_engulf_5": "Engulfing candles (5d)",
    "cdl_hammer_star_5": "Hammers vs shooting stars (5d)",
    "cdl_doji_5": "Doji candles (5d)",
    "cdl_soldiers_crows": "Three soldiers / crows",
    "streak": "Up/down day streak",
    "struct_hh": "Higher / lower highs",
    "struct_hl": "Higher / lower lows",
    "struct_trend": "Market structure",
    "dist_swing_hi_atr": "Distance from last swing high",
    "dist_swing_lo_atr": "Distance from last swing low",
    "sr_resist_5pct": "Resistance levels overhead",
    "sr_support_5pct": "Support levels below",
    "breakout_20": "20-day breakout",
    "breakout_55": "55-day breakout",
    "breakout_20_vol": "Breakout on volume",
    "rsi_divergence_10": "RSI divergence",
    "adx": "Trend strength (ADX)",
    "di_spread": "Directional movement (+DI vs -DI)",
    "adx_trend": "Directional trend strength",
    "ichi_cloud": "Price vs Ichimoku cloud",
    "ichi_tk": "Ichimoku tenkan vs kijun",
    "squeeze_days": "Volatility squeeze",
    "bb_width_pctile": "Bollinger width percentile",
    "days_since_cross": "Time since 50/200 cross",
    "drawdown_ath": "Distance from all-time high",
    "double_top_bottom": "Double top / bottom",
    "weekend": "Weekend",
    "dow_sin": "Day of week",
    "dow_cos": "Day of week",
    "halving_phase_sin": "Halving cycle phase",
    "halving_phase_cos": "Halving cycle phase",
}

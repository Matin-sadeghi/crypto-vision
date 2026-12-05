"""Classic chart patterns from technical-analysis books, as model features and as events.

Every value at row t uses only data known at t's close: swing highs/lows are only
"known" k bars after they print, exactly as a chart reader would see them.
"""

import numpy as np
import pandas as pd

# key -> (direction the books expect, "event" = a one-off signal, "state" = a condition that persists)
PATTERNS = {
    "bull_engulfing": ("UP", "event"),
    "bear_engulfing": ("DOWN", "event"),
    "hammer": ("UP", "event"),
    "shooting_star": ("DOWN", "event"),
    "three_soldiers": ("UP", "event"),
    "three_crows": ("DOWN", "event"),
    "breakout_20": ("UP", "event"),
    "breakdown_20": ("DOWN", "event"),
    "breakout_55": ("UP", "event"),
    "breakdown_55": ("DOWN", "event"),
    "bullish_divergence": ("UP", "event"),
    "bearish_divergence": ("DOWN", "event"),
    "golden_cross": ("UP", "event"),
    "death_cross": ("DOWN", "event"),
    "double_bottom": ("UP", "event"),
    "double_top": ("DOWN", "event"),
    "uptrend_structure": ("UP", "state"),
    "downtrend_structure": ("DOWN", "state"),
    "strong_uptrend_adx": ("UP", "state"),
    "strong_downtrend_adx": ("DOWN", "state"),
    "above_cloud": ("UP", "state"),
    "below_cloud": ("DOWN", "state"),
    "squeeze": ("NEUTRAL", "state"),
}


def _swings(h: pd.Series, low: pd.Series, k: int = 3):
    """Fractal swing highs/lows, *confirmed* k bars later (no look-ahead)."""
    win = 2 * k + 1
    is_hi = h.rolling(win, center=True).max() == h
    is_lo = low.rolling(win, center=True).min() == low
    # a pivot at t-k becomes known at t
    hi_known = h.where(is_hi).shift(k)
    lo_known = low.where(is_lo).shift(k)
    return hi_known, lo_known


def _compute(df: pd.DataFrame):
    f = pd.DataFrame(index=df.index)
    ev = {}
    o, h, low, c, v = df["open"], df["high"], df["low"], df["close"], df["volume"]
    rng = (h - low).replace(0, np.nan)
    body = c - o
    up_wick = h - np.maximum(o, c)
    lo_wick = np.minimum(o, c) - low

    # ---- candlesticks ----
    f["cdl_body"] = body / rng
    f["cdl_upper_wick"] = up_wick / rng
    f["cdl_lower_wick"] = lo_wick / rng
    prev_body = body.shift()
    bull_engulf = (body > 0) & (prev_body < 0) & (c >= o.shift()) & (o <= c.shift())
    bear_engulf = (body < 0) & (prev_body > 0) & (c <= o.shift()) & (o >= c.shift())
    hammer = (lo_wick > 2 * body.abs()) & (up_wick < body.abs() + 0.1 * rng)
    star = (up_wick > 2 * body.abs()) & (lo_wick < body.abs() + 0.1 * rng)
    doji = body.abs() < 0.1 * rng
    ev["bull_engulfing"], ev["bear_engulfing"] = bull_engulf, bear_engulf
    ev["hammer"], ev["shooting_star"] = hammer & (c < c.shift(5)), star & (c > c.shift(5))
    f["cdl_engulf_5"] = (bull_engulf.astype(int) - bear_engulf.astype(int)).rolling(5).sum()
    f["cdl_hammer_star_5"] = (hammer.astype(int) - star.astype(int)).rolling(5).sum()
    f["cdl_doji_5"] = doji.rolling(5).sum()
    up = (c > o).astype(int)
    f["cdl_soldiers_crows"] = ((up.rolling(3).sum() == 3) & (c > c.shift()) & (c.shift() > c.shift(2))).astype(int) - (
        (up.rolling(3).sum() == 0) & (c < c.shift()) & (c.shift() < c.shift(2))).astype(int)
    ev["three_soldiers"] = f["cdl_soldiers_crows"] == 1
    ev["three_crows"] = f["cdl_soldiers_crows"] == -1
    streak = np.sign(c.diff()).fillna(0)
    grp = (streak != streak.shift()).cumsum()
    f["streak"] = streak.groupby(grp).cumsum()

    # ---- market structure: higher highs / higher lows ----
    hi_k, lo_k = _swings(h, low, 3)
    last_hi = hi_k.ffill()
    prev_hi = hi_k.dropna().shift().reindex(f.index).ffill()
    last_lo = lo_k.ffill()
    prev_lo = lo_k.dropna().shift().reindex(f.index).ffill()
    f["struct_hh"] = np.sign(last_hi - prev_hi)
    f["struct_hl"] = np.sign(last_lo - prev_lo)
    f["struct_trend"] = f["struct_hh"] + f["struct_hl"]  # +2 uptrend structure, -2 downtrend
    ev["uptrend_structure"] = f["struct_trend"] == 2
    ev["downtrend_structure"] = f["struct_trend"] == -2
    atr = (pd.concat([h - low, (h - c.shift()).abs(), (low - c.shift()).abs()], axis=1).max(axis=1)
           .ewm(alpha=1 / 14, adjust=False).mean())
    f["dist_swing_hi_atr"] = (c - last_hi) / atr  # >0 = broke resistance
    f["dist_swing_lo_atr"] = (c - last_lo) / atr  # <0 = broke support

    # ---- support / resistance: how many times price turned near today's level (90d) ----
    piv = pd.concat([hi_k, lo_k], axis=1).max(axis=1)
    piv_vals = piv.to_numpy()
    cl = c.to_numpy()
    touches_above = np.full(len(c), np.nan)
    touches_below = np.full(len(c), np.nan)
    for i in range(90, len(c)):
        p = piv_vals[i - 90:i + 1]
        p = p[~np.isnan(p)]
        if len(p) == 0:
            touches_above[i] = touches_below[i] = 0
            continue
        rel = p / cl[i] - 1
        touches_above[i] = np.sum((rel > 0) & (rel < 0.05))
        touches_below[i] = np.sum((rel < 0) & (rel > -0.05))
    f["sr_resist_5pct"] = touches_above
    f["sr_support_5pct"] = touches_below

    # ---- breakouts (Donchian / turtle) ----
    for n in (20, 55):
        hi_n, lo_n = h.shift().rolling(n).max(), low.shift().rolling(n).min()
        brk = (c > hi_n).astype(int) - (c < lo_n).astype(int)
        f[f"breakout_{n}"] = brk.rolling(5).sum()
        ev[f"breakout_{n}"], ev[f"breakdown_{n}"] = brk == 1, brk == -1
    vol_spike = v / v.rolling(30).mean()
    f["breakout_20_vol"] = f["breakout_20"] * vol_spike.rolling(5).max()

    # ---- RSI divergence ----
    d = c.diff()
    rsi = 100 - 100 / (1 + d.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
                       / (-d.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean())
    hi30, lo30 = c.rolling(30).max(), c.rolling(30).min()
    rsi_at_hi_prev = rsi.rolling(30).max().shift(10)
    rsi_at_lo_prev = rsi.rolling(30).min().shift(10)
    bear_div = (c >= hi30 * 0.99) & (rsi < rsi_at_hi_prev - 5)
    bull_div = (c <= lo30 * 1.01) & (rsi > rsi_at_lo_prev + 5)
    ev["bullish_divergence"], ev["bearish_divergence"] = bull_div, bear_div
    f["rsi_divergence_10"] = (bull_div.astype(int) - bear_div.astype(int)).rolling(10).sum()

    # ---- ADX / directional movement ----
    upm, dnm = h.diff(), -low.diff()
    pdm = upm.where((upm > dnm) & (upm > 0), 0.0)
    ndm = dnm.where((dnm > upm) & (dnm > 0), 0.0)
    pdi = 100 * pdm.ewm(alpha=1 / 14, adjust=False).mean() / atr
    ndi = 100 * ndm.ewm(alpha=1 / 14, adjust=False).mean() / atr
    dx = 100 * (pdi - ndi).abs() / (pdi + ndi).replace(0, np.nan)
    f["adx"] = dx.ewm(alpha=1 / 14, adjust=False).mean()
    f["di_spread"] = (pdi - ndi) / 100
    f["adx_trend"] = f["adx"] / 100 * np.sign(pdi - ndi)
    ev["strong_uptrend_adx"] = (f["adx"] > 25) & (pdi > ndi)
    ev["strong_downtrend_adx"] = (f["adx"] > 25) & (ndi > pdi)

    # ---- Ichimoku ----
    tenkan = (h.rolling(9).max() + low.rolling(9).min()) / 2
    kijun = (h.rolling(26).max() + low.rolling(26).min()) / 2
    span_a = ((tenkan + kijun) / 2).shift(26)
    span_b = ((h.rolling(52).max() + low.rolling(52).min()) / 2).shift(26)
    top, bot = np.maximum(span_a, span_b), np.minimum(span_a, span_b)
    f["ichi_cloud"] = np.where(c > top, (c - top) / c, np.where(c < bot, (c - bot) / c, 0.0))
    f["ichi_tk"] = (tenkan - kijun) / c
    ev["above_cloud"], ev["below_cloud"] = c > top, c < bot

    # ---- volatility squeeze (Bollinger inside Keltner) ----
    sma20, sd20 = c.rolling(20).mean(), c.rolling(20).std()
    kel = 1.5 * atr
    squeeze = (2 * sd20 < kel)
    f["squeeze_days"] = squeeze.astype(int).groupby((~squeeze).cumsum()).cumsum()
    f["bb_width_pctile"] = (4 * sd20 / sma20).rolling(365, min_periods=120).rank(pct=True)

    # ---- moving-average events ----
    s50, s200 = c.rolling(50).mean(), c.rolling(200).mean()
    above = (s50 > s200)
    ev["golden_cross"] = above & ~above.shift(fill_value=False)
    ev["death_cross"] = ~above & above.shift(fill_value=False) & s200.notna()
    days_since = above.groupby((above != above.shift()).cumsum()).cumcount()
    f["days_since_cross"] = np.where(above, 1, -1) * np.log1p(days_since)
    f["drawdown_ath"] = c / c.cummax() - 1

    # ---- double top / bottom: two swing highs within 3% in 60 days, now below the valley between ----
    hi_list = hi_k.dropna()
    lo_list = lo_k.dropna()
    dt = pd.Series(0.0, index=f.index)
    hv, hd = hi_list.to_numpy(), hi_list.index
    lv, ld = lo_list.to_numpy(), lo_list.index
    for j in range(1, len(hv)):
        a, b = hv[j - 1], hv[j]
        if (hd[j] - hd[j - 1]).days <= 60 and abs(a / b - 1) < 0.03:
            valley = c.loc[hd[j - 1]:hd[j]].min()
            win = c.loc[hd[j]:hd[j] + pd.Timedelta(days=20)]
            dt.loc[win.index[win < valley]] -= 1
    for j in range(1, len(lv)):
        a, b = lv[j - 1], lv[j]
        if (ld[j] - ld[j - 1]).days <= 60 and abs(a / b - 1) < 0.03:
            peak = c.loc[ld[j - 1]:ld[j]].max()
            win = c.loc[ld[j]:ld[j] + pd.Timedelta(days=20)]
            dt.loc[win.index[win > peak]] += 1
    f["double_top_bottom"] = dt.clip(-1, 1)
    ev["double_bottom"], ev["double_top"] = dt > 0, dt < 0
    ev["squeeze"] = squeeze
    events = pd.DataFrame(ev, index=df.index).fillna(False).astype(bool)
    return f.replace([np.inf, -np.inf], np.nan), events


def pattern_features(df: pd.DataFrame) -> pd.DataFrame:
    return _compute(df)[0]


def pattern_events(df: pd.DataFrame) -> pd.DataFrame:
    """Boolean column per classic chart pattern: True on days the pattern is present."""
    return _compute(df)[1]




def calendar_features(df: pd.DataFrame) -> pd.DataFrame:
    f = pd.DataFrame(index=df.index)
    dow = df.index.dayofweek
    f["weekend"] = (dow >= 5).astype(int)
    f["dow_sin"] = np.sin(2 * np.pi * dow / 7)
    f["dow_cos"] = np.cos(2 * np.pi * dow / 7)
    halvings = pd.to_datetime(["2016-07-09", "2020-05-11", "2024-04-20", "2028-04-15"])
    days = np.array([(d - halvings[halvings <= d].max()).days for d in df.index])
    f["halving_phase_sin"] = np.sin(2 * np.pi * days / 1450)
    f["halving_phase_cos"] = np.cos(2 * np.pi * days / 1450)
    return f


MIN_OCCURRENCES = 15


def pattern_report(df: pd.DataFrame, horizon: int = 7, recent_days: int = 3) -> list[dict]:
    """For every pattern: is it on the chart now, and how often did the books' call come true here?

    "Came true" = price moved the expected way `horizon` days later (for the squeeze,
    which predicts a big move but not its direction: the move was bigger than usual).
    It is compared with how often that happens on any day, so a pattern only "works"
    if it beats the coin's normal odds by more than chance would explain.
    """
    df = df.set_index("date") if "date" in df.columns else df
    events = pattern_events(df)
    c = df["close"]
    fwd = np.log(c.shift(-horizon) / c)
    known = fwd.notna()
    big = fwd.abs() > fwd.abs()[known].median()
    out = []
    for key, (direction, kind) in PATTERNS.items():
        on = events[key]
        onsets = on & ~on.shift(fill_value=False)
        if kind == "event":
            active = bool(onsets.iloc[-recent_days:].any())
            sample = onsets & known
            # signals less than `horizon` days apart share most of their outcome window
            pos = np.flatnonzero(sample.to_numpy())
            n_eff = sum(1 for i, p in enumerate(pos) if i == 0 or p - pos[i - 1] >= horizon) if len(pos) else 0
        else:
            active = bool(on.iloc[-1])
            sample = on & known
            n_eff = int(sample.sum()) / horizon  # overlapping windows: consecutive days are not independent
        seen = on[on]
        n = int(sample.sum())
        if direction == "NEUTRAL":
            hit_all, hits = big[known], big[sample]
        else:
            sign = 1 if direction == "UP" else -1
            hit_all, hits = (sign * fwd[known] > 0), (sign * fwd[sample] > 0)
        base = float(hit_all.mean()) if known.any() else None
        rate = float(hits.mean()) if n else None
        verdict = "too_few"
        if n >= MIN_OCCURRENCES and base is not None:
            se = np.sqrt(base * (1 - base) / max(n_eff, 1))
            diff = rate - base
            # 3 standard errors, not 2: with ~23 patterns per coin, a 2-SE bar would let
            # one or two "work" by pure luck.
            verdict = "works" if diff > 3 * se else "opposite" if diff < -3 * se else "no_better"
        out.append({
            "key": key,
            "expected": direction,
            "kind": kind,
            "active": active,
            "last_seen": seen.index[-1].strftime("%Y-%m-%d") if len(seen) else None,
            "occurrences": n,
            "hit_rate": None if rate is None else round(rate, 4),
            "base_rate": None if base is None else round(base, 4),
            "avg_return": None if not n else round(float(np.expm1(fwd[sample]).mean()), 5),
            "verdict": verdict,
        })
    return out

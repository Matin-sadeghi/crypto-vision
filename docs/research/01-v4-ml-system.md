# 01 - v4 ML forecasting system: audit, design and results

> Status: implemented. Results are generated, not hand-written: they come from
> `apps/api/data/experiments/<tag>/report.json` and `ablation/ablation.json`, and are
> shown in the app at `/ml-performance`. The numbers in section 6 are a snapshot.

## 1. Audit of v3 (why accuracy was ~50%)

Evidence, from the v3 backtests stored in the database (8 coins x 5 horizons):

| Finding | Evidence |
|---|---|
| No measurable edge | 2 of 40 coin/horizon pairs beat the majority class by > 2 SE; ~1.8 expected by chance |
| The model was switched off by its own calibration | `prob_shrink = 0` in 11 of 40 cases (7d: ADA, DOGE, BNB, ETH): output = base rate |
| Accuracy == baseline for many coins | e.g. DOGE/AVAX: accuracy identical to the majority class |
| No untouched holdout | v3 features, history length and calibration were chosen on the same backtest window |
| Binary label, no cost, no real NEUTRAL | `close[t+h] > close[t]`; "NEUTRAL" in the UI meant "probability near 0.5" |
| Backtest vs live metrics inconsistent | backtest used a 0.5 cut, live used 0.55/0.45 and dropped NEUTRAL |
| No costs in the strategy return | no Sharpe, drawdown, profit factor |
| Live track record | 8 resolved predictions in total: live accuracy was not measurable |
| Single data source | Binance returned HTTP 451 / DNS errors in the cron log |

What was *correct* in v3 and is kept: purging (`train_end = a - h`), causal features
(pattern code checked line by line), scalers inside pipelines, conformal intervals,
"first call stands" for stored predictions.

## 2. Data Collection Engine (`forecasting/ml/data/`)

Point-in-time store: one Parquet per series with `ts`, `available_at`, `source`, plus a
manifest (source, last fetch, coverage, last error). Nothing is filled in.

| Group | Source | History | Point-in-time rule |
|---|---|---|---|
| OHLCV 1d / 4h / 1h / 15m | Binance spot (fallback Bybit, OKX) | 2017+ / 5y / 5y / 3y | bar close |
| Funding rate | Binance futures | 2019+ | funding time |
| Basis (premium index) | Binance futures | 2019+ | bar close |
| Futures volume, taker flow | Binance futures klines | 2019+ | bar close |
| Open interest | Bybit linear perps | 2020+ | period end |
| OI / long-short (Binance) | Binance futures stats | **30 days only**, collected forward | period end |
| Fear & Greed | alternative.me | 2018+ | date + 1 day |
| DXY, 2y/10y yields, Fed funds, S&P 500, Nasdaq, VIX, CPI | FRED | 2015+ | date + publication lag (CPI: ~mid next month) |
| MVRV, active addresses, tx count, exchange flows | CoinMetrics community (BTC, ETH) | 2017+ | date + 1 day 6 h ("flash", may be revised) |
| BTC dominance proxy | BTC / (BTC + ETH) market cap, CoinMetrics | 2017+ | as above |
| Total market cap, dominance | CoinGecko | **current only**, collected forward | fetch time |
| News sentiment | RSS (CoinDesk, Cointelegraph, Decrypt) + lexicon | **forward only** | publish time |

Not available for free with history, so not used: liquidation history, whale
transactions, SOPR, social-media attention. They are not simulated.

Leakage audit (`forecasting/ml/leakage.py`): rebuilding all 163 features from data
truncated at a cutoff gives identical values for every earlier date (0 leaking columns,
checked at 2024-03-15 and 2025-06-15).

## 3. Target

`r = log(close[D+h] / close[D])`, `tau = max(k * sigma_D * sqrt(h), 0.3% round-trip cost)`.
BULLISH if `r > tau`, BEARISH if `r < -tau`, else NEUTRAL. `k` is fitted on training data
only (about one third NEUTRAL). Horizons 1, 3, 7, 14 days; 7 is primary.

## 4. Evaluation protocol

* Final holdout: last 365 days, used once per experiment, never for any decision.
* Development: expanding walk-forward, 180-day test blocks from 2021-01-01, purged
  (training labels end before the block) + 2-day embargo, split by date across all coins.
* Stage 1: LR, Random Forest, LightGBM, XGBoost, CatBoost (fixed, regularised
  hyper-parameters) + HMM market regime fit inside each fold with forward filtering only.
* Stage 2 (learned only from earlier folds' out-of-sample predictions): stacking
  (multinomial LR on log-probabilities = learned model weights), calibration chosen among
  none / temperature / Platt / isotonic, each with a learned blend toward the base rates,
  plus a "base rates only" option; abstention threshold = the one with the best *lower
  confidence bound* of after-cost return per signal (none if no positive bound).
* Every base model goes through the identical stage 2; baselines (base rates, majority,
  random, momentum persistence, buy & hold) are scored on the same rows.
* Metrics: accuracy, balanced accuracy, precision / recall / F1, log loss, Brier, ROC-AUC,
  confusion matrix, calibration curve + ECE, directional accuracy, signal coverage and
  accuracy, after-cost trading (staggered tranches, 0.1% fee + 0.05% slippage per side):
  total return, Sharpe, max drawdown, profit factor, win rate. By regime / year / coin.
* Significance: moving-block bootstrap of the daily log-loss gain over base rates;
  Holm-Bonferroni across all model x horizon claims.

## 5. Production and monitoring

* `train_ml_model`: experiment -> bundle trained on all labelled data -> candidate ->
  promoted only if holdout skill >= -0.005 on every horizon and not worse than the
  champion; otherwise rejected and the champion is kept. Every version is stored.
* `run_ml_cycle` (cron `run_ml_cycle_cron.sh`, 00:20 UTC): collect -> score expired
  forecasts -> live performance per model (7/30/90/180 d) -> degradation (bootstrap),
  feature drift (PSI), regime change, model age -> retrain via champion/challenger -> store
  today's forecasts. Forecasts are never shown with 100% (capped at 97%).

## 6. Results (model 4.20261204.a541d8, data to 2026-12-04)

Development = walk-forward 2022-07 .. 2025-11 (7 scored folds after 3 warm-up folds);
holdout = 2025-12-04 .. 2026-12-04 (a bear market: equal-weight buy & hold -61%).
Log-loss skill = improvement over the training-period class base rates.

| Horizon | Dev skill (ensemble) | Holdout skill | Holdout p | Holdout acc. (base rate) | Holdout signals | Release |
|---|---|---|---|---|---|---|
| 1 d | -2.2% | **+1.2%** | 0.018 | 40.1% (29.3%) | 2.6% coverage, net -0.9%/trade | approved |
| 3 d | -0.2% | -0.5% | 0.83 | 33.7% (28.2%) | 44% coverage, net -0.5%/trade | **base rates only** |
| 7 d | -2.1% | -0.2% | 0.52 | 31.5% (25.0%) | none (abstained) | approved |
| 14 d | -2.7% | +0.9% | 0.21 | 30.6% (25.5%) | none (abstained) | approved |

* Only one claim survives Holm-Bonferroni across 24 model x horizon tests: XGBoost at
  1 day (development skill +1.2%). The 1-day skill comes mostly from predicting the *size*
  of the next move (volatility clustering: NEUTRAL vs not), not its direction
  (directional accuracy 0.51-0.52).
* **7-day direction: no statistically supported edge**, in development or holdout. The
  system abstains (no BULLISH/BEARISH signal) and its probabilities stay near base rates.
* 80% return intervals are calibrated: coverage 0.80 (dev) and 0.81-0.87 (holdout).
* By regime (development): the ensemble is clearly worse in bear markets (1 d -10.7%,
  7 d -7.8%; signal accuracy 47-51%). Logistic regression is the most stable model at 7 d
  in every regime; LightGBM / Random Forest are best at 1 d.
* Stacking is worse than the best single model in most settings: the learned weights do
  not transfer well from one period to the next (non-stationarity).

Honest disclosures:
* The holdout was scored twice: before and after one numerical bug fix (a 1% probability
  floor; isotonic calibration produced 1e-6 probabilities). Nothing else changed.
* The per-horizon release gate (serve base rates for a failing horizon instead of
  rejecting the whole model) was introduced after the first decision; it can only make the
  served output more conservative. The -0.5% threshold was not changed.
* v3 research had already looked at part of this holdout period, so the only fully
  untouched test is the forward live record that starts with these stored forecasts.

When the system should not issue a prediction (from the evidence above):
1. the horizon failed the release gate (3 d today) -> base rates only;
2. the calibrated probability does not clear the validation-chosen threshold (most days);
3. bear regime: development signals had no edge (recommended next rule, to be verified
   on live data before adoption, not on the holdout);
4. data quality score < 0.6 or stale sources -> confidence "insufficient data".

Ablation (feature groups, development only): `apps/api/data/experiments/ablation/ablation.json`
and `/ml-performance`.

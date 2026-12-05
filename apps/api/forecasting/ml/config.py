"""Settings for the v4 ML forecasting system.

Everything here is a design choice made *before* looking at results, and is listed in
one place so that every experiment and every production run uses the same values.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path

DATA_DIR = Path(os.environ.get(
    "FORECAST_DATA_DIR", Path(__file__).resolve().parents[2] / "data"))

ASSETS = ("BTC", "ETH", "BNB", "SOL", "XRP", "ADA", "DOGE", "AVAX")
MARKET_ASSET = "BTC"

HORIZONS = (1, 3, 7, 14)
PRIMARY_HORIZON = 7
CLASSES = ("BEARISH", "NEUTRAL", "BULLISH")  # encoded 0, 1, 2

# Costs per side of a trade: taker fee + slippage (Binance spot, no discounts).
FEE_PER_SIDE = 0.001
SLIPPAGE_PER_SIDE = 0.0005
ROUND_TRIP_COST = 2 * (FEE_PER_SIDE + SLIPPAGE_PER_SIDE)

# The last FINAL_HOLDOUT_DAYS of labelled data are never used for any decision
# (features, models, thresholds). They are scored once, at the end of an experiment.
FINAL_HOLDOUT_DAYS = 365

# Walk-forward on the development period.
FOLD_DAYS = 180
FIRST_TEST_DATE = "2021-01-01"
WARMUP_FOLDS = 3  # out-of-sample folds used only to fit the stacker/calibrator/threshold
EMBARGO_DAYS = 2

# Abstention: never issue a signal unless the validation data supported it.
MIN_SIGNAL_COVERAGE = 0.03
MAX_SHOWN_PROBABILITY = 0.97  # never show certainty
MIN_PROBABILITY = 0.01  # and never rule a class out (isotonic maps can output ~0)


@dataclass
class ExperimentConfig:
    horizons: tuple = HORIZONS
    assets: tuple = ASSETS
    models: tuple = ("logreg", "random_forest", "lightgbm", "xgboost", "catboost")
    feature_groups: tuple | None = None  # None = all available
    # the halving cycle has only 2-3 occurrences in the data: not learnable, tested in ablation only
    exclude_groups: tuple = ("cycle",)
    holdout_days: int = FINAL_HOLDOUT_DAYS
    fold_days: int = FOLD_DAYS
    first_test_date: str = FIRST_TEST_DATE
    warmup_folds: int = WARMUP_FOLDS
    embargo_days: int = EMBARGO_DAYS
    score_holdout: bool = True
    tag: str = "experiment"
    extra: dict = field(default_factory=dict)

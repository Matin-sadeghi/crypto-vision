from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Asset:
    symbol: str
    name: str


@dataclass
class PredictionRecord:
    """One forecast for one coin and horizon, kept so it can be scored when its target date arrives."""

    symbol: str
    horizon: int
    base_date: date
    base_price: float
    target_date: date
    prob_up: float
    direction: str  # UP | DOWN | NEUTRAL
    median_price: float | None
    low_price: float | None  # 10th percentile
    high_price: float | None  # 90th percentile
    model_version: str
    status: str = "pending"  # pending | done
    actual_price: float | None = None
    actual_change_pct: float | None = None
    correct: bool | None = None
    within_band: bool | None = None
    id: int | None = None

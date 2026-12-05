"""Time-ordered splits with purging and embargo.

All splits are by *date* across the whole panel, so no coin's future can inform
another coin's past.

  final holdout   the last `holdout_days` of dates: never touched until the final score.
  development     everything earlier whose label ends before the holdout starts.
  walk-forward    expanding window; test blocks of `fold_days`. Training rows are purged
                  so their label window [D, D+h] ends before the test block starts, plus
                  an embargo of a few days (serial correlation in features).
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class Fold:
    index: int
    train_end: pd.Timestamp  # last training date (inclusive)
    test_start: pd.Timestamp
    test_end: pd.Timestamp  # inclusive


def split_holdout(dates: pd.DatetimeIndex, last_date: pd.Timestamp, h: int, holdout_days: int):
    """Returns (dev_mask, holdout_mask) over `dates` for horizon h."""
    holdout_start = last_date - pd.Timedelta(days=holdout_days)
    dev = dates < holdout_start - pd.Timedelta(days=h)  # dev labels end before the holdout starts
    hold = dates >= holdout_start
    return np.asarray(dev), np.asarray(hold), holdout_start


def walk_forward(dev_dates: pd.DatetimeIndex, h: int, first_test: str, fold_days: int, embargo: int) -> list[Fold]:
    start, end = pd.Timestamp(first_test), dev_dates.max()
    folds, i = [], 0
    while start <= end:
        stop = min(start + pd.Timedelta(days=fold_days - 1), end)
        folds.append(Fold(i, start - pd.Timedelta(days=h + embargo), start, stop))
        start, i = stop + pd.Timedelta(days=1), i + 1
    # drop a tiny trailing fold
    if len(folds) > 1 and (folds[-1].test_end - folds[-1].test_start).days < fold_days // 3:
        last = folds.pop()
        folds[-1] = Fold(folds[-1].index, folds[-1].train_end, folds[-1].test_start, last.test_end)
    return folds


def mask(dates: pd.Index, start=None, end=None) -> np.ndarray:
    m = np.ones(len(dates), dtype=bool)
    if start is not None:
        m &= np.asarray(dates >= start)
    if end is not None:
        m &= np.asarray(dates <= end)
    return m

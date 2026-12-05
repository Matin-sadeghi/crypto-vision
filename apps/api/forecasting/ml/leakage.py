"""Leakage audit: rebuilding features from data truncated at a cutoff must give exactly the
same values, for every date before the cutoff, as building from the full data set."""

import shutil
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from .data.store import DataStore
from .features import build_panel


def truncated_store(src: DataStore, cutoff: pd.Timestamp) -> DataStore:
    tmp = Path(tempfile.mkdtemp(prefix="cv-leak-"))
    dst = DataStore(tmp)
    for p in (src.root / "raw").glob("*/*.parquet"):
        df = pd.read_parquet(p)
        df = df[(pd.to_datetime(df["available_at"]) <= cutoff) & (pd.to_datetime(df["ts"]) <= cutoff)]
        out = dst.root / "raw" / p.parent.name / p.name
        out.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(out, index=False)
    return dst


def audit(cutoff: str, store: DataStore | None = None, assets=None) -> dict:
    """Compare features for dates D with decision time D+1 <= cutoff."""
    store = store or DataStore()
    cutoff = pd.Timestamp(cutoff)
    kw = {"assets": assets} if assets else {}
    full = build_panel(store, **kw).X
    cut_store = truncated_store(store, cutoff)
    try:
        cut = build_panel(cut_store, **kw).X
    finally:
        shutil.rmtree(cut_store.root, ignore_errors=True)
    last = cutoff - pd.Timedelta(days=1)
    a = full[full.index.get_level_values("date") <= last]
    b = cut[cut.index.get_level_values("date") <= last].reindex(a.index)[a.columns]
    diff = ~np.isclose(a.to_numpy(), b.to_numpy(), equal_nan=True, rtol=1e-7, atol=1e-10)
    bad = pd.Series(diff.sum(axis=0), index=a.columns)
    return {"rows": int(len(a)), "leaking_columns": bad[bad > 0].sort_values(ascending=False).to_dict()}

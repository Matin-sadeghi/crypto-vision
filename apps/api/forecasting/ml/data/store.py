"""Point-in-time data store: one Parquet file per (dataset, key) plus a manifest.

Every row carries
  ts            start of the period the value describes (UTC, naive)
  available_at  the earliest moment the value could have been known (UTC, naive)
  source        where it came from
so features can be joined "as of" a decision time without looking ahead.

The manifest records, per series, the source, when it was last fetched, its coverage
and the last error, so missing or broken sources are visible instead of silent.
"""

import json
import threading
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from ..config import DATA_DIR

_lock = threading.Lock()


def utcnow() -> pd.Timestamp:
    return pd.Timestamp(datetime.now(timezone.utc)).tz_localize(None)


class DataStore:
    def __init__(self, root: Path | str = DATA_DIR):
        self.root = Path(root)
        (self.root / "raw").mkdir(parents=True, exist_ok=True)
        self.manifest_path = self.root / "manifest.json"

    # ---------- series ----------
    def path(self, dataset: str, key: str) -> Path:
        return self.root / "raw" / dataset / f"{key}.parquet"

    def load(self, dataset: str, key: str) -> pd.DataFrame | None:
        p = self.path(dataset, key)
        if not p.exists():
            return None
        return pd.read_parquet(p)

    def save(self, dataset: str, key: str, df: pd.DataFrame, *, source: str, note: str = "",
             merge: bool = True) -> pd.DataFrame:
        """Merge new rows into the stored series (new values win for the same ts)."""
        if df is None or df.empty:
            raise ValueError("empty frame")
        required = {"ts", "available_at"}
        missing = required - set(df.columns)
        if missing:
            raise ValueError(f"missing columns {missing}")
        df = df.copy()
        if "source" not in df.columns:
            df["source"] = source
        old = self.load(dataset, key) if merge else None
        if old is not None and not old.empty:
            df = pd.concat([old, df], ignore_index=True)
        df = df.drop_duplicates("ts", keep="last").sort_values("ts").reset_index(drop=True)
        p = self.path(dataset, key)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        df.to_parquet(tmp, index=False)
        tmp.replace(p)  # atomic: readers never see a half-written file
        self.record(dataset, key, status="ok", source=source, note=note, frame=df)
        return df

    # ---------- manifest ----------
    def manifest(self) -> dict:
        if not self.manifest_path.exists():
            return {}
        return json.loads(self.manifest_path.read_text())

    def record(self, dataset: str, key: str, *, status: str, source: str = "", note: str = "",
               error: str = "", frame: pd.DataFrame | None = None) -> None:
        with _lock:
            m = self.manifest()
            entry = m.get(f"{dataset}/{key}", {})
            entry.update({"dataset": dataset, "key": key, "status": status,
                          "last_attempt": utcnow().isoformat(timespec="seconds")})
            if source:
                entry["source"] = source
            if note:
                entry["note"] = note
            if status == "ok":
                entry["last_success"] = entry["last_attempt"]
                entry["error"] = ""
            else:
                entry["error"] = error[:500]
            if frame is not None and not frame.empty:
                entry.update({
                    "rows": int(len(frame)),
                    "first_ts": frame["ts"].min().isoformat(),
                    "last_ts": frame["ts"].max().isoformat(),
                    "last_available_at": frame["available_at"].max().isoformat(),
                    "sources": sorted(frame["source"].dropna().unique().tolist())
                    if "source" in frame else [source],
                })
            m[f"{dataset}/{key}"] = entry
            tmp = self.manifest_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(m, indent=1, sort_keys=True))
            tmp.replace(self.manifest_path)

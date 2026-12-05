"""Tests of the safeguards the v4 system relies on. No network access."""

import tempfile

import numpy as np
import pandas as pd
from django.test import SimpleTestCase

from forecasting.ml import labels
from forecasting.ml.config import ROUND_TRIP_COST
from forecasting.ml.cv import split_holdout, walk_forward
from forecasting.ml.data.store import DataStore
from forecasting.ml.ensemble import MetaModel, choose_threshold, log_loss
from forecasting.ml.features import _asof
from forecasting.ml.metrics import block_bootstrap_mean, holm, simulate
from forecasting.ml.models import RegimeHMM


def _noise_close(days=900, assets=("A", "B"), seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2020-01-01", periods=days, freq="D")
    return pd.DataFrame({a: 100 * np.exp(np.cumsum(rng.normal(0, 0.03, days))) for a in assets}, index=idx)


class LabelTests(SimpleTestCase):
    def test_forward_return_definition(self):
        close = _noise_close(50)
        vol = pd.DataFrame(0.03, index=close.index, columns=close.columns)
        fr = labels.forward_returns(close, vol, 7)
        d = close.index[10]
        self.assertAlmostEqual(fr.loc[(d, "A"), "r"], np.log(close.at[d + pd.Timedelta(days=7), "A"] / close.at[d, "A"]))
        # the last 7 days have no known outcome and must not be labelled
        self.assertNotIn((close.index[-3], "A"), fr.index)

    def test_three_classes_and_cost_floor(self):
        fr = pd.DataFrame({"r": [0.05, -0.05, 0.001, 0.002], "sigma": [0.01, 0.01, 0.0001, 0.0001]})
        y = labels.make_labels(fr, k=0.5)
        self.assertEqual(list(y), [labels.BULL, labels.BEAR, labels.NEUTRAL, labels.NEUTRAL])  # tiny moves < cost

    def test_width_targets_a_third_neutral(self):
        z = pd.Series(np.random.default_rng(1).normal(size=20000))
        k = labels.fit_width(z)
        self.assertAlmostEqual(float((z.abs() <= k).mean()), 1 / 3, delta=0.01)


class SplitTests(SimpleTestCase):
    def test_purged_walk_forward(self):
        dates = pd.date_range("2019-01-01", "2023-12-31", freq="D")
        h, emb = 7, 2
        folds = walk_forward(dates, h, "2021-01-01", 180, emb)
        self.assertGreater(len(folds), 4)
        for f in folds:
            # every training label window [D, D+h] ends before the test block starts
            self.assertLess(f.train_end + pd.Timedelta(days=h), f.test_start)
        for a, b in zip(folds, folds[1:]):
            self.assertEqual(a.test_end + pd.Timedelta(days=1), b.test_start)  # no gaps, no overlap

    def test_holdout_is_separated(self):
        dates = pd.date_range("2019-01-01", "2023-12-31", freq="D")
        dev, hold, start = split_holdout(dates, dates.max(), 14, 365)
        self.assertFalse((dev & hold).any())
        self.assertLess(dates[dev].max() + pd.Timedelta(days=14), start)


class PointInTimeTests(SimpleTestCase):
    def test_asof_uses_only_published_values(self):
        dates = pd.date_range("2024-01-01", periods=5, freq="D")
        src = pd.DataFrame({"available_at": pd.to_datetime(["2024-01-02 00:00", "2024-01-04 12:00"]), "x": [1.0, 2.0]})
        out = _asof(dates, src, ["x"])
        # decision for D is at D+1 00:00
        self.assertEqual(out["x"].iloc[0], 1.0)  # 01-02 <= 01-02
        self.assertEqual(out["x"].iloc[2], 1.0)  # decision 01-04 00:00: second value not yet published
        self.assertEqual(out["x"].iloc[3], 2.0)

    def test_store_merges_and_records_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            st = DataStore(d)
            t = pd.date_range("2024-01-01", periods=3, freq="D")
            st.save("x", "k", pd.DataFrame({"ts": t, "available_at": t, "v": [1, 2, 3]}), source="s")
            st.save("x", "k", pd.DataFrame({"ts": t[-1:], "available_at": t[-1:], "v": [9]}), source="s")
            df = st.load("x", "k")
            self.assertEqual(list(df["v"]), [1, 2, 9])
            self.assertEqual(st.manifest()["x/k"]["rows"], 3)


class RegimeTests(SimpleTestCase):
    def test_filtered_probabilities_do_not_look_ahead(self):
        close = _noise_close(700, assets=("BTC",))["BTC"]
        obs = RegimeHMM.observations(close)
        hmm = RegimeHMM().fit(obs.iloc[:400])
        full = hmm.filtered(obs)
        cut = hmm.filtered(obs.iloc[:500])
        np.testing.assert_allclose(full.iloc[:500].to_numpy(), cut.to_numpy(), atol=1e-10)
        np.testing.assert_allclose(full.sum(axis=1).to_numpy(), 1.0, atol=1e-8)


class StageTwoTests(SimpleTestCase):
    def test_no_skill_falls_back_to_base_rates_and_abstains(self):
        rng = np.random.default_rng(3)
        n = 6000
        y = rng.choice(3, size=n, p=[0.3, 0.4, 0.3])
        r = rng.normal(0, 0.05, n)
        probs = {m: rng.dirichlet([2, 2, 2], size=n) for m in ("a", "b")}  # pure noise models
        prior = np.tile([0.3, 0.4, 0.3], (n, 1))
        meta = MetaModel(["a", "b"], 7).fit(probs, y, r, np.arange(n), prior)
        p = meta.predict(probs, prior)
        np.testing.assert_allclose(p.sum(axis=1), 1.0, atol=1e-9)
        self.assertLess(p.max(), 0.99)  # never certainty
        self.assertLessEqual(log_loss(p, y), log_loss(prior, y) + 0.01)
        self.assertLess((meta.signals(p) != 0).mean(), 0.05)

    def test_threshold_requires_positive_lower_bound(self):
        rng = np.random.default_rng(4)
        p = rng.dirichlet([1, 1, 1], size=3000)
        r = rng.normal(0, 0.05, 3000)  # unrelated to p
        self.assertIsNone(choose_threshold(p, r, 7)["theta"])


class MetricTests(SimpleTestCase):
    def test_costs_make_always_trading_noise_lose(self):
        close = _noise_close(400)
        rows = pd.DataFrame([(d, a, 1) for d in close.index[:300] for a in close.columns], columns=["date", "asset", "d"])
        flip = rows.copy()
        flip["d"] = np.where(np.arange(len(flip)) % 2 == 0, 1, -1)
        res = simulate(flip, close, 1)
        self.assertGreater(res["costs_paid"], 0)
        self.assertLess(res["avg_trade"], 0.01)
        self.assertAlmostEqual(ROUND_TRIP_COST, 0.003)

    def test_bootstrap_and_holm(self):
        x = np.random.default_rng(0).normal(0, 1, 500)
        ci = block_bootstrap_mean(x, 10)
        self.assertLess(ci["lo"], ci["hi"])
        adj = holm({"a": 0.01, "b": 0.04, "c": 0.5})
        self.assertAlmostEqual(adj["a"], 0.03)
        self.assertAlmostEqual(adj["b"], 0.08)
        self.assertEqual(adj["c"], 0.5)

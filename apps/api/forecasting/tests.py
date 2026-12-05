from datetime import date, timedelta

import numpy as np
import pandas as pd
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from forecasting.application.use_cases.get_forecast import GetForecastUseCase
from forecasting.application.use_cases.prediction_history import PredictionHistoryUseCase
from forecasting.infrastructure.engine import model as engine
from forecasting.infrastructure.forecaster import EngineForecaster
from forecasting.infrastructure.models import ForecastSnapshot, Prediction
from forecasting.infrastructure.repositories import DjangoForecastRepository


def random_walk(days=1100, seed=0, drift=0.0, start="2023-01-01"):
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(drift, 0.03, days)))
    dates = pd.date_range(start, periods=days, freq="D")
    high = close * (1 + np.abs(rng.normal(0, 0.01, days)))
    low = close * (1 - np.abs(rng.normal(0, 0.01, days)))
    return pd.DataFrame({
        "date": dates, "open": close, "high": high, "low": low, "close": close,
        "volume": rng.uniform(1e3, 2e3, days),
    })


class FakeProvider:
    def __init__(self, frames):
        self.frames = frames

    def daily_candles(self, symbol):
        return self.frames[symbol].copy()


class EngineTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.out = engine.forecast(random_walk(seed=1), random_walk(seed=2))

    def test_all_horizons_present_with_valid_probabilities(self):
        self.assertEqual([h.horizon for h in self.out.horizons], list(engine.HORIZONS))
        for h in self.out.horizons:
            self.assertGreaterEqual(h.prob_up, 0.0)
            self.assertLessEqual(h.prob_up, 1.0)

    def test_quantiles_are_ordered(self):
        for h in self.out.horizons:
            values = [h.quantiles[q] for q in engine.QUANTILES]
            self.assertEqual(values, sorted(values))

    def test_no_edge_on_pure_noise(self):
        # A random walk is unpredictable: calibration must keep probabilities near 50%.
        for h in self.out.horizons:
            self.assertLess(abs(h.prob_up - 0.5), 0.15, h.horizon)

    def test_bands_cover_roughly_as_promised(self):
        for h in self.out.horizons[:3]:
            self.assertGreater(h.metrics["band80_coverage"], 0.6)

    def test_backtest_is_out_of_sample(self):
        # Scored calls must start after the minimum training window.
        for h in self.out.horizons:
            self.assertGreater(h.metrics["start_date"], "2024-01-01")


class PatternTests(SimpleTestCase):
    def test_patterns_do_not_look_ahead(self):
        # Appending future days must not change any earlier value.
        from forecasting.infrastructure.engine.patterns import pattern_events, pattern_features

        full = random_walk(days=700, seed=5).set_index("date")
        cut = full.iloc[:500]
        pd.testing.assert_frame_equal(pattern_features(full).iloc[:500], pattern_features(cut))
        pd.testing.assert_frame_equal(pattern_events(full).iloc[:500], pattern_events(cut))

    def test_no_pattern_works_on_pure_noise(self):
        from forecasting.infrastructure.engine.patterns import PATTERNS, pattern_report

        report = pattern_report(random_walk(days=1500, seed=6))
        self.assertEqual({r["key"] for r in report}, set(PATTERNS))
        self.assertFalse([r["key"] for r in report if r["verdict"] in ("works", "opposite")])


class CountingForecaster(EngineForecaster):
    calls = 0

    def run(self, candles, market):
        CountingForecaster.calls += 1
        return super().run(candles, market)


class UseCaseTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.btc = random_walk(seed=3)
        cls.provider = FakeProvider({"BTC": cls.btc, "ETH": random_walk(seed=4)})

    def test_forecast_is_computed_once_per_day_and_saved(self):
        CountingForecaster.calls = 0
        use_case = GetForecastUseCase(self.provider, DjangoForecastRepository(), CountingForecaster())
        first = use_case.execute("eth")
        second = use_case.execute("ETH")
        self.assertEqual(CountingForecaster.calls, 1)
        self.assertEqual(first["horizons"], second["horizons"])
        self.assertEqual(first["symbol"], "ETH")
        self.assertEqual(len(first["path"]), 31)
        self.assertEqual(ForecastSnapshot.objects.count(), 1)
        self.assertEqual(Prediction.objects.filter(symbol="ETH").count(), len(engine.HORIZONS))

    def test_pending_predictions_are_scored_when_target_closes(self):
        last = self.btc["date"].iloc[-1].date()
        base = last - timedelta(days=7)
        base_price = float(self.btc.loc[self.btc["date"].dt.date == base, "close"].iloc[0])
        Prediction.objects.create(
            symbol="BTC", horizon=7, base_date=base, base_price=base_price, target_date=last,
            prob_up=0.7, direction="UP", low_price=0, high_price=1e9, model_version="test",
        )
        Prediction.objects.create(
            symbol="BTC", horizon=30, base_date=last, base_price=1, target_date=last + timedelta(days=30),
            prob_up=0.5, direction="NEUTRAL", model_version="test",
        )
        result = PredictionHistoryUseCase(self.provider, DjangoForecastRepository()).execute("BTC")
        done = Prediction.objects.get(horizon=7)
        actual_up = float(self.btc["close"].iloc[-1]) > base_price
        self.assertEqual(done.status, "done")
        self.assertEqual(done.correct, actual_up)
        self.assertTrue(done.within_band)
        self.assertEqual(Prediction.objects.get(horizon=30).status, "pending")
        self.assertEqual(result["summary"]["resolved"], 1)
        self.assertEqual(result["summary"]["pending"], 1)


    def test_first_call_for_a_day_stands_across_model_versions(self):
        from forecasting.domain.entities import PredictionRecord

        def rec(version, prob):
            return PredictionRecord(
                symbol="BTC", horizon=7, base_date=date(2026, 1, 1), base_price=100.0,
                target_date=date(2026, 1, 8), prob_up=prob, direction="UP", median_price=None,
                low_price=None, high_price=None, model_version=version,
            )

        repo = DjangoForecastRepository()
        repo.save_predictions([rec("2.0", 0.6)])
        repo.save_predictions([rec("3.0", 0.4)])
        self.assertEqual(list(Prediction.objects.values_list("model_version", flat=True)), ["2.0"])


class ApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_requires_authentication(self):
        self.assertEqual(self.client.get("/api/v1/forecast/assets/BTC/").status_code, 401)

    def test_unknown_symbol_is_404(self):
        user = get_user_model().objects.create_user(email="a@example.com", password="pass12345")
        self.client.force_authenticate(user)
        response = self.client.get("/api/v1/forecast/assets/NOPE/")
        self.assertEqual(response.status_code, 404)
        self.assertIn("not a supported", response.json()["message"])

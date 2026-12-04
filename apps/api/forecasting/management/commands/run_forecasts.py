import time

from django.core.management.base import BaseCommand

from forecasting.application.catalog import supported_assets
from forecasting.application.errors import MarketDataUnavailableError, NotEnoughHistoryError
from forecasting.application.use_cases.get_forecast import GetForecastUseCase
from forecasting.application.use_cases.prediction_history import PredictionHistoryUseCase
from forecasting.infrastructure.forecaster import EngineForecaster
from forecasting.infrastructure.market_data import ExchangeMarketDataProvider
from forecasting.infrastructure.repositories import DjangoForecastRepository


class Command(BaseCommand):
    help = "Compute today's forecasts (so the web app opens instantly) and score finished predictions."

    def add_arguments(self, parser):
        parser.add_argument("symbols", nargs="*", help="Coins to forecast (default: all supported)")

    def handle(self, *args, symbols, **options):
        provider, repo = ExchangeMarketDataProvider(), DjangoForecastRepository()
        use_case = GetForecastUseCase(provider, repo, EngineForecaster())
        targets = [s.upper() for s in symbols] or [a.symbol for a in supported_assets()]
        for symbol in targets:
            started = time.time()
            try:
                p = use_case.forecast_payload(symbol)
            except (MarketDataUnavailableError, NotEnoughHistoryError) as exc:
                self.stderr.write(self.style.ERROR(f"{symbol}: {exc}"))
                continue
            week = next(h for h in p["horizons"] if h["horizon"] == 7)
            self.stdout.write(
                f"{symbol:<5} {p['base_date']}  7d: {week['direction']:<7} P(up)={week['prob_up']:.0%}  "
                f"signal {p['signal']['label']} ({p['signal']['reliability']})  "
                f"[{time.time() - started:.1f}s]"
            )
        resolved = PredictionHistoryUseCase(provider, repo).resolve_pending()
        self.stdout.write(self.style.SUCCESS(f"Scored {resolved} finished prediction(s)."))

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from config.api_responses import error_response, success_response
from forecasting.application.catalog import supported_assets
from forecasting.application.errors import (
    MarketDataUnavailableError,
    NotEnoughHistoryError,
    UnknownSymbolError,
)
from forecasting.application.use_cases.get_forecast import GetForecastUseCase
from forecasting.application.use_cases.market_overview import MarketOverviewUseCase
from forecasting.application.use_cases.prediction_history import PredictionHistoryUseCase
from forecasting.infrastructure.forecaster import EngineForecaster
from forecasting.infrastructure.market_data import ExchangeMarketDataProvider
from forecasting.infrastructure.repositories import DjangoForecastRepository
from identity.presentation.api.serializers import ApiErrorResponseSerializer, ApiResponseSerializer


def _handle(fn):
    try:
        return fn()
    except UnknownSymbolError as exc:
        return error_response(str(exc), status_code=status.HTTP_404_NOT_FOUND)
    except NotEnoughHistoryError as exc:
        return error_response(str(exc), status_code=status.HTTP_422_UNPROCESSABLE_ENTITY)
    except MarketDataUnavailableError:
        return error_response(
            "Market data is temporarily unavailable. Please try again shortly.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class AssetListView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        responses={200: ApiResponseSerializer, 401: ApiErrorResponseSerializer},
        summary="Supported coins with live market summary",
    )
    def get(self, request):
        data = MarketOverviewUseCase(ExchangeMarketDataProvider()).execute()
        return success_response(
            {"assets": data, "horizons": list(EngineForecaster.horizons)},
            message="Markets retrieved.",
        )


class AssetForecastView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        responses={
            200: ApiResponseSerializer,
            401: ApiErrorResponseSerializer,
            404: ApiErrorResponseSerializer,
            503: ApiErrorResponseSerializer,
        },
        summary="Full forecast for one coin",
        description=(
            "Price history with indicators, multi-horizon direction probabilities, price ranges, "
            "a day-by-day forecast cone and walk-forward backtest metrics. Computed once per "
            "closed daily candle; the first request of the day can take ~15 seconds."
        ),
    )
    def get(self, request, symbol: str):
        use_case = GetForecastUseCase(
            ExchangeMarketDataProvider(), DjangoForecastRepository(), EngineForecaster()
        )
        return _handle(lambda: success_response(use_case.execute(symbol), message="Forecast ready."))


class PredictionHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=[OpenApiParameter("symbol", str, required=False)],
        responses={200: ApiResponseSerializer, 401: ApiErrorResponseSerializer},
        summary="Saved forecasts and how they turned out",
    )
    def get(self, request):
        use_case = PredictionHistoryUseCase(ExchangeMarketDataProvider(), DjangoForecastRepository())
        symbol = request.query_params.get("symbol") or None
        return _handle(lambda: success_response(use_case.execute(symbol), message="History retrieved."))


class AssetCatalogView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: ApiResponseSerializer}, summary="Supported coins")
    def get(self, request):
        return success_response(
            [{"symbol": a.symbol, "name": a.name} for a in supported_assets()],
            message="Assets retrieved.",
        )


# ============================================================== v4 ML system
def _ml(fn, message):
    from forecasting.application.catalog import get_asset  # noqa: F401  (validates symbols below)
    try:
        return success_response(fn(), message=message)
    except UnknownSymbolError as exc:
        return error_response(str(exc), status_code=status.HTTP_404_NOT_FOUND)
    except (FileNotFoundError, RuntimeError) as exc:
        return error_response(f"ML data not ready: {exc}. Run collect_data and train_ml_model.",
                              status_code=status.HTTP_503_SERVICE_UNAVAILABLE)


class MLOverviewView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: ApiResponseSerializer}, summary="v4: 7-day forecast for every coin")
    def get(self, request):
        from forecasting.ml import api
        return _ml(api.overview, "Overview ready.")


class MLAssetView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: ApiResponseSerializer, 404: ApiErrorResponseSerializer},
                   summary="v4: full analysis of one coin (forecasts, context, drivers, data freshness)")
    def get(self, request, symbol: str):
        from forecasting.application.catalog import get_asset
        from forecasting.ml import api

        def run():
            return api.asset_payload(get_asset(symbol).symbol)
        return _ml(run, "Analysis ready.")


class MLPerformanceView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: ApiResponseSerializer},
                   summary="v4: live performance (7/30/90/180 days), backtest, ablation, model versions")
    def get(self, request):
        from forecasting.ml import api
        return _ml(api.performance_payload, "Performance ready.")


class MLCoverageView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: ApiResponseSerializer}, summary="v4: data sources, coverage and events")
    def get(self, request):
        from forecasting.ml import api
        return _ml(api.coverage_payload, "Coverage ready.")

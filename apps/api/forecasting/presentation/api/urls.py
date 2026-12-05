from django.urls import path

from .views import (AssetCatalogView, AssetForecastView, AssetListView, MLAssetView, MLCoverageView, MLOverviewView,
                    MLPerformanceView, PredictionHistoryView)

urlpatterns = [
    path("markets/", AssetListView.as_view(), name="forecast-markets"),
    path("assets/", AssetCatalogView.as_view(), name="forecast-assets"),
    path("assets/<str:symbol>/", AssetForecastView.as_view(), name="forecast-asset"),
    path("predictions/", PredictionHistoryView.as_view(), name="forecast-predictions"),
    # v4 ML system
    path("ml/overview/", MLOverviewView.as_view(), name="ml-overview"),
    path("ml/assets/<str:symbol>/", MLAssetView.as_view(), name="ml-asset"),
    path("ml/performance/", MLPerformanceView.as_view(), name="ml-performance"),
    path("ml/coverage/", MLCoverageView.as_view(), name="ml-coverage"),
]

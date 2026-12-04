from django.urls import path

from .views import AssetCatalogView, AssetForecastView, AssetListView, PredictionHistoryView

urlpatterns = [
    path("markets/", AssetListView.as_view(), name="forecast-markets"),
    path("assets/", AssetCatalogView.as_view(), name="forecast-assets"),
    path("assets/<str:symbol>/", AssetForecastView.as_view(), name="forecast-asset"),
    path("predictions/", PredictionHistoryView.as_view(), name="forecast-predictions"),
]

from django.contrib import admin

from .infrastructure.models import ForecastSnapshot, Prediction


@admin.register(Prediction)
class PredictionAdmin(admin.ModelAdmin):
    list_display = ("symbol", "horizon", "base_date", "target_date", "direction", "prob_up",
                    "status", "actual_change_pct", "correct", "model_version")
    list_filter = ("symbol", "horizon", "status", "direction", "model_version")


@admin.register(ForecastSnapshot)
class ForecastSnapshotAdmin(admin.ModelAdmin):
    list_display = ("symbol", "base_date", "model_version", "created_at")
    list_filter = ("symbol", "model_version")
    exclude = ("payload",)

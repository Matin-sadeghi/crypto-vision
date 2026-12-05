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


from .infrastructure.models import MLEvent, MLModelVersion, MLPrediction  # noqa: E402


@admin.register(MLModelVersion)
class MLModelVersionAdmin(admin.ModelAdmin):
    list_display = ("version", "status", "data_end", "created_at", "promoted_at")
    list_filter = ("status",)


@admin.register(MLPrediction)
class MLPredictionAdmin(admin.ModelAdmin):
    list_display = ("symbol", "horizon", "base_date", "signal", "confidence", "p_bullish", "p_bearish",
                    "status", "actual_return", "signal_correct", "model_version")
    list_filter = ("symbol", "horizon", "status", "signal", "model_version")
    exclude = ("payload",)


@admin.register(MLEvent)
class MLEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "kind", "severity", "message")
    list_filter = ("kind", "severity")

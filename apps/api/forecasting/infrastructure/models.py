from django.db import models


class ForecastSnapshot(models.Model):
    """A full forecast for one coin, computed once per closed daily candle."""

    symbol = models.CharField(max_length=20)
    base_date = models.DateField()
    model_version = models.CharField(max_length=20)
    payload = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["symbol", "base_date", "model_version"], name="uniq_forecast_snapshot"
            )
        ]
        ordering = ["-base_date", "symbol"]

    def __str__(self):
        return f"{self.symbol} {self.base_date} v{self.model_version}"


class Prediction(models.Model):
    STATUS_CHOICES = [("pending", "Pending"), ("done", "Done")]
    DIRECTION_CHOICES = [("UP", "Up"), ("DOWN", "Down"), ("NEUTRAL", "Neutral")]

    symbol = models.CharField(max_length=20, db_index=True)
    horizon = models.PositiveSmallIntegerField()
    base_date = models.DateField()
    base_price = models.FloatField()
    target_date = models.DateField(db_index=True)
    prob_up = models.FloatField()
    direction = models.CharField(max_length=8, choices=DIRECTION_CHOICES)
    median_price = models.FloatField(null=True, blank=True)
    low_price = models.FloatField(null=True, blank=True)
    high_price = models.FloatField(null=True, blank=True)
    model_version = models.CharField(max_length=20)
    status = models.CharField(max_length=8, choices=STATUS_CHOICES, default="pending")
    actual_price = models.FloatField(null=True, blank=True)
    actual_change_pct = models.FloatField(null=True, blank=True)
    correct = models.BooleanField(null=True, blank=True)
    within_band = models.BooleanField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["symbol", "horizon", "base_date", "model_version"],
                name="uniq_prediction",
            )
        ]
        ordering = ["-base_date", "symbol", "horizon"]

    def __str__(self):
        return f"{self.symbol} {self.horizon}d from {self.base_date}: {self.direction}"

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


# ============================================================== v4 ML system
class MLModelVersion(models.Model):
    """Every trained model bundle, its evaluation and its life cycle (traceable forever)."""

    STATUS = [("candidate", "Candidate"), ("champion", "Champion"), ("retired", "Retired"),
              ("rejected", "Rejected")]

    version = models.CharField(max_length=40, unique=True)
    status = models.CharField(max_length=10, choices=STATUS, default="candidate")
    created_at = models.DateTimeField(auto_now_add=True)
    promoted_at = models.DateTimeField(null=True, blank=True)
    retired_at = models.DateTimeField(null=True, blank=True)
    data_end = models.DateField()
    config = models.JSONField()
    summary = models.JSONField(help_text="Out-of-sample evaluation per horizon")
    report_tag = models.CharField(max_length=80)
    decision = models.JSONField(default=dict, blank=True, help_text="Champion/challenger comparison")
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.version} ({self.status})"


class MLPrediction(models.Model):
    """One stored forecast (coin, horizon, day), scored after it expires."""

    symbol = models.CharField(max_length=20, db_index=True)
    horizon = models.PositiveSmallIntegerField()
    base_date = models.DateField(db_index=True)
    target_date = models.DateField(db_index=True)
    expires_at = models.DateTimeField()
    base_price = models.FloatField()
    model_version = models.CharField(max_length=40, db_index=True)
    official = models.BooleanField(default=True, help_text="First call for this coin/horizon/day")
    p_bearish = models.FloatField()
    p_neutral = models.FloatField()
    p_bullish = models.FloatField()
    predicted_class = models.CharField(max_length=8)
    signal = models.CharField(max_length=10)  # BULLISH | BEARISH | NO_SIGNAL
    confidence = models.CharField(max_length=20)
    threshold = models.FloatField(null=True, blank=True)
    expected_return = models.FloatField()
    return_low = models.FloatField()
    return_high = models.FloatField()
    class_threshold_return = models.FloatField()
    data_quality = models.FloatField()
    payload = models.JSONField(help_text="Per-model probabilities, prior, drivers, data quality detail")
    created_at = models.DateTimeField(auto_now_add=True)

    status = models.CharField(max_length=8, default="pending")  # pending | done
    actual_price = models.FloatField(null=True, blank=True)
    actual_return = models.FloatField(null=True, blank=True)
    actual_class = models.CharField(max_length=8, blank=True)
    class_correct = models.BooleanField(null=True, blank=True)
    signal_correct = models.BooleanField(null=True, blank=True, help_text="Null when no signal was issued")
    signal_net_return = models.FloatField(null=True, blank=True)
    within_interval = models.BooleanField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["symbol", "horizon", "base_date", "model_version"],
                                               name="uniq_ml_prediction")]
        ordering = ["-base_date", "symbol", "horizon"]

    def __str__(self):
        return f"{self.symbol} {self.horizon}d {self.base_date}: {self.signal}"


class MLPerformanceLog(models.Model):
    """Live (resolved) performance per model and window, recorded at each evaluation."""

    evaluated_at = models.DateTimeField(auto_now_add=True)
    model_version = models.CharField(max_length=40)
    model_name = models.CharField(max_length=30)  # ensemble | logreg | ... | prior
    horizon = models.PositiveSmallIntegerField()
    window_days = models.PositiveSmallIntegerField()
    metrics = models.JSONField()

    class Meta:
        ordering = ["-evaluated_at"]


class MLEvent(models.Model):
    """Monitoring events: drift, degradation, regime change, retraining, promotions, data errors."""

    created_at = models.DateTimeField(auto_now_add=True)
    kind = models.CharField(max_length=30, db_index=True)
    severity = models.CharField(max_length=10, default="info")  # info | warning | critical
    message = models.TextField()
    details = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]

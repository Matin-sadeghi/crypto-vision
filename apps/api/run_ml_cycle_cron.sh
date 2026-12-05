#!/usr/bin/env bash
# Daily at 00:20 UTC (after the daily candle closes), from cron:
#   20 0 * * * /path/to/apps/api/run_ml_cycle_cron.sh
# Collects new data, scores expired forecasts, runs drift / degradation / regime checks,
# retrains through champion/challenger when needed, and stores today's forecasts.
set -u
cd "$(dirname "$0")"
mkdir -p logs
exec /usr/bin/flock -n /tmp/crypto-vision-ml.lock \
  .venv/bin/python manage.py run_ml_cycle >> logs/ml_cycle.log 2>&1

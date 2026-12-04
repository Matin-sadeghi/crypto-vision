#!/usr/bin/env bash
# Hourly from cron: records today's forecast for every coin (once per daily candle)
# and scores finished predictions. Later runs on the same day only score.
set -u
cd "$(dirname "$0")"
mkdir -p logs
exec /usr/bin/flock -n /tmp/crypto-vision-forecasts.lock \
  .venv/bin/python manage.py run_forecasts >> logs/forecasts.log 2>&1

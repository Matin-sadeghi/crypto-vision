# Crypto Vision

A monorepo application built with **Next.js** and **Django REST Framework (DRF)**.

## Tech Stack

### Frontend
- Next.js
- React
- TypeScript

### Backend
- Python
- Django
- Django REST Framework

## Project Structure

```text
crypto-vision/
├── apps/
│   ├── web/              # Next.js frontend
│   └── api/              # Django REST API
│       ├── config/       # Django project configuration
│       ├── manage.py
│       └── .venv/        # Python virtual environment (not committed)
├── packages/             # Shared packages (optional)
├── infra/                # Infrastructure configuration
├── scripts/              # Development scripts
├── docs/                 # Project documentation
├── .env.example
├── .gitignore
├── compose.yaml
├── package.json
└── README.md
```

## Prerequisites

Make sure the following tools are installed:

- Node.js (LTS)
- npm
- Python 3
- Git

## Getting Started

### 1. Clone the repository

```bash
git clone <repository-url>
cd crypto-vision
```

### 2. Install frontend dependencies

```bash
npm install
```

### 3. Set up the backend

```bash
cd apps/api

python3 -m venv .venv
source .venv/bin/activate

pip install django djangorestframework
pip freeze > requirements.txt
```

If the Django project has not been created yet, initialize it:

```bash
django-admin startproject config .
```

Return to the repository root:

```bash
cd ../..
```

### 4. Run database migrations

```bash
cd apps/api
source .venv/bin/activate
python manage.py migrate
```

### 5. Run the application

From the repository root:

```bash
npm run dev
```

This command starts both the frontend and backend concurrently.

## AI price forecasts

The `forecasting` Django app (backend) and `features/forecast` (frontend) turn daily candles
into multi-horizon forecasts (1, 3, 7, 14, 30 days): chance of going up, a median price and
50%/80%/90% price ranges, scored by a purged walk-forward backtest.

Model 3.0 adds classic chart patterns (candlesticks, market structure, support/resistance,
breakouts, RSI divergence, ADX, Ichimoku, squeeze, double tops/bottoms) and the halving
cycle as features, and trains on all available history. Each coin page also shows which
patterns are on the chart today and how often each one actually came true for that coin.
Funding rates, futures basis, taker flow and the Fear & Greed index were tested and left
out: they did not improve the out-of-sample score.

```bash
cd apps/api
.venv/bin/pip install -r requirements.txt   # numpy, pandas, scikit-learn, requests
.venv/bin/python manage.py migrate
.venv/bin/python manage.py run_forecasts    # precompute today's forecasts (~30 s per coin)
.venv/bin/python manage.py import_legacy_predictions /path/to/predictions.csv  # optional
```

Forecasts are computed once per closed daily candle and stored, so only the first visit
of the day is slow. Running `run_forecasts` daily (e.g. cron at 00:15 UTC) keeps pages fast
and scores predictions whose target date has passed.

Pages: `/dashboard` (market overview, signal board, track record) and
`/ai-analysis/<SYMBOL>` (price + forecast cone, horizons, indicators, backtest).
API: `/api/v1/forecast/markets/`, `/api/v1/forecast/assets/<SYMBOL>/`, `/api/v1/forecast/predictions/`.

## v4 ML forecasting system (`forecasting/ml/`)

Three-class (BULLISH / NEUTRAL / BEARISH) forecasts for 1, 3, 7 and 14 days with
volatility- and cost-aware class thresholds, built for honest out-of-sample evaluation.
Design, audit of v3 and results: [`docs/research/01-v4-ml-system.md`](docs/research/01-v4-ml-system.md).

```bash
cd apps/api
.venv/bin/pip install -r requirements.txt          # adds lightgbm, xgboost, catboost, hmmlearn, pyarrow
.venv/bin/python manage.py migrate
.venv/bin/python manage.py collect_data             # point-in-time data store in apps/api/data (first run ~1 h)
.venv/bin/python manage.py train_ml_model           # experiment + holdout + bundle + champion/challenger (~30 min)
.venv/bin/python manage.py run_ablation             # feature-group ablation (development period only)
.venv/bin/python manage.py predict_ml               # store today's forecasts
.venv/bin/python manage.py evaluate_ml              # score expired forecasts, drift / degradation / regime checks
.venv/bin/python manage.py run_ml_cycle             # all of the above, daily (cron: run_ml_cycle_cron.sh, 00:20 UTC)
.venv/bin/python manage.py run_ml_experiment --tag x --exclude cycle,intraday   # research runs
.venv/bin/python manage.py decide_ml_model <version>  # re-run the release decision
```

Pages: `/ml-analysis/<SYMBOL>` (per-coin analysis), `/ml-performance` (live 7/30/90/180-day
results, walk-forward and holdout backtests vs baselines, calibration, ablation, versions),
`/ml-data` (sources, coverage, freshness, monitoring events).
API: `/api/v1/forecast/ml/{overview,assets/<SYMBOL>,performance,coverage}/`.

## Development URLs

| Service | URL |
|---|---|
| Next.js | http://localhost:3000 |
| Django | http://localhost:8000 |
| Django Admin | http://localhost:8000/admin |

## Environment Variables

Create environment files based on `.env.example`.

Never commit secrets, API keys, or production credentials to version control.

## API

The backend exposes REST API endpoints through Django REST Framework.

Recommended API prefix:

```text
/api/v1/
```

## Git Workflow

- Create a separate branch for each feature or bug fix.
- Keep frontend and backend changes organized.
- Write tests for new functionality.
- Never commit environment files, virtual environments, or generated build files.

## License

Add a license here if the project will be publicly distributed.

export type Direction = 'UP' | 'DOWN' | 'NEUTRAL';

export type SparkPoint = { date: string; close: number };

export type MarketSummary = {
  symbol: string;
  name: string;
  date: string;
  price: number;
  change_1d: number | null;
  change_7d: number | null;
  change_30d: number | null;
  change_365d: number | null;
  high_52w: number;
  low_52w: number;
  volume_1d: number;
  volatility_30d: number;
  sparkline: SparkPoint[];
  error?: undefined;
};

export type MarketError = { symbol: string; name: string; error: string };

export type MarketsResponse = {
  assets: (MarketSummary | MarketError)[];
  horizons: number[];
};

export type QuantileKey = 'p05' | 'p10' | 'p25' | 'p50' | 'p75' | 'p90' | 'p95';

export type HorizonMetrics = {
  samples: number;
  start_date: string;
  end_date: string;
  accuracy: number;
  baseline_accuracy: number;
  up_rate: number;
  brier: number;
  raw_brier: number;
  baseline_brier: number;
  confident_share: number;
  confident_accuracy: number | null;
  band80_coverage: number;
  median_abs_error: number;
  naive_abs_error: number;
  strategy_return: number;
  buy_hold_return: number;
};

export type HorizonForecast = {
  horizon: number;
  target_date: string;
  prob_up: number;
  direction: Direction;
  strength: 'weak' | 'moderate' | 'strong';
  expected_return: number;
  median_return: number;
  prices: Record<QuantileKey, number>;
  metrics: HorizonMetrics;
  calibration: { prob_shrink: number; median_shrink: number; raw_prob_up: number };
};

export type PathPoint = { date: string; day: number } & Record<QuantileKey, number>;

export type HistoryPoint = {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  sma20: number | null;
  sma50: number | null;
  sma200: number | null;
  bb_upper: number | null;
  bb_lower: number | null;
  rsi: number | null;
  macd: number | null;
  macd_signal: number | null;
  macd_hist: number | null;
};

export type Signal = {
  score: number;
  label: 'Bullish' | 'Lean bullish' | 'Neutral' | 'Lean bearish' | 'Bearish';
  skill_score: number;
  accuracy_edge: number;
  reliability: 'Proven edge' | 'Slight edge' | 'No proven edge';
};

export type Driver = { feature: string; label: string; value: number | null; impact: number };

export type Technical = {
  key: string;
  label: string;
  value: number | null;
  state: 'bullish' | 'bearish' | 'neutral';
  note: string;
  percentile?: number;
};

export type ChartPattern = {
  key: string;
  /** What technical-analysis books expect after the pattern. */
  expected: Direction;
  /** event = a one-off signal (counted once); state = a condition that persists. */
  kind: 'event' | 'state';
  active: boolean;
  last_seen: string | null;
  occurrences: number;
  /** Share of past occurrences where the books' call came true 7 days later. */
  hit_rate: number | null;
  /** How often the same thing happened on an ordinary day. */
  base_rate: number | null;
  avg_return: number | null;
  verdict: 'works' | 'no_better' | 'opposite' | 'too_few';
};

export type BacktestPoint = {
  date: string;
  prob_up: number;
  actual_return: number;
  correct: boolean;
};

export type Forecast = {
  symbol: string;
  name: string;
  model_version: string;
  generated_at: string;
  base_date: string;
  base_price: number;
  daily_volatility: number;
  market: MarketSummary;
  history: HistoryPoint[];
  technicals: Technical[];
  horizons: HorizonForecast[];
  path: PathPoint[];
  signal: Signal;
  drivers: Driver[];
  /** Added in model 3.0. */
  patterns?: ChartPattern[];
  backtest: Record<string, BacktestPoint[]>;
};

export type TrackScore = {
  total: number;
  resolved: number;
  pending: number;
  directional: number;
  correct: number;
  accuracy: number | null;
  band_hits: number;
  band_coverage: number | null;
};

export type SavedPrediction = {
  id: number;
  symbol: string;
  horizon: number;
  base_date: string;
  base_price: number;
  target_date: string;
  prob_up: number;
  direction: Direction;
  median_price: number | null;
  low_price: number | null;
  high_price: number | null;
  model_version: string;
  status: 'pending' | 'done';
  actual_price: number | null;
  actual_change_pct: number | null;
  correct: boolean | null;
  within_band: boolean | null;
};

export type PredictionHistory = {
  summary: TrackScore;
  by_horizon: ({ horizon: number } & TrackScore)[];
  by_symbol: ({ symbol: string } & TrackScore)[];
  predictions: SavedPrediction[];
};

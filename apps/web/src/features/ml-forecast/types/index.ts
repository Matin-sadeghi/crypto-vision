export type MlClass = 'BEARISH' | 'NEUTRAL' | 'BULLISH';
export type MlSignal = 'BULLISH' | 'BEARISH' | 'NO_SIGNAL';
export type MlConfidence = 'high' | 'medium' | 'low' | 'insufficient_data';

export type EvalSection = {
  rows: number;
  accuracy: number;
  balanced_accuracy: number;
  directional_accuracy: number;
  log_loss_skill: number;
  brier_skill: number;
  signal_coverage: number;
  signal_accuracy: number | null;
  signal_avg_net_return: number | null;
  sharpe: number | null;
  buy_hold_sharpe: number | null;
  prior_accuracy: number;
  interval_coverage: number | null;
  p_value_vs_prior: number | null;
};

export type MlDriver = { feature: string; group: string; value: number | null; impact: number };

export type MlPrediction = {
  horizon: number;
  base_date: string;
  target_date: string;
  expires_at: string;
  base_price: number;
  model_version: string;
  probabilities: Record<MlClass, number>;
  predicted_class: MlClass;
  signal: MlSignal;
  confidence: MlConfidence;
  threshold: number | null;
  expected_return: number;
  return_interval: { level: number; low: number; high: number };
  price_interval: { low: number; high: number } | null;
  class_threshold_return: number;
  data_quality: { score: number; groups: Record<string, number>; stale_sources: string[] } | null;
  drivers: MlDriver[];
  per_model: Record<string, number[]>;
  prior: number[] | null;
  evaluation: { development: EvalSection | null; holdout: EvalSection | null; scored_period?: string[]; holdout_start?: string } | null;
  stage2: { calibration: string; prior_blend: number; weights: Record<string, number> } | null;
  created_at: string;
  status: string;
  actual_return: number | null;
  actual_class: string;
};

export type MlMarket = {
  symbol: string;
  name: string;
  price: number;
  date: string;
  change_1d: number | null;
  change_7d: number | null;
  change_30d: number | null;
  change_365d: number | null;
};

export type Freshness = {
  series: string;
  dataset: string;
  state: 'fresh' | 'stale' | 'missing' | 'error';
  source: string;
  last: string | null;
  age_hours: number | null;
  rows: number;
  history_days: number | null;
  error: string;
  note: string;
};

export type MlAsset = {
  symbol: string;
  market: MlMarket;
  predictions: MlPrediction[];
  primary_horizon: number;
  context: {
    technical: Record<string, number | null>;
    derivatives: Record<string, number | null>;
    sentiment: Record<string, unknown> & {
      headlines?: { title: string; score: number; time: string; feed: string }[];
    };
    trend: 'uptrend' | 'downtrend' | 'sideways';
    market_regime: 'bull' | 'bear' | 'sideways' | null;
    btc_influence: { beta_90d: number; corr_90d: number; corr_30d: number; r2_90d: number; btc_ret_7d: number } | null;
    groups: Record<string, string>;
  };
  history: ({ date: string } & Record<string, number | null>)[];
  freshness: Freshness[];
  model: { version: string; data_end: string; promoted_at: string | null } | null;
  generated_at: string;
};

export type MlOverview = {
  assets: { market: MlMarket; prediction: MlPrediction | null; signals: Record<string, MlSignal> }[];
  horizons: number[];
  primary_horizon: number;
  model_version: string | null;
};

export type LiveHorizon = {
  ensemble: {
    n: number;
    accuracy: number;
    balanced_accuracy: number;
    log_loss: number;
    prior_log_loss: number;
    log_loss_skill: number;
    brier: number;
    directional_accuracy: number | null;
    prior_accuracy: number;
  };
  signals: { count: number; coverage: number; accuracy: number | null; avg_net_return: number | null; win_rate: number | null };
  interval_coverage: number;
  buy_hold_avg_return: number;
  models: Record<string, { n: number; accuracy: number; log_loss_skill: number; directional_accuracy: number | null }>;
  by_symbol: Record<string, { n: number; accuracy: number; signals: number; signal_accuracy: number | null }>;
};

export type LiveWindow = { window_days: number; resolved: number; pending: number; horizons: Record<string, LiveHorizon> };

export type ModelMetrics = {
  accuracy: number;
  balanced_accuracy: number;
  f1_macro: number;
  precision_macro: number;
  recall_macro: number;
  log_loss: number;
  brier: number;
  log_loss_skill: number;
  brier_skill: number;
  roc_auc_ovr: number | null;
  directional_accuracy: number;
  p_value_vs_prior: number | null;
  signals: { signals: number; coverage: number; directional_accuracy: number | null; precision: number | null; avg_net_return: number | null };
  trading: {
    strategy_total_return?: number;
    strategy_sharpe?: number;
    strategy_max_drawdown?: number;
    win_rate?: number | null;
    profit_factor?: number | null;
    trades?: number;
    costs_paid?: number;
  };
};

export type CurvePoint = { bin: string; predicted: number; observed: number; n: number };

export type BreakdownRow = {
  rows: number;
  class_distribution: Record<MlClass, number>;
  models: Record<string, { accuracy: number; log_loss_skill: number; directional_accuracy: number; signal_coverage: number; signal_accuracy: number | null; signal_avg_net_return: number | null }>;
  prior_accuracy: number;
};

export type BacktestSection = {
  rows: number;
  dates: number;
  models: Record<string, ModelMetrics>;
  baselines: Record<string, Record<string, unknown>>;
  confusion_matrix: number[][];
  per_class: Record<MlClass, { precision: number; recall: number; f1: number; support: number }>;
  class_distribution: Record<MlClass, number>;
  calibration_curve: Record<MlClass, { curve: CurvePoint[]; ece: number }>;
  return_forecast: { interval_level: number; interval_coverage: number; interval_mean_width: number; expected_return_mae: number; zero_forecast_mae: number; expected_return_corr: number } | null;
  equity: { date: string; value: number }[] | null;
  buy_hold_equity: { date: string; value: number }[] | null;
  long_only: Record<string, number | null>;
  by_regime: Record<string, BreakdownRow>;
  by_year: Record<string, BreakdownRow>;
  by_asset: Record<string, BreakdownRow>;
};

export type BacktestHorizon = {
  scored_period: string[];
  holdout_start: string;
  folds: number;
  development?: BacktestSection;
  holdout?: BacktestSection;
  holdout_stage2?: { weights: Record<string, number>; calibration: { chosen: string; prior_blend: number }; threshold: { theta: number | null; lcb?: number; coverage?: number; reason?: string } };
};

export type AblationResult = {
  horizon: number;
  models: string[];
  reference: { log_loss: number; log_loss_skill: number; directional_accuracy: number };
  groups: Record<string, { log_loss_skill: number; delta_log_loss_when_removed: number | null; ci90: (number | null)[]; verdict: string; directional_accuracy: number }>;
  redundancy: { a: string; b: string; rho: number; group_a: string; group_b: string }[];
};

export type MlPerformance = {
  live: Record<string, LiveWindow>;
  backtest: Record<string, BacktestHorizon> | null;
  multiple_testing: Record<string, number> | null;
  ablation: AblationResult | null;
  model: { version: string; data_end: string; config: Record<string, unknown>; decision: Record<string, unknown> } | null;
  versions: { version: string; status: string; data_end: string; created_at: string; decision: Record<string, unknown> }[];
};

export type MlCoverage = {
  series: (Freshness & { first: string | null; key: string; sources: string[]; last_success: string | null })[];
  groups: Record<string, { description: string; source: string; overall: number; recent: number; features: number }>;
  events: { created_at: string; kind: string; severity: string; message: string }[];
  data_end: string;
};

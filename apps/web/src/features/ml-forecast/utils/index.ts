import type { MlClass, MlConfidence, MlSignal } from '../types';

export const CLASS_LABEL: Record<MlClass, string> = {
  BULLISH: 'صعودی',
  NEUTRAL: 'خنثی',
  BEARISH: 'نزولی',
};

export const CLASS_COLOR: Record<MlClass, string> = {
  BULLISH: 'var(--chart-up)',
  NEUTRAL: 'var(--color-text-secondary)',
  BEARISH: 'var(--chart-down)',
};

export const SIGNAL_LABEL: Record<MlSignal, string> = {
  BULLISH: 'سیگنال صعودی',
  BEARISH: 'سیگنال نزولی',
  NO_SIGNAL: 'بدون سیگنال (خودداری از پیش‌بینی)',
};

export const CONFIDENCE_LABEL: Record<MlConfidence, string> = {
  high: 'اطمینان نسبتاً بالا',
  medium: 'اطمینان متوسط',
  low: 'اطمینان پایین',
  insufficient_data: 'داده‌ی ناکافی',
};

export const CONFIDENCE_TONE: Record<MlConfidence, 'success' | 'info' | 'warning' | 'danger'> = {
  high: 'success',
  medium: 'info',
  low: 'warning',
  insufficient_data: 'danger',
};

export const TREND_LABEL = { uptrend: 'روند صعودی', downtrend: 'روند نزولی', sideways: 'بدون روند مشخص' } as const;
export const REGIME_LABEL: Record<string, string> = { bull: 'بازار صعودی', bear: 'بازار نزولی', sideways: 'بازار خنثی' };

export const MODEL_LABEL: Record<string, string> = {
  ensemble: 'ترکیب مدل‌ها (Ensemble)',
  logreg: 'رگرسیون لجستیک',
  random_forest: 'جنگل تصادفی',
  lightgbm: 'LightGBM',
  xgboost: 'XGBoost',
  catboost: 'CatBoost',
};

export const BASELINE_LABEL: Record<string, string> = {
  class_prior: 'نرخ پایه‌ی تاریخی',
  majority_class: 'همیشه کلاس اکثریت',
  random_guess: 'حدس تصادفی',
  persistence_momentum: 'ادامه‌ی حرکت قبلی',
  buy_and_hold: 'خرید و نگهداری',
};

export const GROUP_LABEL: Record<string, string> = {
  momentum: 'مومنتوم',
  trend: 'روند (EMA/MACD)',
  volatility: 'نوسان',
  volume: 'حجم و VWAP',
  levels: 'سقف و کف‌ها',
  patterns: 'الگوهای نموداری',
  intraday: 'درون‌روزی (۱۵د/۱س/۴س)',
  derivatives: 'مشتقات',
  sentiment: 'احساسات بازار',
  macro: 'اقتصاد کلان',
  market: 'ساختار بازار و BTC',
  onchain: 'آن‌چین',
  calendar: 'تقویم',
  cycle: 'چرخه‌ی هاوینگ',
  regime: 'رژیم بازار (HMM)',
  other: 'سایر',
};

export const FEATURE_LABEL: Record<string, string> = {
  ret_1: 'بازده ۱ روزه',
  ret_3: 'بازده ۳ روزه',
  ret_7: 'بازده ۷ روزه',
  ret_14: 'بازده ۱۴ روزه',
  ret_30: 'بازده ۳۰ روزه',
  ret_60: 'بازده ۶۰ روزه',
  ret_90: 'بازده ۹۰ روزه',
  rsi_14: 'RSI (۱۴)',
  rsi_7: 'RSI (۷)',
  stoch_14: 'استوکاستیک',
  stoch_rsi_14: 'Stochastic RSI',
  mom_z_30: 'مومنتوم ۳۰ روزه (نسبت به نوسان)',
  mom_z_7: 'مومنتوم ۷ روزه (نسبت به نوسان)',
  px_ema20: 'فاصله از EMA20',
  px_ema50: 'فاصله از EMA50',
  px_ema100: 'فاصله از EMA100',
  px_ema200: 'فاصله از EMA200',
  macd_hist: 'هیستوگرام MACD',
  adx: 'قدرت روند (ADX)',
  di_spread: '+DI منهای −DI',
  bb_pos: 'موقعیت در باند بولینگر',
  bb_width: 'پهنای باند بولینگر',
  atr_14: 'ATR (۱۴)',
  vol_30: 'نوسان ۳۰ روزه',
  vol_pctile_365: 'صدک نوسان در یک سال',
  vwap_dist_20: 'فاصله از VWAP ۲۰ روزه',
  poc_dist_90: 'فاصله از پرحجم‌ترین سطح قیمت (۹۰ روز)',
  obv_slope_20: 'روند OBV',
  funding_1d: 'نرخ تأمین مالی (۱ روز)',
  funding_7d: 'نرخ تأمین مالی (۷ روز)',
  funding_z_90: 'نرخ تأمین مالی نسبت به ۹۰ روز',
  basis_1d: 'اختلاف قیمت پرپچوال و اسپات',
  basis_7d: 'بیسیس ۷ روزه',
  oi_chg_1: 'تغییر Open Interest (۱ روز)',
  oi_chg_7: 'تغییر Open Interest (۷ روز)',
  oi_chg_30: 'تغییر Open Interest (۳۰ روز)',
  fut_taker_buy_7: 'سهم خرید فعال در فیوچرز',
  fut_spot_volume_z_180: 'حجم فیوچرز به اسپات',
  oi_to_volume_z_180: 'Open Interest به حجم',
  long_short_ratio: 'نسبت لانگ به شورت حساب‌ها',
  fng: 'شاخص ترس و طمع',
  fng_chg_7: 'تغییر ۷ روزه‌ی ترس و طمع',
  btc_ret_7: 'بازده ۷ روزه‌ی بیت‌کوین',
  btc_ret_30: 'بازده ۳۰ روزه‌ی بیت‌کوین',
  rel_ret_7: 'قدرت نسبی در برابر BTC (۷ روز)',
  rel_ret_30: 'قدرت نسبی در برابر BTC (۳۰ روز)',
  corr_btc_30: 'همبستگی با BTC (۳۰ روز)',
  beta_btc_90: 'بتای BTC (۹۰ روز)',
  breadth_above50: 'سهم ارزهای بالای میانگین ۵۰ روزه',
  btc_eth_dominance_chg_30: 'تغییر سلطه‌ی BTC در برابر ETH',
  dxy_ret_20: 'تغییر شاخص دلار (۲۰ روز)',
  us10y_chg_20: 'تغییر بازده اوراق ۱۰ ساله',
  spx_ret_20: 'بازده S&P 500 (۲۰ روز)',
  ndx_ret_20: 'بازده نزدک (۲۰ روز)',
  vix_z_250: 'VIX نسبت به یک سال',
  btc_mvrv_z_365: 'MVRV بیت‌کوین (نسبت به یک سال)',
  btc_exch_netflow_7: 'خالص ورود BTC به صرافی‌ها',
  btc_active_addr_7_365: 'آدرس‌های فعال BTC',
  hmm_bull: 'احتمال رژیم صعودی (HMM)',
  hmm_bear: 'احتمال رژیم نزولی (HMM)',
  hmm_side: 'احتمال رژیم خنثی (HMM)',
};

export const featureLabel = (f: string) => FEATURE_LABEL[f] ?? f;

export const STATE_LABEL: Record<string, string> = {
  fresh: 'به‌روز',
  stale: 'قدیمی',
  missing: 'ناموجود',
  error: 'خطا در آخرین دریافت',
};

export const STATE_TONE: Record<string, 'success' | 'warning' | 'danger' | 'info'> = {
  fresh: 'success',
  stale: 'warning',
  missing: 'danger',
  error: 'warning',
};

/** Never show certainty, and keep the display honest about rounding. */
export const pct = (v: number | null | undefined, digits = 0) => {
  if (v === null || v === undefined || !Number.isFinite(v)) return '—';
  const capped = Math.min(Math.max(v, 0), 0.99);
  return new Intl.NumberFormat('fa-IR', { style: 'percent', maximumFractionDigits: digits }).format(capped);
};

export const num = (v: number | null | undefined, digits = 2) =>
  v === null || v === undefined || !Number.isFinite(v)
    ? '—'
    : new Intl.NumberFormat('fa-IR', { maximumFractionDigits: digits }).format(v);

export const formatDateTime = (iso: string) =>
  new Date(iso).toLocaleString('fa-IR', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC' }) + ' UTC';

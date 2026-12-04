import type { Direction, HorizonForecast, Signal, Technical } from '../types';
import { callProbability, formatNumber, formatPct, formatProb } from './format';

export const DIRECTION_LABEL: Record<Direction, string> = {
  UP: 'صعودی',
  DOWN: 'نزولی',
  NEUTRAL: 'بدون جهت',
};

/** What the model says, in one plain sentence fragment: «بالا می‌رود» … */
export const DIRECTION_VERB: Record<Direction, string> = {
  UP: 'قیمت بالا می‌رود',
  DOWN: 'قیمت پایین می‌آید',
  NEUTRAL: 'نظر قطعی درباره‌ی جهت ندارد',
};

export const STRENGTH_LABEL = { weak: 'ضعیف', moderate: 'متوسط', strong: 'قوی' } as const;

/** e.g. «۵۹٪ احتمال افزایش» / «۵۵٪ احتمال کاهش» / «تقریباً ۵۰-۵۰» */
export const callChance = (direction: Direction, probUp: number) =>
  direction === 'NEUTRAL'
    ? `تقریباً ۵۰-۵۰؛ ${formatProb(probUp)} احتمال افزایش`
    : `${formatProb(callProbability(direction, probUp))} احتمال ${direction === 'UP' ? 'افزایش' : 'کاهش'}`;

export const horizonCall = (h: HorizonForecast) =>
  h.direction === 'NEUTRAL' ? DIRECTION_LABEL.NEUTRAL : `${DIRECTION_LABEL[h.direction]} ${STRENGTH_LABEL[h.strength]}`;

export const SIGNAL_LABEL: Record<Signal['label'], string> = {
  Bullish: 'صعودی',
  'Lean bullish': 'متمایل به صعود',
  Neutral: 'خنثی',
  'Lean bearish': 'متمایل به نزول',
  Bearish: 'نزولی',
};

export const RELIABILITY_LABEL: Record<Signal['reliability'], string> = {
  'Proven edge': 'برتری اثبات‌شده',
  'Slight edge': 'برتری اندک',
  'No proven edge': 'بدون برتری اثبات‌شده',
};

export const DRIVER_LABEL: Record<string, string> = {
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
  px_sma7: 'قیمت نسبت به میانگین ۷ روزه',
  px_sma20: 'قیمت نسبت به میانگین ۲۰ روزه',
  px_sma50: 'قیمت نسبت به میانگین ۵۰ روزه',
  px_sma100: 'قیمت نسبت به میانگین ۱۰۰ روزه',
  px_sma200: 'قیمت نسبت به میانگین ۲۰۰ روزه',
  sma20_sma50: 'تقاطع میانگین ۲۰ و ۵۰',
  sma50_sma200: 'تقاطع میانگین ۵۰ و ۲۰۰',
  macd_hist: 'هیستوگرام MACD',
  macd: 'خط MACD',
  sma50_slope: 'شیب روند ۵۰ روزه',
  vol_ewm: 'نوسان (EWMA)',
  vol_7: 'نوسان ۷ روزه',
  vol_30: 'نوسان ۳۰ روزه',
  vol_90: 'نوسان ۹۰ روزه',
  vol_ratio_7_30: 'نوسان کوتاه‌مدت به میان‌مدت',
  vol_ratio_30_90: 'نوسان میان‌مدت به بلندمدت',
  vol_pctile_365: 'رتبه‌ی نوسان در یک سال',
  atr_14: 'میانگین دامنه‌ی واقعی (ATR)',
  range: 'دامنه‌ی نوسان روزانه',
  bb_pos: 'جایگاه در باند بولینگر',
  bb_width: 'پهنای باند بولینگر',
  skew_30: 'چولگی بازده ۳۰ روزه',
  dist_high_30: 'فاصله از سقف ۳۰ روزه',
  dist_low_30: 'فاصله از کف ۳۰ روزه',
  dist_high_90: 'فاصله از سقف ۹۰ روزه',
  dist_low_90: 'فاصله از کف ۹۰ روزه',
  dist_high_365: 'فاصله از سقف یک‌ساله',
  dist_low_365: 'فاصله از کف یک‌ساله',
  volume_ratio_7_30: 'حجم ۷ روزه به ۳۰ روزه',
  volume_ratio_1_30: 'حجم امروز به میانگین ۳۰ روزه',
  obv_slope_20: 'روند حجم تعادلی (OBV)',
  up_days_14: 'سهم روزهای مثبت (۱۴ روز)',
  mkt_ret_7: 'بازده ۷ روزه‌ی بیت‌کوین',
  mkt_ret_30: 'بازده ۳۰ روزه‌ی بیت‌کوین',
  mkt_px_sma50: 'بیت‌کوین نسبت به میانگین ۵۰ روزه',
  rel_ret_7: 'قدرت نسبی در برابر بیت‌کوین (۷ روز)',
  rel_ret_30: 'قدرت نسبی در برابر بیت‌کوین (۳۰ روز)',
  mkt_corr_30: 'همبستگی با بیت‌کوین (۳۰ روز)',
};

export const COIN_NAME: Record<string, string> = {
  BTC: 'بیت‌کوین',
  ETH: 'اتریوم',
  BNB: 'بی‌ان‌بی',
  SOL: 'سولانا',
  XRP: 'ریپل',
  ADA: 'کاردانو',
  DOGE: 'دوج‌کوین',
  AVAX: 'آوالانچ',
};

export const coinName = (symbol: string, fallback?: string) => COIN_NAME[symbol] ?? fallback ?? symbol;

export const technicalText = (t: Technical): { label: string; note: string } => {
  const v = t.value ?? 0;
  switch (t.key) {
    case 'rsi':
      return {
        label: 'RSI (۱۴)',
        note: v >= 70 ? `${formatNumber(v)} — اشباع خرید` : v <= 30 ? `${formatNumber(v)} — اشباع فروش` : `${formatNumber(v)} — محدوده‌ی عادی`,
      };
    case 'macd':
      return { label: 'MACD', note: t.state === 'bullish' ? 'مومنتوم بالای خط سیگنال' : 'مومنتوم زیر خط سیگنال' };
    case 'sma50':
    case 'sma200': {
      const n = t.key === 'sma50' ? '۵۰' : '۲۰۰';
      return {
        label: `قیمت نسبت به میانگین ${n} روزه`,
        note: `${formatPct(Math.abs(v) / 100, 1, false)} ${v >= 0 ? 'بالاتر از' : 'پایین‌تر از'} میانگین`,
      };
    }
    case 'cross':
      return {
        label: 'روند ۵۰ / ۲۰۰ روزه',
        note: t.state === 'bullish' ? 'میانگین ۵۰ بالای ۲۰۰ (تقاطع طلایی)' : 'میانگین ۵۰ زیر ۲۰۰ (تقاطع مرگ)',
      };
    case 'bollinger':
      return {
        label: 'جایگاه در باند بولینگر',
        note: v > 100 ? 'بالای باند بالایی' : v < 0 ? 'زیر باند پایینی' : `${formatPct(v / 100, 0, false)} از کف تا سقف باند`,
      };
    case 'volatility':
      return {
        label: 'نوسان ۳۰ روزه (سالانه)',
        note: `${formatPct(v / 100, 0, false)}${t.percentile !== undefined ? ` — بیشتر از ${formatPct(t.percentile, 0, false)} روزهای یک سال اخیر` : ''}`,
      };
    default:
      return { label: t.label, note: t.note };
  }
};

export const TECH_STATE_LABEL = { bullish: 'صعودی', bearish: 'نزولی', neutral: 'خنثی' } as const;

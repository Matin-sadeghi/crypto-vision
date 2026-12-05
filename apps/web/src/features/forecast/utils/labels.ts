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
  'Proven edge': 'برتری معنادار در آزمون',
  'Slight edge': 'برتری اندک',
  'No proven edge': 'بدون برتری معنادار',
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
  cdl_body: 'بدنه‌ی کندل امروز',
  cdl_upper_wick: 'سایه‌ی بالایی کندل',
  cdl_lower_wick: 'سایه‌ی پایینی کندل',
  cdl_engulf_5: 'کندل‌های پوشا (۵ روز)',
  cdl_hammer_star_5: 'چکش در برابر ستاره‌ی دنباله‌دار (۵ روز)',
  cdl_doji_5: 'کندل‌های دوجی (۵ روز)',
  cdl_soldiers_crows: 'سه سرباز سفید / سه کلاغ سیاه',
  streak: 'روزهای مثبت یا منفی پیاپی',
  struct_hh: 'سقف‌های بالاتر / پایین‌تر',
  struct_hl: 'کف‌های بالاتر / پایین‌تر',
  struct_trend: 'ساختار بازار (سقف و کف‌ها)',
  dist_swing_hi_atr: 'فاصله از آخرین سقف',
  dist_swing_lo_atr: 'فاصله از آخرین کف',
  sr_resist_5pct: 'سطوح مقاومت بالای قیمت',
  sr_support_5pct: 'سطوح حمایت زیر قیمت',
  breakout_20: 'شکست سقف/کف ۲۰ روزه',
  breakout_55: 'شکست سقف/کف ۵۵ روزه',
  breakout_20_vol: 'شکست همراه با حجم',
  rsi_divergence_10: 'واگرایی RSI',
  adx: 'قدرت روند (ADX)',
  di_spread: 'جهت روند (+DI در برابر -DI)',
  adx_trend: 'قدرت و جهت روند',
  ichi_cloud: 'قیمت نسبت به ابر ایچیموکو',
  ichi_tk: 'تنکان در برابر کیجون (ایچیموکو)',
  squeeze_days: 'فشردگی نوسان (اسکوییز)',
  bb_width_pctile: 'رتبه‌ی پهنای باند بولینگر',
  days_since_cross: 'زمان از آخرین تقاطع ۵۰/۲۰۰',
  drawdown_ath: 'فاصله از سقف تاریخی',
  double_top_bottom: 'سقف یا کف دوقلو',
  weekend: 'آخر هفته',
  dow_sin: 'روز هفته',
  dow_cos: 'روز هفته',
  halving_phase_sin: 'مرحله‌ی چرخه‌ی هاوینگ',
  halving_phase_cos: 'مرحله‌ی چرخه‌ی هاوینگ',
};

/** Persian name and what the books claim, for each chart pattern. */
export const PATTERN_TEXT: Record<string, { name: string; claim: string }> = {
  bull_engulfing: { name: 'پوشای صعودی', claim: 'کندل سبزی که کندل قرمز قبلی را کامل می‌پوشاند؛ نشانه‌ی برگشت به بالا' },
  bear_engulfing: { name: 'پوشای نزولی', claim: 'کندل قرمزی که کندل سبز قبلی را کامل می‌پوشاند؛ نشانه‌ی برگشت به پایین' },
  hammer: { name: 'چکش', claim: 'بعد از ریزش، کندلی با سایه‌ی پایینی بلند؛ نشانه‌ی پایان ریزش' },
  shooting_star: { name: 'ستاره‌ی دنباله‌دار', claim: 'بعد از رشد، کندلی با سایه‌ی بالایی بلند؛ نشانه‌ی پایان رشد' },
  three_soldiers: { name: 'سه سرباز سفید', claim: 'سه کندل سبز پیاپی با پایانی بالاتر؛ نشانه‌ی ادامه‌ی صعود' },
  three_crows: { name: 'سه کلاغ سیاه', claim: 'سه کندل قرمز پیاپی با پایانی پایین‌تر؛ نشانه‌ی ادامه‌ی نزول' },
  breakout_20: { name: 'شکست سقف ۲۰ روزه', claim: 'بسته شدن بالای بالاترین قیمت ۲۰ روز اخیر؛ شروع حرکت صعودی' },
  breakdown_20: { name: 'شکست کف ۲۰ روزه', claim: 'بسته شدن زیر پایین‌ترین قیمت ۲۰ روز اخیر؛ شروع حرکت نزولی' },
  breakout_55: { name: 'شکست سقف ۵۵ روزه', claim: 'قانون معروف «لاک‌پشت‌ها»: شکست سقف ۵۵ روزه یعنی خرید' },
  breakdown_55: { name: 'شکست کف ۵۵ روزه', claim: 'قانون «لاک‌پشت‌ها»: شکست کف ۵۵ روزه یعنی فروش' },
  bullish_divergence: { name: 'واگرایی مثبت RSI', claim: 'قیمت کف پایین‌تر زده ولی RSI نه؛ فشار فروش در حال تمام شدن است' },
  bearish_divergence: { name: 'واگرایی منفی RSI', claim: 'قیمت سقف بالاتر زده ولی RSI نه؛ قدرت خریداران در حال تمام شدن است' },
  golden_cross: { name: 'تقاطع طلایی', claim: 'میانگین ۵۰ روزه از بالای ۲۰۰ روزه عبور می‌کند؛ شروع بازار صعودی' },
  death_cross: { name: 'تقاطع مرگ', claim: 'میانگین ۵۰ روزه به زیر ۲۰۰ روزه می‌رود؛ شروع بازار نزولی' },
  double_bottom: { name: 'کف دوقلو (W)', claim: 'دو کف هم‌سطح و شکست خط گردن به بالا؛ برگشت صعودی' },
  double_top: { name: 'سقف دوقلو (M)', claim: 'دو سقف هم‌سطح و شکست خط گردن به پایین؛ برگشت نزولی' },
  uptrend_structure: { name: 'ساختار صعودی', claim: 'سقف‌ها و کف‌های بالاتر (HH و HL)؛ روند صعودی ادامه دارد' },
  downtrend_structure: { name: 'ساختار نزولی', claim: 'سقف‌ها و کف‌های پایین‌تر (LH و LL)؛ روند نزولی ادامه دارد' },
  strong_uptrend_adx: { name: 'روند صعودی قوی (ADX)', claim: 'ADX بالای ۲۵ و ‎+DI بالاتر؛ روند صعودی قدرتمند است' },
  strong_downtrend_adx: { name: 'روند نزولی قوی (ADX)', claim: 'ADX بالای ۲۵ و ‎-DI بالاتر؛ روند نزولی قدرتمند است' },
  above_cloud: { name: 'بالای ابر ایچیموکو', claim: 'قیمت بالای ابر کومو؛ بازار در فاز صعودی است' },
  below_cloud: { name: 'زیر ابر ایچیموکو', claim: 'قیمت زیر ابر کومو؛ بازار در فاز نزولی است' },
  squeeze: { name: 'فشردگی نوسان (اسکوییز)', claim: 'باند بولینگر داخل کانال کلتنر؛ به‌زودی حرکت بزرگی (به یک سمت) می‌آید' },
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

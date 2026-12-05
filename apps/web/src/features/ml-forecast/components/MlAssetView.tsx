'use client';

import { DsSkeleton } from '@crypto/ui';
import { AlertTriangle, Clock, Database, RefreshCw } from 'lucide-react';
import Link from 'next/link';
import { useMemo, useState } from 'react';
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

import { ROUTES } from '~/constants';
import { errorMessage } from '~/features/forecast/components/AssetForecastView';
import { CoinBadge } from '~/features/forecast/components/MarketCard';
import {
  ChangeText,
  ChartTooltipBox,
  LegendSwatch,
  Pill,
  RiskBanner,
  SectionCard,
  Segmented,
  StatTile,
  TooltipRow,
} from '~/features/forecast/components/primitives';
import { formatAxisPrice, formatDate, formatPct, formatPrice } from '~/features/forecast/utils';

import { useMlAsset } from '../hooks';
import type { MlAsset, MlClass, MlPrediction } from '../types';
import {
  CLASS_COLOR,
  CLASS_LABEL,
  CONFIDENCE_LABEL,
  CONFIDENCE_TONE,
  featureLabel,
  formatDateTime,
  GROUP_LABEL,
  MODEL_LABEL,
  num,
  pct,
  REGIME_LABEL,
  SIGNAL_LABEL,
  STATE_LABEL,
  STATE_TONE,
  TREND_LABEL,
} from '../utils';

const ASSETS = ['BTC', 'ETH', 'BNB', 'SOL', 'XRP', 'ADA', 'DOGE', 'AVAX'];
const CLASSES: MlClass[] = ['BULLISH', 'NEUTRAL', 'BEARISH'];

const CoinTabs = ({ current }: { current: string }) => (
  <nav className="flex flex-wrap gap-1.5" aria-label="انتخاب ارز">
    {ASSETS.map((s) => {
      const active = s === current;
      return (
        <Link
          key={s}
          href={ROUTES.DASHBOARD.ML_ANALYSIS_ASSET(s)}
          aria-current={active ? 'page' : undefined}
          className="rounded-lg px-2.5 py-1 text-xs font-semibold"
          style={{
            backgroundColor: active ? 'var(--color-primary)' : 'var(--color-card-background)',
            color: active ? 'var(--color-text-yellow-btn)' : 'var(--color-text-secondary)',
            border: `1px solid ${active ? 'transparent' : 'var(--color-border)'}`,
          }}
        >
          {s}
        </Link>
      );
    })}
  </nav>
);

/* ---------------------------------------------------------------- 3–7, 14, 16: the forecast */
const ProbabilityRows = ({ p }: { p: MlPrediction }) => (
  <div className="space-y-2.5">
    {CLASSES.map((c) => (
      <div key={c}>
        <div className="mb-1 flex justify-between text-sm">
          <span style={{ color: CLASS_COLOR[c] }} className="font-semibold">
            احتمال {CLASS_LABEL[c]}
          </span>
          <span className="tabular font-bold">{pct(p.probabilities[c])}</span>
        </div>
        <div dir="ltr" className="h-2 overflow-hidden rounded-full" style={{ backgroundColor: 'var(--chart-grid)' }}>
          <div
            className="h-full rounded-full"
            style={{ width: `${Math.min(p.probabilities[c], 0.99) * 100}%`, backgroundColor: CLASS_COLOR[c] }}
          />
        </div>
      </div>
    ))}
    {p.prior && (
      <p className="text-xs leading-6" style={{ color: 'var(--color-text-muted)' }}>
        برای مقایسه، نرخ پایه‌ی تاریخی (بدون مدل): صعودی {pct(p.prior[2])}، خنثی {pct(p.prior[1])}، نزولی{' '}
        {pct(p.prior[0])}. «صعودی» یعنی رشد بیش از <bdi>{formatPct(Math.expm1(p.class_threshold_return), 1)}</bdi> در{' '}
        {num(p.horizon, 0)} روز (آستانه بر اساس نوسان همین ارز و هزینه‌ی معامله).
      </p>
    )}
  </div>
);

const ForecastHero = ({ p, market }: { p: MlPrediction; market: MlAsset['market'] }) => {
  const sig = p.signal;
  const color = sig === 'BULLISH' ? 'var(--chart-up)' : sig === 'BEARISH' ? 'var(--chart-down)' : 'var(--color-text-secondary)';
  const dq = p.data_quality?.score ?? null;
  return (
    <SectionCard
      title={`پیش‌بینی ${num(p.horizon, 0)} روز آینده`}
      subtitle={`بر اساس کندل بسته‌شده‌ی ${formatDate(p.base_date, true)} · نسخه‌ی مدل ${p.model_version}`}
      actions={<Pill tone={CONFIDENCE_TONE[p.confidence]}>{CONFIDENCE_LABEL[p.confidence]}</Pill>}
    >
      <div className="grid gap-5 md:grid-cols-2">
        <div className="space-y-4">
          <div className="rounded-xl border p-4" style={{ borderColor: color }}>
            <div className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
              خروجی سیستم
            </div>
            <div className="mt-1 text-2xl font-bold" style={{ color }}>
              {SIGNAL_LABEL[sig]}
            </div>
            <p className="mt-2 text-xs leading-6" style={{ color: 'var(--color-text-secondary)' }}>
              {sig === 'NO_SIGNAL'
                ? `محتمل‌ترین حالت «${CLASS_LABEL[p.predicted_class]}» است، اما احتمال آن از آستانه‌ای که روی داده‌های اعتبارسنجی سودآور بوده بالاتر نیست؛ برای همین سیستم سیگنال صادر نمی‌کند.`
                : `احتمال این حالت از آستانه‌ی ${pct(p.threshold ?? 0)} که روی داده‌های اعتبارسنجی (نه داده‌ی آزمون) انتخاب شده بالاتر است.`}
            </p>
          </div>
          <ProbabilityRows p={p} />
        </div>
        <div className="space-y-3 text-sm">
          <Row label="قیمت فعلی" value={formatPrice(market.price)} />
          <Row label="بازده مورد انتظار" value={<bdi>{formatPct(p.expected_return, 2)}</bdi>} />
          <Row
            label={`بازه‌ی احتمالی بازده (${num(p.return_interval.level * 100, 0)}٪)`}
            value={
              <span className="tabular">
                از <bdi>{formatPct(p.return_interval.low, 1)}</bdi> تا <bdi>{formatPct(p.return_interval.high, 1)}</bdi>
              </span>
            }
          />
          {p.price_interval && (
            <Row
              label="بازه‌ی قیمت در تاریخ هدف"
              value={
                <span className="tabular">
                  <bdi>{formatPrice(p.price_interval.low)}</bdi> تا <bdi>{formatPrice(p.price_interval.high)}</bdi>
                </span>
              }
            />
          )}
          <Row label="امتیاز کیفیت داده" value={dq === null ? '—' : pct(dq)} />
          <Row label="تاریخ هدف" value={formatDate(p.target_date, true)} />
          <Row label="انقضای پیش‌بینی" value={formatDateTime(p.expires_at)} />
          <Row label="زمان ثبت پیش‌بینی" value={formatDateTime(p.created_at)} />
          {p.data_quality && p.data_quality.stale_sources.length > 0 && (
            <div className="flex gap-2 rounded-lg p-2 text-xs" style={{ color: 'var(--color-warning)' }}>
              <AlertTriangle className="size-4 shrink-0" aria-hidden />
              منابع قدیمی: {p.data_quality.stale_sources.join('، ')}
            </div>
          )}
        </div>
      </div>
    </SectionCard>
  );
};

const Row = ({ label, value }: { label: React.ReactNode; value: React.ReactNode }) => (
  <div className="flex items-center justify-between gap-3 border-b pb-2" style={{ borderColor: 'var(--color-border)' }}>
    <span style={{ color: 'var(--color-text-secondary)' }}>{label}</span>
    <span className="font-semibold">{value}</span>
  </div>
);

/* ---------------------------------------------------------------- horizons */
const HorizonTable = ({ preds, selected, onSelect }: { preds: MlPrediction[]; selected: number; onSelect: (h: number) => void }) => (
  <SectionCard title="همه‌ی افق‌ها" subtitle="پیش‌بینی ۱، ۳، ۷ و ۱۴ روزه با همان روش؛ برای جزئیات روی هر ردیف بزنید.">
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr style={{ color: 'var(--color-text-secondary)' }} className="text-xs">
            <th className="p-2 text-start">افق</th>
            <th className="p-2">صعودی</th>
            <th className="p-2">خنثی</th>
            <th className="p-2">نزولی</th>
            <th className="p-2">خروجی</th>
            <th className="p-2">بازه‌ی ۸۰٪ بازده</th>
            <th className="p-2">مهارت در آزمون*</th>
          </tr>
        </thead>
        <tbody>
          {preds.map((p) => {
            const skill = p.evaluation?.holdout?.log_loss_skill ?? null;
            return (
              <tr
                key={p.horizon}
                onClick={() => onSelect(p.horizon)}
                className="cursor-pointer border-t text-center"
                style={{
                  borderColor: 'var(--color-border)',
                  backgroundColor: p.horizon === selected ? 'color-mix(in srgb, var(--color-primary) 10%, transparent)' : undefined,
                }}
              >
                <td className="p-2 text-start font-semibold">{num(p.horizon, 0)} روز</td>
                {(['BULLISH', 'NEUTRAL', 'BEARISH'] as MlClass[]).map((c) => (
                  <td key={c} className="tabular p-2" style={{ color: CLASS_COLOR[c] }}>
                    {pct(p.probabilities[c])}
                  </td>
                ))}
                <td className="p-2">
                  <Pill tone={p.signal === 'NO_SIGNAL' ? 'neutral' : p.signal === 'BULLISH' ? 'success' : 'danger'}>
                    {p.signal === 'NO_SIGNAL' ? 'بدون سیگنال' : CLASS_LABEL[p.signal]}
                  </Pill>
                </td>
                <td className="tabular p-2">
                  <bdi>{formatPct(p.return_interval.low, 1)}</bdi> … <bdi>{formatPct(p.return_interval.high, 1)}</bdi>
                </td>
                <td className="tabular p-2" style={{ color: skill !== null && skill > 0 ? 'var(--chart-up)' : 'var(--color-text-secondary)' }}>
                  {skill === null ? '—' : formatPct(skill, 1)}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
    <p className="mt-3 text-xs leading-6" style={{ color: 'var(--color-text-muted)' }}>
      * بهبود Log Loss نسبت به نرخ پایه‌ی تاریخی روی ۳۶۵ روز آخر که در هیچ تصمیمی استفاده نشده (Holdout). صفر یعنی مدل
      چیزی بیش از نرخ پایه نمی‌داند؛ منفی یعنی بدتر از آن.
    </p>
  </SectionCard>
);

/* ---------------------------------------------------------------- chart */
const PriceChart = ({ asset, p }: { asset: MlAsset; p?: MlPrediction }) => {
  const [range, setRange] = useState(180);
  const data = useMemo(() => {
    const rows: Record<string, unknown>[] = asset.history.slice(-range).map((r) => ({ ...r }));
    if (p?.price_interval) {
      const last = rows[rows.length - 1] as { close: number };
      rows[rows.length - 1] = { ...rows[rows.length - 1], band: [last.close, last.close] };
      rows.push({ date: p.target_date, band: [p.price_interval.low, p.price_interval.high], forecast: true });
    }
    return rows;
  }, [asset.history, range, p]);
  const lines = [
    { key: 'close', label: 'قیمت', color: 'var(--chart-1)' },
    { key: 'ema20', label: 'EMA20', color: 'var(--chart-3)' },
    { key: 'ema50', label: 'EMA50', color: 'var(--chart-4)' },
    { key: 'ema200', label: 'EMA200', color: 'var(--chart-2)' },
  ];
  return (
    <SectionCard
      title="نمودار قیمت و بازه‌ی پیش‌بینی"
      actions={
        <Segmented
          ariaLabel="بازه‌ی زمانی"
          value={range}
          onChange={setRange}
          options={[
            { value: 90, label: '۳ ماه' },
            { value: 180, label: '۶ ماه' },
            { value: 365, label: '۱ سال' },
          ]}
        />
      }
    >
      <div className="mb-2 flex flex-wrap gap-3">
        {lines.map((l) => (
          <LegendSwatch key={l.key} color={l.color} label={l.label} />
        ))}
        <LegendSwatch color="var(--chart-2)" kind="area" label="بازه‌ی ۸۰٪ پیش‌بینی" />
      </div>
      <div dir="ltr" className="h-80">
        <ResponsiveContainer>
          <ComposedChart data={data}>
            <CartesianGrid stroke="var(--chart-grid)" vertical={false} />
            <XAxis dataKey="date" tickFormatter={(d) => formatDate(d)} minTickGap={40} tick={{ fontSize: 11 }} stroke="var(--chart-axis)" />
            <YAxis domain={['auto', 'auto']} tickFormatter={formatAxisPrice} width={70} tick={{ fontSize: 11 }} stroke="var(--chart-axis)" />
            <Tooltip
              content={({ active, payload }) =>
                active && payload?.length ? (
                  <ChartTooltipBox>
                    <div className="mb-1 font-semibold">{formatDate(String(payload[0].payload.date), true)}</div>
                    {payload[0].payload.close != null && <TooltipRow label="قیمت" value={formatPrice(Number(payload[0].payload.close))} />}
                    {Array.isArray(payload[0].payload.band) && payload[0].payload.forecast && (
                      <TooltipRow
                        label="بازه‌ی ۸۰٪"
                        value={`${formatPrice(payload[0].payload.band[0])} – ${formatPrice(payload[0].payload.band[1])}`}
                      />
                    )}
                  </ChartTooltipBox>
                ) : null
              }
            />
            <Area dataKey="band" stroke="none" fill="var(--chart-2)" fillOpacity={0.25} isAnimationActive={false} />
            {lines.map((l) => (
              <Line key={l.key} dataKey={l.key} stroke={l.color} dot={false} strokeWidth={l.key === 'close' ? 2 : 1.2} isAnimationActive={false} connectNulls />
            ))}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </SectionCard>
  );
};

/* ---------------------------------------------------------------- 13: drivers */
const Drivers = ({ p }: { p: MlPrediction }) => {
  const data = p.drivers.map((d) => ({ ...d, label: featureLabel(d.feature) }));
  if (!data.length) return null;
  return (
    <SectionCard
      title="مهم‌ترین عوامل این پیش‌بینی"
      subtitle="سهم هر ویژگی در کشیدن پیش‌بینی به سمت صعود (مثبت) یا نزول (منفی)، بر اساس مقادیر SHAP مؤلفه‌ی LightGBM. این توضیح محلی است، نه رابطه‌ی علت و معلولی."
    >
      <div dir="ltr" style={{ height: 40 + data.length * 34 }}>
        <ResponsiveContainer>
          <BarChart data={data} layout="vertical" margin={{ left: 10, right: 20 }}>
            <CartesianGrid stroke="var(--chart-grid)" horizontal={false} />
            <XAxis type="number" tick={{ fontSize: 11 }} stroke="var(--chart-axis)" />
            <YAxis type="category" dataKey="label" width={230} tick={{ fontSize: 11 }} stroke="var(--chart-axis)" />
            <ReferenceLine x={0} stroke="var(--chart-axis)" />
            <Tooltip
              content={({ active, payload }) =>
                active && payload?.length ? (
                  <ChartTooltipBox>
                    <div className="font-semibold">{String(payload[0].payload.label)}</div>
                    <TooltipRow label="گروه" value={GROUP_LABEL[String(payload[0].payload.group)] ?? String(payload[0].payload.group)} />
                    <TooltipRow label="مقدار فعلی" value={num(payload[0].payload.value as number, 4)} />
                    <TooltipRow label="اثر" value={num(payload[0].payload.impact as number, 4)} />
                  </ChartTooltipBox>
                ) : null
              }
            />
            <Bar dataKey="impact" isAnimationActive={false}>
              {data.map((d) => (
                <Cell key={d.feature} fill={d.impact > 0 ? 'var(--chart-up)' : 'var(--chart-down)'} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </SectionCard>
  );
};

/* ---------------------------------------------------------------- 8–12: context */
const KV = ({ rows }: { rows: [string, React.ReactNode, ('up' | 'down' | null)?][] }) => (
  <dl className="grid grid-cols-1 gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
    {rows.map(([k, v, tone]) => (
      <div key={k} className="flex justify-between gap-2 border-b pb-1.5" style={{ borderColor: 'var(--color-border)' }}>
        <dt style={{ color: 'var(--color-text-secondary)' }}>{k}</dt>
        <dd className="tabular font-semibold" style={{ color: tone === 'up' ? 'var(--chart-up)' : tone === 'down' ? 'var(--chart-down)' : undefined }}>
          {v}
        </dd>
      </div>
    ))}
  </dl>
);

const sgn = (v: number | null | undefined) => (v == null ? null : v > 0 ? 'up' : v < 0 ? 'down' : null);

const Technicals = ({ t }: { t: Record<string, number | null> }) => (
  <SectionCard title="تحلیل تکنیکال" subtitle="مقادیر فعلی؛ مدل از این‌ها به‌عنوان ورودی استفاده می‌کند، نه قانون‌های ثابت خرید و فروش.">
    <KV
      rows={[
        ['RSI (۱۴)', num(t.rsi_14, 1)],
        ['Stochastic RSI', num(t.stoch_rsi_14, 2)],
        ['هیستوگرام MACD (٪ قیمت)', formatPct(t.macd_hist, 2), sgn(t.macd_hist)],
        ['فاصله از EMA20', formatPct(t.px_ema20, 1), sgn(t.px_ema20)],
        ['فاصله از EMA50', formatPct(t.px_ema50, 1), sgn(t.px_ema50)],
        ['فاصله از EMA100', formatPct(t.px_ema100, 1), sgn(t.px_ema100)],
        ['فاصله از EMA200', formatPct(t.px_ema200, 1), sgn(t.px_ema200)],
        ['ADX (قدرت روند)', num(t.adx, 1)],
        ['موقعیت در باند بولینگر', t.bb_pos == null ? '—' : pct(t.bb_pos)],
        ['ATR (٪ قیمت)', formatPct(t.atr_14, 2, false)],
        ['فاصله از VWAP ۲۰ روزه', formatPct(t.vwap_dist_20, 1), sgn(t.vwap_dist_20)],
        ['فاصله از پرحجم‌ترین سطح (Volume Profile)', formatPct(t.poc_dist_90, 1), sgn(t.poc_dist_90)],
        ['روند OBV', num(t.obv_slope_20, 2), sgn(t.obv_slope_20)],
        ['صدک نوسان در یک سال', t.vol_pctile_365 == null ? '—' : pct(t.vol_pctile_365)],
      ]}
    />
  </SectionCard>
);

const Derivatives = ({ d }: { d: Record<string, number | null> }) => (
  <SectionCard title="تحلیل مشتقات" subtitle="از فیوچرز دائمی بایننس و بایبیت. داده‌ی Liquidation رایگان و تاریخی در دسترس نیست و استفاده نشده است.">
    <KV
      rows={[
        ['نرخ تأمین مالی (میانگین ۱ روز)', d.funding_1d == null ? '—' : formatPct(d.funding_1d, 4), sgn(d.funding_1d)],
        ['نرخ تأمین مالی (۷ روز)', d.funding_7d == null ? '—' : formatPct(d.funding_7d, 4), sgn(d.funding_7d)],
        ['بیسیس پرپچوال', d.basis_1d == null ? '—' : formatPct(d.basis_1d, 3), sgn(d.basis_1d)],
        ['تغییر Open Interest (۷ روز)', formatPct(d.oi_chg_7 == null ? null : Math.expm1(d.oi_chg_7), 1), sgn(d.oi_chg_7)],
        ['تغییر Open Interest (۳۰ روز)', formatPct(d.oi_chg_30 == null ? null : Math.expm1(d.oi_chg_30), 1), sgn(d.oi_chg_30)],
        ['سهم خرید فعال (Taker) در فیوچرز', d.fut_taker_buy_7 == null ? '—' : pct(d.fut_taker_buy_7)],
        ['نسبت لانگ به شورت (بایننس)', num(d.long_short_ratio, 2)],
        ['حجم فیوچرز به اسپات (z)', num(d.fut_spot_volume_z_180, 2)],
      ]}
    />
  </SectionCard>
);

const Sentiment = ({ s }: { s: MlAsset['context']['sentiment'] }) => {
  const fng = s.fng as number | null;
  const headlines = s.headlines ?? [];
  return (
    <SectionCard
      title="تحلیل احساسات"
      subtitle="شاخص ترس و طمع (از ۲۰۱۸) در مدل استفاده می‌شود. امتیاز اخبار با یک واژه‌نامه‌ی ساده‌ی NLP از RSS ساخته می‌شود و تا جمع شدن تاریخچه‌ی کافی، فقط نمایش داده می‌شود و وارد مدل نمی‌شود."
    >
      <KV
        rows={[
          ['ترس و طمع (۰ تا ۱۰۰)', num(fng, 0)],
          ['تغییر ۷ روزه', num(s.fng_chg_7 as number | null, 0), sgn(s.fng_chg_7 as number | null)],
          ['تعداد خبر درباره‌ی این ارز (۳ روز)', num(s.news_3d_count as number | null, 0)],
          ['امتیاز احساسات اخبار این ارز', num(s.news_3d_score as number | null, 2), sgn(s.news_3d_score as number | null)],
          ['امتیاز احساسات کل اخبار بازار', num(s.market_news_3d_score as number | null, 2), sgn(s.market_news_3d_score as number | null)],
        ]}
      />
      {headlines.length > 0 && (
        <ul className="mt-3 space-y-1.5 text-xs" dir="ltr">
          {headlines.map((h) => (
            <li key={h.title} className="flex gap-2">
              <span style={{ color: h.score > 0 ? 'var(--chart-up)' : h.score < 0 ? 'var(--chart-down)' : 'var(--color-text-muted)' }}>●</span>
              <span>{h.title}</span>
              <span style={{ color: 'var(--color-text-muted)' }}>({h.feed})</span>
            </li>
          ))}
        </ul>
      )}
    </SectionCard>
  );
};

const MarketState = ({ asset }: { asset: MlAsset }) => {
  const c = asset.context;
  const b = c.btc_influence;
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <StatTile
        label="وضعیت روند بازار"
        value={TREND_LABEL[c.trend]}
        hint={`رژیم کلی بازار (بر اساس BTC): ${c.market_regime ? REGIME_LABEL[c.market_regime] : '—'}`}
      />
      <StatTile
        label="تأثیر بیت‌کوین بر این ارز"
        value={b ? `بتا ${num(b.beta_90d, 2)}` : 'خود بیت‌کوین'}
        hint={
          b
            ? `همبستگی ۹۰ روزه ${num(b.corr_90d, 2)} (۳۰ روزه ${num(b.corr_30d, 2)}). حدود ${pct(b.r2_90d)} از نوسان روزانه با BTC هم‌زمان است. بازده ۷ روزه‌ی BTC: ${formatPct(b.btc_ret_7d, 1)}`
            : 'سایر ارزها با BTC مقایسه می‌شوند.'
        }
      />
    </div>
  );
};

/* ---------------------------------------------------------------- per-model + evaluation */
const ModelsAndEvaluation = ({ p }: { p: MlPrediction }) => {
  const ev = p.evaluation;
  const sec = ev?.holdout ?? ev?.development;
  return (
    <SectionCard
      title="جزئیات مدل و سابقه‌ی آزمون این افق"
      subtitle="احتمال خام هر مدل پایه (پیش از ترکیب و کالیبراسیون) و عملکرد خارج از نمونه‌ی همین افق."
    >
      <div className="grid gap-6 md:grid-cols-2">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
              <th className="p-1.5 text-start">مدل</th>
              <th className="p-1.5">صعودی</th>
              <th className="p-1.5">خنثی</th>
              <th className="p-1.5">نزولی</th>
              <th className="p-1.5">وزن آموخته‌شده</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(p.per_model).map(([m, v]) => (
              <tr key={m} className="border-t text-center" style={{ borderColor: 'var(--color-border)' }}>
                <td className="p-1.5 text-start">{MODEL_LABEL[m] ?? m}</td>
                <td className="tabular p-1.5">{pct(v[2])}</td>
                <td className="tabular p-1.5">{pct(v[1])}</td>
                <td className="tabular p-1.5">{pct(v[0])}</td>
                <td className="tabular p-1.5">{p.stage2?.weights?.[m] != null ? pct(p.stage2.weights[m]) : '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {sec && (
          <KV
            rows={[
              ['دقت سه‌کلاسه', pct(sec.accuracy, 1)],
              ['دقت نرخ پایه (بدون مدل)', pct(sec.prior_accuracy, 1)],
              ['دقت متوازن', pct(sec.balanced_accuracy, 1)],
              ['دقت جهت (صعود/نزول)', pct(sec.directional_accuracy, 1)],
              ['بهبود Log Loss نسبت به نرخ پایه', formatPct(sec.log_loss_skill, 2), sgn(sec.log_loss_skill)],
              ['پوشش سیگنال', pct(sec.signal_coverage, 1)],
              ['دقت جهت سیگنال‌ها', sec.signal_accuracy == null ? '—' : pct(sec.signal_accuracy, 1)],
              ['میانگین بازده خالص هر سیگنال', sec.signal_avg_net_return == null ? '—' : formatPct(sec.signal_avg_net_return, 2), sgn(sec.signal_avg_net_return)],
              ['پوشش واقعی بازه‌ی ۸۰٪', sec.interval_coverage == null ? '—' : pct(sec.interval_coverage, 1)],
              ['کالیبراسیون انتخاب‌شده', `${p.stage2?.calibration ?? '—'} (وزن مدل ${pct(p.stage2?.prior_blend ?? 0)})`],
            ]}
          />
        )}
      </div>
      <p className="mt-3 text-xs leading-6" style={{ color: 'var(--color-text-muted)' }}>
        {ev?.holdout ? `اعداد سمت چپ: داده‌ی Holdout از ${ev.holdout_start ? formatDate(ev.holdout_start, true) : ''}` : 'اعداد: دوره‌ی Walk-Forward'}
        . «وزن مدل» در کالیبراسیون یعنی چه سهمی از خروجی از مدل می‌آید و بقیه از نرخ پایه؛ صفر یعنی مدل در داده‌های
        اعتبارسنجی بهتر از نرخ پایه نبوده و سیستم فقط نرخ پایه را گزارش می‌کند.
      </p>
    </SectionCard>
  );
};

/* ---------------------------------------------------------------- 15: freshness */
const FreshnessTable = ({ asset }: { asset: MlAsset }) => (
  <SectionCard
    title="آخرین به‌روزرسانی داده‌ها"
    subtitle="منبع، وضعیت و زمان آخرین مقدار هر سری داده که این صفحه از آن استفاده می‌کند."
    actions={
      <Link href={ROUTES.DASHBOARD.ML_DATA} className="inline-flex items-center gap-1 text-xs" style={{ color: 'var(--color-info)' }}>
        <Database className="size-3.5" aria-hidden /> همه‌ی منابع
      </Link>
    }
  >
    <div className="overflow-x-auto">
      <table className="w-full text-xs">
        <thead>
          <tr style={{ color: 'var(--color-text-secondary)' }}>
            <th className="p-1.5 text-start">سری</th>
            <th className="p-1.5">منبع</th>
            <th className="p-1.5">وضعیت</th>
            <th className="p-1.5">آخرین مقدار</th>
            <th className="p-1.5">عمر (ساعت)</th>
          </tr>
        </thead>
        <tbody>
          {asset.freshness.map((f) => (
            <tr key={f.series} className="border-t text-center" style={{ borderColor: 'var(--color-border)' }}>
              <td className="p-1.5 text-start" dir="ltr">
                {f.series}
              </td>
              <td className="p-1.5" dir="ltr">
                {f.source}
              </td>
              <td className="p-1.5">
                <Pill tone={STATE_TONE[f.state]}>{STATE_LABEL[f.state]}</Pill>
              </td>
              <td className="p-1.5" dir="ltr">
                {f.last?.slice(0, 16).replace('T', ' ') ?? '—'}
              </td>
              <td className="tabular p-1.5">{num(f.age_hours, 0)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  </SectionCard>
);

/* ---------------------------------------------------------------- page */
export const MlAssetView = ({ symbol }: { symbol: string }) => {
  const { asset, isLoading, isError, error, refetch, isFetching } = useMlAsset(symbol);
  const [horizon, setHorizon] = useState<number | null>(null);

  if (isLoading) return <DsSkeleton className="h-[80vh] w-full rounded-2xl" />;
  if (isError || !asset)
    return (
      <SectionCard title="خطا">
        <p className="text-sm">{errorMessage(error, symbol)}</p>
        <button type="button" onClick={() => refetch()} className="mt-3 inline-flex items-center gap-1 text-sm">
          <RefreshCw className="size-4" aria-hidden /> تلاش دوباره
        </button>
      </SectionCard>
    );

  const h = horizon ?? asset.primary_horizon;
  const p = asset.predictions.find((x) => x.horizon === h) ?? asset.predictions[0];
  const provenEdge = p?.evaluation?.holdout ? (p.evaluation.holdout.p_value_vs_prior ?? 1) < 0.05 && p.evaluation.holdout.log_loss_skill > 0 : null;

  return (
    <div className="space-y-5" dir="rtl">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <CoinBadge symbol={asset.symbol} />
          <div>
            <h1 className="text-xl font-bold" style={{ color: 'var(--color-text-heading)' }}>
              {asset.market.name} <span className="text-sm font-medium" style={{ color: 'var(--color-text-secondary)' }}>({asset.symbol})</span>
            </h1>
            <div className="flex flex-wrap items-center gap-3 text-sm">
              <span className="text-lg font-bold">{formatPrice(asset.market.price)}</span>
              <span>
                ۲۴ ساعت <ChangeText value={asset.market.change_1d} />
              </span>
              <span>
                ۷ روز <ChangeText value={asset.market.change_7d} />
              </span>
              <span>
                ۳۰ روز <ChangeText value={asset.market.change_30d} />
              </span>
            </div>
          </div>
        </div>
        <div className="flex flex-col items-end gap-2">
          <CoinTabs current={asset.symbol} />
          <span className="inline-flex items-center gap-1 text-xs" style={{ color: 'var(--color-text-muted)' }}>
            <Clock className="size-3.5" aria-hidden /> آخرین کندل بسته‌شده: {formatDate(asset.market.date, true)}
            {isFetching && ' · در حال به‌روزرسانی…'}
          </span>
        </div>
      </div>

      <RiskBanner provenEdge={provenEdge} />

      {!p ? (
        <SectionCard title="پیش‌بینی ثبت نشده است">
          <p className="text-sm leading-7">
            هنوز مدل تأییدشده‌ای (Champion) وجود ندارد یا پیش‌بینی امروز ثبت نشده است. دستور{' '}
            <code dir="ltr">manage.py run_ml_cycle</code> را اجرا کنید.
          </p>
        </SectionCard>
      ) : (
        <>
          <ForecastHero p={p} market={asset.market} />
          <HorizonTable preds={asset.predictions} selected={p.horizon} onSelect={setHorizon} />
          <PriceChart asset={asset} p={p} />
          <MarketState asset={asset} />
          <Drivers p={p} />
          <div className="grid gap-5 xl:grid-cols-2">
            <Technicals t={asset.context.technical} />
            <Derivatives d={asset.context.derivatives} />
          </div>
          <Sentiment s={asset.context.sentiment} />
          <ModelsAndEvaluation p={p} />
        </>
      )}
      <FreshnessTable asset={asset} />
    </div>
  );
};

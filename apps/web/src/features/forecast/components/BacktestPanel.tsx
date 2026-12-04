'use client';

import { useMemo } from 'react';
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';

import type { Forecast, HorizonMetrics } from '../types';
import { formatDate, formatNumber, formatPct, horizonLabel } from '../utils';
import { ChartTooltipBox, LegendSwatch, SectionCard, TooltipRow } from './primitives';

const WINDOW = 60;

type Point = { date: string; accuracy: number };

const Tip = ({ active, payload }: { active?: boolean; payload?: { payload: Point }[] }) => {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <ChartTooltipBox>
      <div className="mb-1 font-semibold">{formatDate(p.date, true)}</div>
      <TooltipRow color="var(--chart-1)" label={`درصد درستی در ${formatNumber(WINDOW)} پیش‌بینی آخر`} value={formatPct(p.accuracy, 0, false)} />
    </ChartTooltipBox>
  );
};

const Delta = ({ value, invert = false }: { value: number; invert?: boolean }) => {
  const good = invert ? value < 0 : value > 0;
  const flat = Math.abs(value) < 0.005;
  return (
    <span
      className="tabular text-[11px]"
      style={{ color: flat ? 'var(--color-text-muted)' : good ? 'var(--color-success)' : 'var(--color-danger)' }}
    >
      (<bdi>{formatPct(value, 1)}</bdi>)
    </span>
  );
};

/** One plain sentence: how many test calls, how many right, compared with what. */
const plainSummary = (h: number, m: HorizonMetrics) => {
  const right = Math.round(m.accuracy * m.samples);
  const vs =
    Math.abs(m.accuracy - 0.5) < 0.03
      ? 'یعنی تقریباً مثل شیر یا خط (۵۰٪).'
      : m.accuracy > 0.5
        ? 'کمی بهتر از شیر یا خط (۵۰٪)، اما این اختلاف می‌تواند تصادفی باشد.'
        : 'یعنی حتی کمتر از شیر یا خط (۵۰٪).';
  return `در آزمون روی گذشته، از ${formatNumber(m.samples)} پیش‌بینی ${horizonLabel(h)}ه، ${formatNumber(right)} مورد جهت را درست گفت (${formatPct(m.accuracy, 0, false)}) — ${vs} قیمت واقعی در ${formatPct(m.band80_coverage, 0, false)} موارد داخل بازه‌ی ۸۰٪ ماند.`;
};

export const BacktestPanel = ({ forecast, horizon }: { forecast: Forecast; horizon: number }) => {
  const selected = forecast.horizons.find((h) => h.horizon === horizon)!;
  const series = useMemo<Point[]>(() => {
    const pts = forecast.backtest[String(horizon)] ?? [];
    const out: Point[] = [];
    let hits = 0;
    pts.forEach((p, i) => {
      hits += p.correct ? 1 : 0;
      if (i >= WINDOW) hits -= pts[i - WINDOW].correct ? 1 : 0;
      if (i >= WINDOW - 1) out.push({ date: p.date, accuracy: hits / WINDOW });
    });
    return out;
  }, [forecast, horizon]);

  const ticks = useMemo(() => {
    const step = Math.max(1, Math.round(series.length / 6));
    return series.filter((_, i) => i % step === 0).map((d) => d.date);
  }, [series]);

  const m = selected.metrics;

  return (
    <SectionCard
      title="عملکرد مدل در گذشته (آزمون)"
      subtitle={`از ${formatDate(m.start_date, true)} تا ${formatDate(m.end_date, true)}. هر پیش‌بینی آزمایشی را مدلی ساخته که آن دوره را هرگز ندیده بود؛ پس این اعداد شبیه تجربه‌ی واقعی هستند، نه نمره‌ی فریبنده روی داده‌ی آموزشی.`}
    >
      <p
        className="mb-5 rounded-xl p-3 text-sm leading-7"
        style={{ backgroundColor: 'var(--color-table-header-background)', color: 'var(--color-text-primary)' }}
      >
        {plainSummary(horizon, m)}
      </p>

      <div className="grid gap-6 xl:grid-cols-[1fr_1.15fr]">
        <div className="min-w-0">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-bold" style={{ color: 'var(--color-text-heading)' }}>
              درصد درستی در طول زمان · {horizonLabel(horizon)}
            </span>
            <span className="flex gap-3">
              <LegendSwatch color="var(--chart-1)" label="مدل" />
              <LegendSwatch color="var(--chart-neutral)" label="شیر یا خط (۵۰٪)" dashed />
            </span>
          </div>
          <div className="h-[220px]" dir="ltr">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={series} margin={{ top: 4, right: 8, bottom: 0, left: 0 }}>
                <CartesianGrid vertical={false} stroke="var(--chart-grid)" />
                <XAxis
                  dataKey="date"
                  ticks={ticks}
                  tickFormatter={(d: string) => formatDate(d)}
                  tick={{ fill: 'var(--color-text-muted)', fontSize: 11 }}
                  axisLine={{ stroke: 'var(--chart-axis)' }}
                  tickLine={false}
                />
                <YAxis
                  domain={[0, 1]}
                  ticks={[0, 0.25, 0.5, 0.75, 1]}
                  tickFormatter={(v: number) => formatPct(v, 0, false)}
                  tick={{ fill: 'var(--color-text-muted)', fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                  width={40}
                />
                <ReferenceLine y={0.5} stroke="var(--chart-neutral)" strokeDasharray="4 4" />
                <Line dataKey="accuracy" stroke="var(--chart-1)" strokeWidth={2} dot={false} isAnimationActive={false} />
                <Tooltip content={(p) => <Tip active={p.active} payload={p.payload as unknown as { payload: Point }[]} />} />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <p className="mt-2 text-[11px] leading-5" style={{ color: 'var(--color-text-muted)' }}>
            هر نقطه = درصد پیش‌بینی‌های درست در {formatNumber(WINDOW)} پیش‌بینی قبل از آن تاریخ. نوسان زیاد این خط نشان می‌دهد
            دوره‌های خوب و بد مدل پشت سر هم می‌آیند و قابل پیش‌بینی نیستند.
          </p>
        </div>

        <div className="min-w-0 overflow-x-auto">
          <table className="tabular w-full text-sm">
            <thead>
              <tr className="text-start text-xs" style={{ color: 'var(--color-text-secondary)' }}>
                <th className="py-2 pe-3 text-start font-medium">مدت</th>
                <th className="py-2 pe-3 text-start font-medium" title="درصد پیش‌بینی‌هایی که جهت را درست گفتند؛ داخل پرانتز: اختلاف با حدس ساده">
                  جهت درست
                </th>
                <th className="py-2 pe-3 text-start font-medium" title="امتیاز Brier؛ هرچه کمتر بهتر. داخل پرانتز: اختلاف با حدس ساده (منفی یعنی بهتر)">
                  خطای احتمال
                </th>
                <th className="py-2 pe-3 text-start font-medium" title="چند درصد مواقع قیمت واقعی داخل بازه‌ی ۸۰٪ ماند">
                  داخل بازه‌ی ۸۰٪
                </th>
                <th className="py-2 text-start font-medium" title="خرید فقط وقتی مدل گفت صعودی، در مقایسه با نگه‌داشتن همیشگی">
                  استراتژی / نگه‌داری
                </th>
              </tr>
            </thead>
            <tbody>
              {forecast.horizons.map((h) => {
                const mm = h.metrics;
                const active = h.horizon === horizon;
                return (
                  <tr
                    key={h.horizon}
                    className="border-t"
                    style={{
                      borderColor: 'var(--color-border)',
                      backgroundColor: active ? 'var(--color-table-header-background)' : undefined,
                      color: 'var(--color-text-primary)',
                    }}
                  >
                    <td className="py-2 pe-3 font-semibold">{horizonLabel(h.horizon)}</td>
                    <td className="py-2 pe-3">
                      {formatPct(mm.accuracy, 1, false)} <Delta value={mm.accuracy - mm.baseline_accuracy} />
                    </td>
                    <td className="py-2 pe-3">
                      {formatNumber(mm.brier, 3)} <Delta value={mm.brier - mm.baseline_brier} invert />
                    </td>
                    <td className="py-2 pe-3">{formatPct(mm.band80_coverage, 0, false)}</td>
                    <td className="py-2">
                      <bdi>{formatPct(Math.expm1(mm.strategy_return), 0)}</bdi>
                      <span className="text-[11px]" style={{ color: 'var(--color-text-muted)' }}>
                        {' '}
                        در برابر <bdi>{formatPct(Math.expm1(mm.buy_hold_return), 0)}</bdi>
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <p className="mt-3 text-xs leading-6" style={{ color: 'var(--color-text-muted)' }}>
            «حدس ساده» یعنی همیشه همان جهتی را بگوییم که در داده‌های آموزشی بیشتر رخ داده است. برای هر مدت{' '}
            {formatNumber(m.samples)} پیش‌بینی آزمایشی انجام شده؛ در مدت‌های بلندتر پیش‌بینی‌ها هم‌پوشانی دارند، پس تعداد
            نمونه‌های واقعاً مستقل کمتر است و اعداد قطعیت کمتری دارند. ستون استراتژی، سود یا زیان فرضی بدون کارمزد و لغزش قیمت است.
          </p>
        </div>
      </div>
    </SectionCard>
  );
};

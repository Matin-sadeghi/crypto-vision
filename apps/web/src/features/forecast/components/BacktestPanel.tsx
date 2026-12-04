'use client';

import { useMemo } from 'react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

import type { Forecast } from '../types';
import { formatDate, formatPct, horizonLabel } from '../utils';
import { ChartTooltipBox, LegendSwatch, SectionCard, TooltipRow } from './primitives';

const WINDOW = 60;

type Point = { date: string; accuracy: number };

const Tip = ({ active, payload }: { active?: boolean; payload?: { payload: Point }[] }) => {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <ChartTooltipBox>
      <div className="mb-1 font-semibold">{formatDate(p.date, true)}</div>
      <TooltipRow color="var(--chart-1)" label={`Hit rate, last ${WINDOW} calls`} value={formatPct(p.accuracy, 0, false)} />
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
      {formatPct(value, 1)}
    </span>
  );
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
      title="How the model did in the past"
      subtitle={`Purged walk-forward backtest, ${formatDate(m.start_date, true)} – ${formatDate(m.end_date, true)}. Every call was made by a model that had never seen that period.`}
    >
      <div className="grid gap-6 xl:grid-cols-[1fr_1.1fr]">
        <div className="min-w-0">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-semibold" style={{ color: 'var(--color-text-heading)' }}>
              Rolling hit rate · {horizonLabel(horizon)}
            </span>
            <span className="flex gap-3">
              <LegendSwatch color="var(--chart-1)" label="Model" />
              <LegendSwatch color="var(--chart-neutral)" label="Coin flip (50%)" dashed />
            </span>
          </div>
          <div className="h-[220px]">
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
                  tickFormatter={(v: number) => `${Math.round(v * 100)}%`}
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
        </div>

        <div className="min-w-0 overflow-x-auto">
          <table className="tabular w-full text-sm">
            <thead>
              <tr className="text-left text-xs" style={{ color: 'var(--color-text-secondary)' }}>
                <th className="py-2 pr-3 font-medium">Horizon</th>
                <th className="py-2 pr-3 font-medium">Hit rate</th>
                <th className="py-2 pr-3 font-medium" title="Brier score vs always predicting the base rate (lower is better)">
                  Prob. error
                </th>
                <th className="py-2 pr-3 font-medium" title="How often the real price landed inside the 80% range">
                  80% range hit
                </th>
                <th className="py-2 font-medium" title="Holding only when the model said up, vs always holding">
                  Strategy vs hold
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
                    <td className="py-2 pr-3 font-medium">{horizonLabel(h.horizon)}</td>
                    <td className="py-2 pr-3">
                      {formatPct(mm.accuracy, 1, false)}{' '}
                      <Delta value={mm.accuracy - mm.baseline_accuracy} />
                    </td>
                    <td className="py-2 pr-3">
                      {mm.brier.toFixed(3)} <Delta value={mm.brier - mm.baseline_brier} invert />
                    </td>
                    <td className="py-2 pr-3">{formatPct(mm.band80_coverage, 0, false)}</td>
                    <td className="py-2">
                      {formatPct(Math.expm1(mm.strategy_return), 0)}{' '}
                      <span className="text-[11px]" style={{ color: 'var(--color-text-muted)' }}>
                        vs {formatPct(Math.expm1(mm.buy_hold_return), 0)}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <p className="mt-3 text-xs leading-relaxed" style={{ color: 'var(--color-text-muted)' }}>
            Small numbers next to hit rate and probability error compare against the naive baseline (always guessing the
            most common direction in the training data). {m.samples.toLocaleString()} out-of-sample calls per horizon.
            Overlapping windows mean longer horizons have fewer truly independent samples.
          </p>
        </div>
      </div>
    </SectionCard>
  );
};

'use client';

import { ArrowDownRight, ArrowUpRight, Minus } from 'lucide-react';
import { useMemo } from 'react';
import {
  Bar,
  CartesianGrid,
  Cell,
  ComposedChart,
  Line,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

import type { HistoryPoint, Technical } from '../types';
import { formatDate } from '../utils';
import { ChartTooltipBox, LegendSwatch, SectionCard, TooltipRow } from './primitives';

const STATE = {
  bullish: { color: 'var(--chart-up)', icon: ArrowUpRight, text: 'Bullish' },
  bearish: { color: 'var(--chart-down)', icon: ArrowDownRight, text: 'Bearish' },
  neutral: { color: 'var(--chart-neutral)', icon: Minus, text: 'Neutral' },
} as const;

const axisProps = {
  tick: { fill: 'var(--color-text-muted)', fontSize: 11 },
  axisLine: false,
  tickLine: false,
} as const;

type TipProps = { active?: boolean; payload?: { payload: HistoryPoint }[] };

const RsiTip = ({ active, payload }: TipProps) => {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <ChartTooltipBox>
      <div className="mb-1 font-semibold">{formatDate(p.date, true)}</div>
      <TooltipRow color="var(--chart-1)" label="RSI" value={p.rsi?.toFixed(1) ?? '—'} />
    </ChartTooltipBox>
  );
};

const MacdTip = ({ active, payload }: TipProps) => {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  const f = (v: number | null) => (v === null ? '—' : v.toPrecision(3));
  return (
    <ChartTooltipBox>
      <div className="mb-1 font-semibold">{formatDate(p.date, true)}</div>
      <TooltipRow color="var(--chart-1)" label="MACD" value={f(p.macd)} />
      <TooltipRow color="var(--chart-2)" label="Signal" value={f(p.macd_signal)} />
      <TooltipRow label="Histogram" value={f(p.macd_hist)} />
    </ChartTooltipBox>
  );
};

export const IndicatorPanel = ({ history, technicals }: { history: HistoryPoint[]; technicals: Technical[] }) => {
  const data = useMemo(() => history.slice(-120), [history]);
  const ticks = useMemo(() => data.filter((_, i) => i % 20 === 0).map((d) => d.date), [data]);

  return (
    <SectionCard title="Technical indicators" subtitle="Last 120 days, plus today's reading of each indicator">
      <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
        <div className="min-w-0 space-y-5">
          <div>
            <div className="mb-1 flex items-center justify-between">
              <span className="text-xs font-semibold" style={{ color: 'var(--color-text-heading)' }}>
                RSI (14)
              </span>
              <span className="text-[11px]" style={{ color: 'var(--color-text-muted)' }}>
                above 70 overbought · below 30 oversold
              </span>
            </div>
            <div className="h-[130px]">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={data} syncId="indicators" margin={{ top: 4, right: 4, bottom: 0, left: 0 }}>
                  <CartesianGrid vertical={false} stroke="var(--chart-grid)" />
                  <ReferenceArea y1={30} y2={70} fill="var(--chart-1)" fillOpacity={0.05} />
                  <ReferenceLine y={70} stroke="var(--chart-axis)" />
                  <ReferenceLine y={30} stroke="var(--chart-axis)" />
                  <XAxis dataKey="date" hide />
                  <YAxis domain={[0, 100]} ticks={[30, 50, 70]} width={32} {...axisProps} />
                  <Line dataKey="rsi" stroke="var(--chart-1)" strokeWidth={2} dot={false} isAnimationActive={false} />
                  <Tooltip
                    content={(p) => <RsiTip active={p.active} payload={p.payload as unknown as TipProps['payload']} />}
                    cursor={{ stroke: 'var(--chart-axis)' }}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div>
            <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold" style={{ color: 'var(--color-text-heading)' }}>
                MACD (12, 26, 9)
              </span>
              <span className="flex gap-3">
                <LegendSwatch color="var(--chart-1)" label="MACD" />
                <LegendSwatch color="var(--chart-2)" label="Signal" />
                <LegendSwatch color="var(--chart-neutral)" label="Histogram" kind="area" />
              </span>
            </div>
            <div className="h-[150px]">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={data} syncId="indicators" margin={{ top: 4, right: 4, bottom: 0, left: 0 }}>
                  <CartesianGrid vertical={false} stroke="var(--chart-grid)" />
                  <XAxis
                    dataKey="date"
                    ticks={ticks}
                    tickFormatter={(d: string) => formatDate(d)}
                    {...axisProps}
                    axisLine={{ stroke: 'var(--chart-axis)' }}
                  />
                  <YAxis width={32} tickFormatter={() => ''} {...axisProps} />
                  <ReferenceLine y={0} stroke="var(--chart-axis)" />
                  <Bar dataKey="macd_hist" isAnimationActive={false} radius={[2, 2, 0, 0]}>
                    {data.map((d) => (
                      <Cell
                        key={d.date}
                        fill={(d.macd_hist ?? 0) >= 0 ? 'var(--chart-up)' : 'var(--chart-down)'}
                        fillOpacity={0.55}
                      />
                    ))}
                  </Bar>
                  <Line dataKey="macd" stroke="var(--chart-1)" strokeWidth={1.75} dot={false} isAnimationActive={false} />
                  <Line dataKey="macd_signal" stroke="var(--chart-2)" strokeWidth={1.75} dot={false} isAnimationActive={false} />
                  <Tooltip
                    content={(p) => <MacdTip active={p.active} payload={p.payload as unknown as TipProps['payload']} />}
                    cursor={{ fill: 'var(--chart-grid)', fillOpacity: 0.5 }}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        <ul className="divide-y" style={{ borderColor: 'var(--color-border)' }}>
          {technicals.map((t) => {
            const s = STATE[t.state];
            const Icon = s.icon;
            return (
              <li key={t.key} className="flex items-start justify-between gap-3 py-2.5" style={{ borderColor: 'var(--color-border)' }}>
                <div className="min-w-0">
                  <div className="text-sm font-medium" style={{ color: 'var(--color-text-primary)' }}>
                    {t.label}
                  </div>
                  <div className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
                    {t.note}
                  </div>
                </div>
                <span className="inline-flex shrink-0 items-center gap-0.5 text-xs font-semibold" style={{ color: s.color }}>
                  <Icon className="size-3.5" aria-hidden />
                  {s.text}
                </span>
              </li>
            );
          })}
        </ul>
      </div>
    </SectionCard>
  );
};

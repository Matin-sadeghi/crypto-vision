'use client';

import { useMemo, useState } from 'react';
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

import type { Forecast } from '../types';
import { formatAxisPrice, formatDate, formatPct, formatPrice } from '../utils';
import { ChartTooltipBox, LegendSwatch, PriceRange, Segmented, TooltipRow } from './primitives';

type Row = {
  date: string;
  close?: number;
  sma50?: number | null;
  sma200?: number | null;
  bb?: [number, number] | null;
  p50?: number;
  band90?: [number, number];
  band50?: [number, number];
  forecast?: boolean;
};

const RANGES = [
  { value: 30, label: '۱ ماه' },
  { value: 90, label: '۳ ماه' },
  { value: 180, label: '۶ ماه' },
  { value: 365, label: '۱ سال' },
];

const PRICE = 'var(--chart-1)';
const FORECAST = 'var(--chart-2)';
const SMA50 = 'var(--chart-3)';
const SMA200 = 'var(--chart-4)';

type TooltipProps = { active?: boolean; payload?: { payload: Row }[]; basePrice: number };

const PriceTooltip = ({ active, payload, basePrice }: TooltipProps) => {
  if (!active || !payload?.length) return null;
  const row = payload[0].payload;
  return (
    <ChartTooltipBox>
      <div className="mb-1 font-semibold">
        {formatDate(row.date, true)}
        {row.forecast && (
          <span className="ms-1.5 font-normal" style={{ color: 'var(--color-text-secondary)' }}>
            · پیش‌بینی
          </span>
        )}
      </div>
      {row.close !== undefined && <TooltipRow color={PRICE} label="قیمت پایانی" value={formatPrice(row.close)} />}
      {row.forecast && row.p50 !== undefined && (
        <>
          <TooltipRow
            color={FORECAST}
            label="میانه‌ی پیش‌بینی"
            value={
              <>
                <bdi>{formatPrice(row.p50)}</bdi> (<bdi>{formatPct(row.p50 / basePrice - 1)}</bdi>)
              </>
            }
          />
          {row.band50 && (
            <TooltipRow label="بازه‌ی ۵۰٪" value={<PriceRange low={row.band50[0]} high={row.band50[1]} format={formatPrice} />} />
          )}
          {row.band90 && (
            <TooltipRow label="بازه‌ی ۹۰٪" value={<PriceRange low={row.band90[0]} high={row.band90[1]} format={formatPrice} />} />
          )}
        </>
      )}
      {!row.forecast && row.sma50 && <TooltipRow color={SMA50} label="میانگین ۵۰ روزه" value={formatPrice(row.sma50)} />}
      {!row.forecast && row.sma200 && <TooltipRow color={SMA200} label="میانگین ۲۰۰ روزه" value={formatPrice(row.sma200)} />}
    </ChartTooltipBox>
  );
};

export const PriceForecastChart = ({ forecast, horizon }: { forecast: Forecast; horizon: number }) => {
  // Short default range so the forecast cone gets real width on the chart.
  const [range, setRange] = useState(30);
  const [show, setShow] = useState({ sma50: true, sma200: false, bb: false });

  const data = useMemo<Row[]>(() => {
    const hist: Row[] = forecast.history.slice(-range).map((h) => ({
      date: h.date,
      close: h.close,
      sma50: h.sma50,
      sma200: h.sma200,
      bb: h.bb_lower !== null && h.bb_upper !== null ? [h.bb_lower, h.bb_upper] : null,
    }));
    // The cone starts at the last close, so history and forecast join without a gap.
    const last = hist[hist.length - 1];
    if (last) {
      last.p50 = last.close;
      last.band90 = [last.close!, last.close!];
      last.band50 = [last.close!, last.close!];
    }
    const future: Row[] = forecast.path
      .filter((p) => p.day > 0 && p.day <= horizon)
      .map((p) => ({
        date: p.date,
        p50: p.p50,
        band90: [p.p05, p.p95],
        band50: [p.p25, p.p75],
        forecast: true,
      }));
    return [...hist, ...future];
  }, [forecast, range, horizon]);

  const ticks = useMemo(() => {
    const step = Math.max(1, Math.round(data.length / 7));
    return data.filter((_, i) => i % step === 0).map((d) => d.date);
  }, [data]);

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <LegendSwatch color={PRICE} label="قیمت" />
          <LegendSwatch color={FORECAST} label="میانه‌ی پیش‌بینی" dashed />
          <LegendSwatch color={FORECAST} label="بازه‌ی ۵۰٪ / ۹۰٪" kind="area" />
          <LegendSwatch
            color={SMA50}
            label="میانگین ۵۰ روزه"
            active={show.sma50}
            onClick={() => setShow((s) => ({ ...s, sma50: !s.sma50 }))}
          />
          <LegendSwatch
            color={SMA200}
            label="میانگین ۲۰۰ روزه"
            active={show.sma200}
            onClick={() => setShow((s) => ({ ...s, sma200: !s.sma200 }))}
          />
          <LegendSwatch
            color={PRICE}
            kind="area"
            label="باند بولینگر"
            active={show.bb}
            onClick={() => setShow((s) => ({ ...s, bb: !s.bb }))}
          />
        </div>
        <Segmented ariaLabel="بازه‌ی تاریخچه" options={RANGES} value={range} onChange={setRange} />
      </div>

      <div className="h-[380px] w-full" dir="ltr">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 8, right: 80, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--chart-grid)" />
            <XAxis
              dataKey="date"
              ticks={ticks}
              tickFormatter={(d: string) => formatDate(d)}
              tick={{ fill: 'var(--color-text-muted)', fontSize: 11 }}
              axisLine={{ stroke: 'var(--chart-axis)' }}
              tickLine={false}
              minTickGap={24}
            />
            <YAxis
              domain={['auto', 'auto']}
              tickFormatter={(v: number) => formatAxisPrice(v)}
              tick={{ fill: 'var(--color-text-muted)', fontSize: 11 }}
              axisLine={false}
              tickLine={false}
              width={64}
              scale="linear"
            />
            <ReferenceArea
              x1={forecast.base_date}
              x2={data[data.length - 1]?.date}
              fill="var(--chart-2)"
              fillOpacity={0.04}
              ifOverflow="extendDomain"
            />
            {show.bb && (
              <Area
                dataKey="bb"
                stroke="none"
                fill={PRICE}
                fillOpacity={0.08}
                isAnimationActive={false}
                connectNulls={false}
                activeDot={false}
              />
            )}
            <Area dataKey="band90" stroke="none" fill={FORECAST} fillOpacity={0.14} isAnimationActive={false} activeDot={false} />
            <Area dataKey="band50" stroke="none" fill={FORECAST} fillOpacity={0.26} isAnimationActive={false} activeDot={false} />
            {show.sma200 && (
              <Line dataKey="sma200" stroke={SMA200} strokeWidth={1.5} dot={false} isAnimationActive={false} activeDot={false} />
            )}
            {show.sma50 && (
              <Line dataKey="sma50" stroke={SMA50} strokeWidth={1.5} dot={false} isAnimationActive={false} activeDot={false} />
            )}
            <Line
              dataKey="close"
              stroke={PRICE}
              strokeWidth={2}
              dot={false}
              isAnimationActive={false}
              activeDot={{ r: 4, strokeWidth: 2, stroke: 'var(--color-card-background)' }}
            />
            <Line
              dataKey="p50"
              stroke={FORECAST}
              strokeWidth={2}
              strokeDasharray="5 4"
              dot={false}
              label={(props: { x?: number | string; y?: number | string; index?: number; value?: unknown }) =>
                props.index === data.length - 1 && typeof props.value === 'number' ? (
                  <text
                    key="end-label"
                    x={Number(props.x) + 6}
                    y={Number(props.y)}
                    dy={4}
                    fontSize={11}
                    fontWeight={600}
                    fill="var(--color-text-primary)"
                  >
                    {formatPrice(props.value)}
                  </text>
                ) : (
                  <g key={`l-${props.index}`} />
                )
              }
              isAnimationActive={false}
              activeDot={{ r: 4, strokeWidth: 2, stroke: 'var(--color-card-background)' }}
            />
            <ReferenceLine
              x={forecast.base_date}
              stroke="var(--chart-axis)"
              label={{ value: 'امروز', position: 'insideTopLeft', fill: 'var(--color-text-muted)', fontSize: 11 }}
            />
            <Tooltip
              content={(props) => (
                <PriceTooltip
                  active={props.active}
                  payload={props.payload as unknown as { payload: Row }[]}
                  basePrice={forecast.base_price}
                />
              )}
              cursor={{ stroke: 'var(--chart-axis)', strokeWidth: 1 }}
              isAnimationActive={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};

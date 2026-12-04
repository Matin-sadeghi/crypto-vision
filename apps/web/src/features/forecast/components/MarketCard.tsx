'use client';

import { DsSkeleton } from '@crypto/ui';
import { ChevronLeft } from 'lucide-react';
import Link from 'next/link';

import { ROUTES } from '~/constants';
import { Area, AreaChart, ResponsiveContainer, YAxis } from 'recharts';

import type { ForecastState } from '../hooks';
import type { MarketSummary } from '../types';
import { callChance, coinName, formatPrice, horizonCall } from '../utils';
import { ChangeText, DirectionPill } from './primitives';

export const CoinBadge = ({ symbol, size = 36 }: { symbol: string; size?: number }) => (
  <span
    className="inline-flex shrink-0 items-center justify-center rounded-full font-bold"
    style={{
      width: size,
      height: size,
      fontSize: size * 0.3,
      color: 'var(--color-primary)',
      backgroundColor: 'var(--color-icon-surface)',
    }}
    aria-hidden
  >
    {symbol.slice(0, 4)}
  </span>
);

export const Sparkline = ({ data, up }: { data: { close: number }[]; up: boolean }) => {
  const color = up ? 'var(--chart-up)' : 'var(--chart-down)';
  const id = `spark-${up ? 'u' : 'd'}`;
  return (
    <ResponsiveContainer width="100%" height="100%">
      <AreaChart data={data} margin={{ top: 2, right: 0, bottom: 2, left: 0 }}>
        <defs>
          <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={color} stopOpacity={0.25} />
            <stop offset="100%" stopColor={color} stopOpacity={0} />
          </linearGradient>
        </defs>
        <YAxis hide domain={['dataMin', 'dataMax']} />
        <Area dataKey="close" stroke={color} strokeWidth={1.75} fill={`url(#${id})`} isAnimationActive={false} />
      </AreaChart>
    </ResponsiveContainer>
  );
};

export const MarketCard = ({ market, forecast }: { market: MarketSummary; forecast?: ForecastState }) => {
  const week = forecast?.forecast?.horizons.find((h) => h.horizon === 7);
  const up = (market.change_30d ?? 0) >= 0;
  return (
    <Link
      href={ROUTES.DASHBOARD.AI_ANALYSIS_ASSET(market.symbol)}
      className="group flex flex-col rounded-2xl border p-5 transition-all hover:-translate-y-0.5"
      style={{
        backgroundColor: 'var(--color-card-background)',
        borderColor: 'var(--border-card)',
        boxShadow: 'var(--shadow-card)',
      }}
    >
      <div className="flex items-center gap-3">
        <CoinBadge symbol={market.symbol} />
        <div className="min-w-0 flex-1">
          <div className="truncate font-semibold" style={{ color: 'var(--color-text-heading)' }}>
            {coinName(market.symbol, market.name)}
          </div>
          <div className="text-xs" dir="ltr" style={{ color: 'var(--color-text-muted)', textAlign: 'right' }}>
            {market.symbol}/USDT
          </div>
        </div>
        <ChevronLeft
          className="size-4 opacity-0 transition-opacity group-hover:opacity-100"
          style={{ color: 'var(--color-text-muted)' }}
          aria-hidden
        />
      </div>

      <div className="mt-4 flex items-end justify-between gap-2">
        <div>
          <div className="tabular text-xl font-semibold" style={{ color: 'var(--color-text-heading)' }}>
            {formatPrice(market.price)}
          </div>
          <div className="mt-0.5 flex gap-2 text-xs whitespace-nowrap">
            <ChangeText value={market.change_1d} />
            <span style={{ color: 'var(--color-text-muted)' }}>۲۴ ساعت</span>
          </div>
        </div>
        <div className="h-12 w-28" dir="ltr" title="۳۰ روز اخیر">
          <Sparkline data={market.sparkline} up={up} />
        </div>
      </div>

      <div
        className="mt-4 flex items-center justify-between gap-2 border-t pt-3"
        style={{ borderColor: 'var(--color-border)' }}
      >
        <span className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
          پیش‌بینی ۷ روز آینده
        </span>
        {week ? (
          <DirectionPill direction={week.direction} size="sm" label={horizonCall(week)} />
        ) : forecast?.isError ? (
          <span className="text-xs" style={{ color: 'var(--color-text-muted)' }}>
            در دسترس نیست
          </span>
        ) : (
          <DsSkeleton width={96} height={20} className="rounded-full" />
        )}
      </div>
      {week && (
        <div className="mt-1.5 text-xs" style={{ color: 'var(--color-text-muted)' }}>
          {callChance(week.direction, week.prob_up)}
          {forecast?.forecast?.signal.reliability === 'No proven edge' && ' · بدون برتری اثبات‌شده'}
        </div>
      )}
    </Link>
  );
};

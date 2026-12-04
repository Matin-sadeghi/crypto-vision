'use client';

import { DsSkeleton } from '@crypto/ui';
import { ArrowDownRight, ArrowUpRight, Minus } from 'lucide-react';
import Link from 'next/link';

import { ROUTES } from '~/constants';

import type { ForecastState } from '../hooks';
import type { Direction } from '../types';
import { directionColor, formatProb, horizonShort } from '../utils';
import { CoinBadge } from './MarketCard';
import { SectionCard } from './primitives';

const ICON: Record<Direction, typeof Minus> = { UP: ArrowUpRight, DOWN: ArrowDownRight, NEUTRAL: Minus };

/** Coins × horizons. Cell tint strength follows the distance from 50%, so a confident call stands out. */
export const SignalBoard = ({
  assets,
  horizons,
  forecasts,
}: {
  assets: { symbol: string; name: string }[];
  horizons: number[];
  forecasts: Record<string, ForecastState>;
}) => (
  <SectionCard
    title="Signal board"
    subtitle="Chance the price is higher after each horizon. Tint strength = how far from a coin flip."
  >
    <div className="overflow-x-auto">
      <table className="tabular w-full min-w-[640px] border-separate border-spacing-1 text-sm">
        <thead>
          <tr className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            <th className="px-2 py-1 text-left font-medium">Coin</th>
            {horizons.map((h) => (
              <th key={h} className="px-2 py-1 font-medium">
                {horizonShort(h)}
              </th>
            ))}
            <th className="px-2 py-1 text-left font-medium">Signal</th>
          </tr>
        </thead>
        <tbody>
          {assets.map((a) => {
            const f = forecasts[a.symbol];
            return (
              <tr key={a.symbol}>
                <td className="px-2 py-1">
                  <Link href={ROUTES.DASHBOARD.AI_ANALYSIS_ASSET(a.symbol)} className="flex items-center gap-2 hover:underline">
                    <CoinBadge symbol={a.symbol} size={26} />
                    <span className="font-semibold" style={{ color: 'var(--color-text-heading)' }}>
                      {a.symbol}
                    </span>
                  </Link>
                </td>
                {horizons.map((h) => {
                  const hf = f?.forecast?.horizons.find((x) => x.horizon === h);
                  if (!hf)
                    return (
                      <td key={h} className="px-1 py-1">
                        {f?.isError ? (
                          <span className="block text-center text-xs" style={{ color: 'var(--color-text-muted)' }}>
                            —
                          </span>
                        ) : (
                          <DsSkeleton height={34} />
                        )}
                      </td>
                    );
                  const color = directionColor(hf.direction);
                  const Icon = ICON[hf.direction];
                  const tint = Math.min(40, 6 + Math.abs(hf.prob_up - 0.5) * 220);
                  return (
                    <td key={h} className="p-0">
                      <div
                        className="flex h-[34px] items-center justify-center gap-1 rounded-lg text-xs font-semibold"
                        style={{
                          color: hf.direction === 'NEUTRAL' ? 'var(--color-text-secondary)' : color,
                          backgroundColor: `color-mix(in srgb, ${color} ${tint}%, transparent)`,
                        }}
                        title={`${a.symbol} ${h}d: ${formatProb(hf.prob_up)} chance up`}
                      >
                        <Icon className="size-3.5" aria-hidden />
                        {formatProb(hf.prob_up)}
                      </div>
                    </td>
                  );
                })}
                <td className="px-2 py-1 text-xs font-semibold whitespace-nowrap" style={{ color: 'var(--color-text-primary)' }}>
                  {f?.forecast ? f.forecast.signal.label : ''}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  </SectionCard>
);

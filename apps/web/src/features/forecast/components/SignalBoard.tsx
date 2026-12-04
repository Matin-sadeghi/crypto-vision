'use client';

import { DsSkeleton } from '@crypto/ui';
import { ArrowDownRight, ArrowUpRight, Minus } from 'lucide-react';
import Link from 'next/link';

import { ROUTES } from '~/constants';

import type { ForecastState } from '../hooks';
import type { Direction } from '../types';
import { callProbability, directionColor, formatProb, horizonLabel, RELIABILITY_LABEL, SIGNAL_LABEL } from '../utils';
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
    title="جدول پیش‌بینی همه‌ی ارزها"
    subtitle="هر خانه: جهتی که مدل پیش‌بینی کرده و احتمال همان جهت. هرچه رنگ پررنگ‌تر، فاصله از ۵۰-۵۰ بیشتر است. خانه‌ی خاکستری یعنی مدل نظر قطعی ندارد."
  >
    <div className="overflow-x-auto">
      <table className="tabular w-full min-w-[640px] border-separate border-spacing-1 text-sm">
        <thead>
          <tr className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            <th className="px-2 py-1 text-start font-medium">ارز</th>
            {horizons.map((h) => (
              <th key={h} className="px-2 py-1 font-medium">
                {horizonLabel(h)}
              </th>
            ))}
            <th className="px-2 py-1 text-start font-medium">جمع‌بندی</th>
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
                        title={`${a.symbol} — ${horizonLabel(h)}: ${formatProb(hf.prob_up)} احتمال افزایش`}
                      >
                        <Icon className="size-3.5" aria-hidden />
                        {hf.direction === 'NEUTRAL' ? '۵۰-۵۰' : formatProb(callProbability(hf.direction, hf.prob_up))}
                      </div>
                    </td>
                  );
                })}
                <td className="px-2 py-1 text-xs whitespace-nowrap" style={{ color: 'var(--color-text-primary)' }}>
                  {f?.forecast && (
                    <>
                      <div className="font-semibold">{SIGNAL_LABEL[f.forecast.signal.label]}</div>
                      <div style={{ color: f.forecast.signal.reliability === 'No proven edge' ? 'var(--color-danger)' : 'var(--color-text-muted)' }}>
                        {RELIABILITY_LABEL[f.forecast.signal.reliability]}
                      </div>
                    </>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  </SectionCard>
);

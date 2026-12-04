'use client';

import clsx from 'clsx';

import type { HorizonForecast } from '../types';
import { callChance, directionColor, formatDate, formatPct, formatPrice, horizonCall, horizonLabel } from '../utils';
import { DirectionPill, ProbabilityBar } from './primitives';

export const HorizonLadder = ({
  horizons,
  basePrice,
  selected,
  onSelect,
}: {
  horizons: HorizonForecast[];
  basePrice: number;
  selected: number;
  onSelect: (h: number) => void;
}) => (
  <div>
    <p className="mb-3 text-sm" style={{ color: 'var(--color-text-secondary)' }}>
      روی هر کارت بزنید تا نمودار بالا و بخش «عملکرد گذشته» برای همان مدت نمایش داده شود.
    </p>
    <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5" role="radiogroup" aria-label="مدت پیش‌بینی">
      {horizons.map((h) => {
        const active = h.horizon === selected;
        return (
          <button
            key={h.horizon}
            type="button"
            role="radio"
            aria-checked={active}
            onClick={() => onSelect(h.horizon)}
            className={clsx(
              'flex cursor-pointer flex-col gap-2.5 rounded-2xl border p-4 text-start transition-all',
              active ? 'ring-2' : 'hover:-translate-y-0.5',
            )}
            style={{
              backgroundColor: 'var(--color-card-background)',
              borderColor: active ? 'transparent' : 'var(--border-card)',
              boxShadow: 'var(--shadow-card)',
              ['--tw-ring-color' as string]: 'var(--color-primary)',
            }}
          >
            <div className="flex items-center justify-between gap-2">
              <span className="text-sm font-bold" style={{ color: 'var(--color-text-heading)' }}>
                {horizonLabel(h.horizon)} آینده
              </span>
              <DirectionPill direction={h.direction} size="sm" label={horizonCall(h)} />
            </div>
            <div>
              <div className="text-sm font-semibold" style={{ color: directionColor(h.direction) }}>
                {callChance(h.direction, h.prob_up)}
              </div>
              <div className="mt-1.5">
                <ProbabilityBar prob={h.prob_up} />
              </div>
            </div>
            <div className="space-y-1 text-xs leading-5" style={{ color: 'var(--color-text-secondary)' }}>
              <div className="flex justify-between gap-2">
                <span>قیمت میانه</span>
                <span className="tabular font-medium" style={{ color: 'var(--color-text-primary)' }}>
                  <bdi>{formatPrice(h.prices.p50)}</bdi>
                </span>
              </div>
              <div className="flex justify-between gap-2">
                <span>بازه‌ی محتمل ۸۰٪</span>
                <span className="tabular font-medium" style={{ color: 'var(--color-text-primary)' }}>
                  <bdi>{formatPct(h.prices.p10 / basePrice - 1, 0)}</bdi> تا <bdi>{formatPct(h.prices.p90 / basePrice - 1, 0)}</bdi>
                </span>
              </div>
              <div className="flex justify-between gap-2">
                <span>تاریخ هدف</span>
                <span className="tabular">{formatDate(h.target_date)}</span>
              </div>
            </div>
          </button>
        );
      })}
    </div>
  </div>
);

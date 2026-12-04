'use client';

import clsx from 'clsx';

import type { HorizonForecast } from '../types';
import { formatDate, formatPct, formatPrice, formatProb, horizonLabel } from '../utils';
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
  <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5" role="radiogroup" aria-label="Forecast horizon">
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
            'flex cursor-pointer flex-col gap-2.5 rounded-2xl border p-4 text-left transition-all',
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
            <span className="text-sm font-semibold" style={{ color: 'var(--color-text-heading)' }}>
              {horizonLabel(h.horizon)}
            </span>
            <DirectionPill direction={h.direction} size="sm" label={h.direction === 'NEUTRAL' ? 'Neutral' : undefined} />
          </div>
          <div>
            <div className="flex items-baseline justify-between">
              <span className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
                Chance up
              </span>
              <span className="tabular text-lg font-semibold" style={{ color: 'var(--color-text-heading)' }}>
                {formatProb(h.prob_up)}
              </span>
            </div>
            <div className="mt-1.5">
              <ProbabilityBar prob={h.prob_up} />
            </div>
          </div>
          <div className="space-y-1 text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            <div className="flex justify-between gap-2">
              <span>Median</span>
              <span className="tabular font-medium" style={{ color: 'var(--color-text-primary)' }}>
                {formatPrice(h.prices.p50)}{' '}
                <span style={{ color: 'var(--color-text-muted)' }}>({formatPct(h.median_return)})</span>
              </span>
            </div>
            <div className="flex justify-between gap-2">
              <span>80% range</span>
              <span className="tabular font-medium" style={{ color: 'var(--color-text-primary)' }}>
                {formatPct(h.prices.p10 / basePrice - 1, 0)} … {formatPct(h.prices.p90 / basePrice - 1, 0)}
              </span>
            </div>
            <div className="flex justify-between gap-2">
              <span>Target</span>
              <span className="tabular">{formatDate(h.target_date)}</span>
            </div>
          </div>
        </button>
      );
    })}
  </div>
);

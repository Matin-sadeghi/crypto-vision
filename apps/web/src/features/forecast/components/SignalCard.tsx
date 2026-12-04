'use client';

import { DsTypography } from '@crypto/ui';
import { ShieldAlert, ShieldCheck, ShieldQuestion } from 'lucide-react';

import type { Forecast } from '../types';
import { formatPct } from '../utils';
import { SectionCard } from './primitives';

const RELIABILITY = {
  'Proven edge': {
    icon: ShieldCheck,
    color: 'var(--color-success)',
    text: 'In the walk-forward backtest these probabilities scored clearly better than always guessing the base rate.',
  },
  'Slight edge': {
    icon: ShieldQuestion,
    color: 'var(--color-warning)',
    text: 'The backtest shows a small advantage over the base rate. Treat it as a tilt, not a call.',
  },
  'No proven edge': {
    icon: ShieldAlert,
    color: 'var(--color-text-secondary)',
    text: 'Out of sample, this model has not beaten the base rate for this coin, so its probabilities are pulled close to 50%. The price ranges are still useful for sizing risk.',
  },
} as const;

const labelColor = (score: number) =>
  score >= 5 ? 'var(--chart-up)' : score <= -5 ? 'var(--chart-down)' : 'var(--color-text-heading)';

export const SignalCard = ({ forecast }: { forecast: Forecast }) => {
  const { signal } = forecast;
  const rel = RELIABILITY[signal.reliability];
  const Icon = rel.icon;
  const pos = (Math.max(-100, Math.min(100, signal.score)) + 100) / 2;

  return (
    <SectionCard title="AI signal" subtitle="Blend of all five horizons, weighted toward 1 week">
      <div className="flex items-baseline gap-3">
        <span className="text-3xl font-semibold" style={{ color: labelColor(signal.score) }}>
          {signal.label}
        </span>
        <span className="tabular text-sm" style={{ color: 'var(--color-text-secondary)' }}>
          score {signal.score > 0 ? '+' : ''}
          {signal.score.toFixed(0)}
        </span>
      </div>

      <div className="mt-4" aria-hidden>
        <div
          className="relative h-2 rounded-full"
          style={{
            background:
              'linear-gradient(90deg, var(--chart-down), color-mix(in srgb, var(--chart-neutral) 60%, transparent) 50%, var(--chart-up))',
            opacity: 0.85,
          }}
        >
          <div
            className="absolute top-1/2 size-4 -translate-x-1/2 -translate-y-1/2 rounded-full border-2"
            style={{
              left: `${pos}%`,
              backgroundColor: 'var(--color-card-background)',
              borderColor: 'var(--color-text-heading)',
            }}
          />
        </div>
        <div className="mt-1.5 flex justify-between text-[11px]" style={{ color: 'var(--color-text-muted)' }}>
          <span>Bearish</span>
          <span>Neutral</span>
          <span>Bullish</span>
        </div>
      </div>

      <div
        className="mt-5 flex gap-3 rounded-xl p-3"
        style={{ backgroundColor: `color-mix(in srgb, ${rel.color} 9%, transparent)` }}
      >
        <Icon className="mt-0.5 size-5 shrink-0" style={{ color: rel.color }} aria-hidden />
        <div>
          <div className="text-sm font-semibold" style={{ color: rel.color }}>
            {signal.reliability}
          </div>
          <DsTypography variant="caption" color="textSecondary" className="mt-1 leading-relaxed">
            {rel.text} Brier skill {formatPct(signal.skill_score, 1)}, accuracy vs baseline{' '}
            {formatPct(signal.accuracy_edge, 1)}.
          </DsTypography>
        </div>
      </div>
    </SectionCard>
  );
};

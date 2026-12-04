import type { Direction } from '../types';

export const formatPrice = (value: number | null | undefined) => {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—';
  const digits = value >= 1000 ? 0 : value >= 1 ? 2 : value >= 0.01 ? 4 : 6;
  return `$${value.toLocaleString('en-US', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })}`;
};

export const formatCompactPrice = (value: number) => {
  if (Math.abs(value) >= 10000)
    return `$${value.toLocaleString('en-US', { notation: 'compact', maximumFractionDigits: 1 })}`;
  return formatPrice(value);
};

export const formatPct = (value: number | null | undefined, digits = 1, signed = true) => {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—';
  const s = (value * 100).toFixed(digits);
  return signed && value > 0 ? `+${s}%` : `${s}%`;
};

export const formatProb = (p: number) => `${Math.round(p * 100)}%`;

export const formatDate = (iso: string, withYear = false) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    ...(withYear ? { year: 'numeric' } : {}),
    timeZone: 'UTC',
  });

export const horizonLabel = (h: number) => (h === 1 ? '1 day' : `${h} days`);
export const horizonShort = (h: number) => `${h}D`;

export const directionColor = (d: Direction) =>
  d === 'UP' ? 'var(--chart-up)' : d === 'DOWN' ? 'var(--chart-down)' : 'var(--chart-neutral)';

export const changeColor = (v: number | null | undefined) =>
  v === null || v === undefined || v === 0
    ? 'var(--color-text-secondary)'
    : v > 0
      ? 'var(--color-success)'
      : 'var(--color-danger)';

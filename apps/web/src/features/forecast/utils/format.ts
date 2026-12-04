import type { Direction } from '../types';

const LOCALE = 'fa-IR';

const priceDigits = (v: number) => (Math.abs(v) >= 1000 ? 0 : Math.abs(v) >= 1 ? 2 : Math.abs(v) >= 0.01 ? 4 : 6);

/** Persian digits, e.g. ۵۲٬۸۵۳ */
export const formatNumber = (value: number, maxDigits = 0) =>
  new Intl.NumberFormat(LOCALE, { maximumFractionDigits: maxDigits }).format(value);

/** Dollar price with Persian digits, e.g. $۵۲٬۸۵۳ */
export const formatPrice = (value: number | null | undefined) => {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—';
  const d = priceDigits(value);
  return new Intl.NumberFormat(LOCALE, {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: d,
    maximumFractionDigits: d,
  }).format(value);
};

/** Short price for chart axes (no currency sign). */
export const formatAxisPrice = (value: number) => formatNumber(value, priceDigits(value));

export const formatCompactPrice = (value: number) =>
  Math.abs(value) >= 10000 ? `${formatNumber(value / 1000, 1)} هزار دلار` : formatPrice(value);

/** Signed percent with Persian digits, e.g. +۳٫۲٪ or −۱۰٫۳٪ */
export const formatPct = (value: number | null | undefined, digits = 1, signed = true) => {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—';
  return new Intl.NumberFormat(LOCALE, {
    style: 'percent',
    maximumFractionDigits: digits,
    minimumFractionDigits: 0,
    signDisplay: signed ? 'exceptZero' : 'auto',
  }).format(value);
};

export const formatProb = (p: number) => formatPct(p, 0, false);

/** Solar Hijri date, e.g. ۱۲ آذر (or ۱۲ آذر ۱۴۰۵). Input is an ISO date (UTC). */
export const formatDate = (iso: string, withYear = false) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString(LOCALE, {
    month: 'long',
    day: 'numeric',
    ...(withYear ? { year: 'numeric' } : {}),
    timeZone: 'UTC',
  });

export const horizonLabel = (h: number) => `${formatNumber(h)} روز`;
export const horizonShort = (h: number) => `${formatNumber(h)} روزه`;

/** Days until the target day's candle closes (00:00 UTC the day after). */
export const daysUntilResult = (targetIso: string) => {
  const closes = new Date(`${targetIso}T00:00:00Z`).getTime() + 86_400_000;
  return Math.max(0, Math.ceil((closes - Date.now()) / 86_400_000));
};

export const directionColor = (d: Direction) =>
  d === 'UP' ? 'var(--chart-up)' : d === 'DOWN' ? 'var(--chart-down)' : 'var(--chart-neutral)';

export const changeColor = (v: number | null | undefined) =>
  v === null || v === undefined || v === 0
    ? 'var(--color-text-secondary)'
    : v > 0
      ? 'var(--color-success)'
      : 'var(--color-danger)';

/** The probability of the direction the model actually called. */
export const callProbability = (direction: Direction, probUp: number) =>
  direction === 'DOWN' ? 1 - probUp : probUp;

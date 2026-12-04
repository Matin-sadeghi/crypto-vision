'use client';

import { DsCustomCard, DsTypography } from '@crypto/ui';
import clsx from 'clsx';
import { ArrowDownRight, ArrowUpRight, Minus } from 'lucide-react';
import type { ReactNode } from 'react';

import type { Direction } from '../types';
import { changeColor, directionColor, formatPct } from '../utils';

export const SectionCard = ({
  title,
  subtitle,
  actions,
  children,
  className,
}: {
  title?: ReactNode;
  subtitle?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) => (
  <DsCustomCard bg="cardBackground" className={clsx('min-w-0', className)}>
    {(title || actions) && (
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          {title && (
            <DsTypography as="h2" variant="h5" color="textHeading" className="font-semibold">
              {title}
            </DsTypography>
          )}
          {subtitle && (
            <DsTypography variant="helperText" color="textSecondary" className="mt-1">
              {subtitle}
            </DsTypography>
          )}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
    )}
    {children}
  </DsCustomCard>
);

export const ChangeText = ({
  value,
  digits = 2,
  className,
}: {
  value: number | null | undefined;
  digits?: number;
  className?: string;
}) => {
  const Icon = !value ? Minus : value > 0 ? ArrowUpRight : ArrowDownRight;
  return (
    <span
      className={clsx('tabular inline-flex items-center gap-0.5 font-medium', className)}
      style={{ color: changeColor(value) }}
    >
      <Icon className="size-3.5 shrink-0" aria-hidden />
      {formatPct(value, digits)}
    </span>
  );
};

const DIRECTION_TEXT: Record<Direction, string> = {
  UP: 'Up',
  DOWN: 'Down',
  NEUTRAL: 'No clear edge',
};

export const DirectionPill = ({
  direction,
  size = 'md',
  label,
}: {
  direction: Direction;
  size?: 'sm' | 'md';
  label?: string;
}) => {
  const Icon = direction === 'UP' ? ArrowUpRight : direction === 'DOWN' ? ArrowDownRight : Minus;
  const color = directionColor(direction);
  return (
    <span
      className={clsx(
        'inline-flex items-center gap-1 rounded-full font-semibold whitespace-nowrap',
        size === 'sm' ? 'px-2 py-0.5 text-xs' : 'px-2.5 py-1 text-sm',
      )}
      style={{ color, backgroundColor: `color-mix(in srgb, ${color} 14%, transparent)` }}
    >
      <Icon className={size === 'sm' ? 'size-3' : 'size-3.5'} aria-hidden />
      {label ?? DIRECTION_TEXT[direction]}
    </span>
  );
};

export function Segmented<T extends string | number>({
  options,
  value,
  onChange,
  ariaLabel,
}: {
  options: { value: T; label: ReactNode }[];
  value: T;
  onChange: (value: T) => void;
  ariaLabel: string;
}) {
  return (
    <div
      role="radiogroup"
      aria-label={ariaLabel}
      className="inline-flex rounded-lg border p-0.5"
      style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-background)' }}
    >
      {options.map((o) => {
        const active = o.value === value;
        return (
          <button
            key={String(o.value)}
            type="button"
            role="radio"
            aria-checked={active}
            onClick={() => onChange(o.value)}
            className={clsx(
              'cursor-pointer rounded-md px-2.5 py-1 text-xs font-semibold transition-colors',
              active ? 'shadow-sm' : 'hover:opacity-80',
            )}
            style={{
              backgroundColor: active ? 'var(--color-card-background)' : 'transparent',
              color: active ? 'var(--color-text-heading)' : 'var(--color-text-secondary)',
            }}
          >
            {o.label}
          </button>
        );
      })}
    </div>
  );
}

export const StatTile = ({
  label,
  value,
  hint,
  accent,
}: {
  label: ReactNode;
  value: ReactNode;
  hint?: ReactNode;
  accent?: ReactNode;
}) => (
  <DsCustomCard bg="cardBackground" className="min-w-0">
    <div className="flex items-start justify-between gap-2">
      <DsTypography variant="helperText" color="textSecondary">
        {label}
      </DsTypography>
      {accent}
    </div>
    <div className="mt-2 text-2xl font-semibold" style={{ color: 'var(--color-text-heading)' }}>
      {value}
    </div>
    {hint && (
      <DsTypography variant="caption" color="textMuted" className="mt-1.5">
        {hint}
      </DsTypography>
    )}
  </DsCustomCard>
);

export const LegendSwatch = ({
  color,
  label,
  kind = 'line',
  dashed,
  active = true,
  onClick,
}: {
  color: string;
  label: string;
  kind?: 'line' | 'area';
  dashed?: boolean;
  active?: boolean;
  onClick?: () => void;
}) => {
  const swatch =
    kind === 'area' ? (
      <span
        className="inline-block h-2.5 w-4 rounded-sm"
        style={{ backgroundColor: `color-mix(in srgb, ${color} 35%, transparent)` }}
      />
    ) : (
      <span
        className="inline-block w-4"
        style={{ borderTop: `2px ${dashed ? 'dashed' : 'solid'} ${color}` }}
      />
    );
  const content = (
    <>
      {swatch}
      <span>{label}</span>
    </>
  );
  const cls = clsx(
    'inline-flex items-center gap-1.5 text-xs',
    onClick && 'cursor-pointer rounded-md px-1.5 py-0.5 hover:bg-black/5 dark:hover:bg-white/5',
    !active && 'opacity-40',
  );
  return onClick ? (
    <button type="button" aria-pressed={active} onClick={onClick} className={cls} style={{ color: 'var(--color-text-secondary)' }}>
      {content}
    </button>
  ) : (
    <span className={cls} style={{ color: 'var(--color-text-secondary)' }}>
      {content}
    </span>
  );
};

export const ProbabilityBar = ({ prob }: { prob: number }) => {
  const color = prob >= 0.5 ? 'var(--chart-up)' : 'var(--chart-down)';
  const left = Math.min(prob, 0.5) * 100;
  const width = Math.abs(prob - 0.5) * 100;
  return (
    <div
      className="relative h-1.5 w-full overflow-hidden rounded-full"
      style={{ backgroundColor: 'var(--chart-grid)' }}
      aria-hidden
    >
      <div className="absolute inset-y-0" style={{ left: `${left}%`, width: `${width}%`, backgroundColor: color }} />
      <div className="absolute inset-y-0 left-1/2 w-px" style={{ backgroundColor: 'var(--chart-axis)' }} />
    </div>
  );
};

export const Pill = ({ children, tone = 'neutral' }: { children: ReactNode; tone?: 'neutral' | 'info' | 'warning' | 'success' }) => {
  const color =
    tone === 'info'
      ? 'var(--color-info)'
      : tone === 'warning'
        ? 'var(--color-warning)'
        : tone === 'success'
          ? 'var(--color-success)'
          : 'var(--color-text-secondary)';
  return (
    <span
      className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap"
      style={{ color, backgroundColor: `color-mix(in srgb, ${color} 12%, transparent)` }}
    >
      {children}
    </span>
  );
};

export const ChartTooltipBox = ({ children }: { children: ReactNode }) => (
  <div
    className="min-w-44 rounded-lg border px-3 py-2 text-xs shadow-lg"
    style={{
      backgroundColor: 'var(--color-card-background)',
      borderColor: 'var(--color-border)',
      color: 'var(--color-text-primary)',
    }}
  >
    {children}
  </div>
);

export const TooltipRow = ({
  color,
  label,
  value,
}: {
  color?: string;
  label: ReactNode;
  value: ReactNode;
}) => (
  <div className="flex items-center justify-between gap-4 py-0.5">
    <span className="inline-flex items-center gap-1.5" style={{ color: 'var(--color-text-secondary)' }}>
      {color && <span className="inline-block size-2 rounded-full" style={{ backgroundColor: color }} />}
      {label}
    </span>
    <span className="tabular font-medium">{value}</span>
  </div>
);

'use client';

import { ArrowDownRight, ArrowUpRight } from 'lucide-react';

import type { Driver } from '../types';
import { DRIVER_LABEL } from '../utils';
import { SectionCard } from './primitives';

/** Diverging bars: how much each input pushes today's 1-week call toward up or down. */
export const DriversChart = ({ drivers }: { drivers: Driver[] }) => {
  const max = Math.max(...drivers.map((d) => Math.abs(d.impact)), 0.0001);
  return (
    <SectionCard
      title="چه چیزی روی پیش‌بینی ۷ روزه اثر گذاشته؟"
      subtitle="مهم‌ترین ورودی‌های امروز. میله‌ی سبز (سمت راست خط وسط) به سمت افزایش و میله‌ی قرمز به سمت کاهش هل می‌دهد."
    >
      <ul className="space-y-3">
        {drivers.map((d) => {
          const up = d.impact > 0;
          const width = (Math.abs(d.impact) / max) * 50;
          const color = up ? 'var(--chart-up)' : 'var(--chart-down)';
          const Icon = up ? ArrowUpRight : ArrowDownRight;
          return (
            <li key={d.feature}>
              <div className="mb-1 flex items-center justify-between gap-2 text-xs">
                <span style={{ color: 'var(--color-text-primary)' }}>{DRIVER_LABEL[d.feature] ?? d.label}</span>
                <span className="inline-flex items-center gap-0.5 font-semibold" style={{ color }}>
                  <Icon className="size-3" aria-hidden />
                  {up ? 'به سمت افزایش' : 'به سمت کاهش'}
                </span>
              </div>
              <div dir="ltr" className="relative h-2 rounded-full" style={{ backgroundColor: 'var(--chart-grid)' }}>
                <div className="absolute inset-y-0 left-1/2 w-px" style={{ backgroundColor: 'var(--chart-axis)' }} />
                <div
                  className="absolute inset-y-0 rounded-full"
                  style={{ backgroundColor: color, width: `${width}%`, left: up ? '50%' : `${50 - width}%` }}
                />
              </div>
            </li>
          );
        })}
      </ul>
    </SectionCard>
  );
};

'use client';

import { ShieldAlert, ShieldCheck, ShieldQuestion } from 'lucide-react';

import type { Forecast } from '../types';
import { formatNumber, formatPct, RELIABILITY_LABEL, SIGNAL_LABEL } from '../utils';
import { SectionCard } from './primitives';

const RELIABILITY = {
  'Proven edge': {
    icon: ShieldCheck,
    color: 'var(--color-success)',
    text: 'در آزمون روی گذشته، احتمال‌های این مدل برای این ارز به‌طور محسوسی بهتر از حدس ساده بوده است؛ یعنی کمی بیشتر از نیمی از مواقع درست گفته، نه همیشه. بازار ممکن است تغییر کند و این برتری از بین برود؛ هیچ تضمینی برای آینده نیست.',
  },
  'Slight edge': {
    icon: ShieldQuestion,
    color: 'var(--color-warning)',
    text: 'در آزمون روی گذشته فقط برتری خیلی کمی نسبت به حدس ساده دیده شد. آن را یک تمایل ضعیف ببینید، نه یک پیش‌بینی مطمئن.',
  },
  'No proven edge': {
    icon: ShieldAlert,
    color: 'var(--color-danger)',
    text: 'در آزمون روی گذشته، این مدل برای این ارز از حدس ساده (شیر یا خط) بهتر نبوده است؛ به همین دلیل احتمال‌ها نزدیک ۵۰٪ نگه داشته شده‌اند. روی جهت این پیش‌بینی حساب نکنید؛ بازه‌های قیمت برای فهم میزان ریسک مفیدترند.',
  },
} as const;

const labelColor = (score: number) =>
  score >= 5 ? 'var(--chart-up)' : score <= -5 ? 'var(--chart-down)' : 'var(--color-text-heading)';

export const SignalCard = ({ forecast }: { forecast: Forecast }) => {
  const { signal } = forecast;
  const rel = RELIABILITY[signal.reliability];
  const Icon = rel.icon;
  const pos = (Math.max(-100, Math.min(100, signal.score)) + 100) / 2;
  const unreliable = signal.reliability === 'No proven edge';

  return (
    <SectionCard title="جمع‌بندی هوش مصنوعی" subtitle="ترکیب هر پنج مدت، با وزن بیشتر برای ۷ روز">
      <div className="flex flex-wrap items-baseline gap-3">
        <span className="text-3xl font-bold" style={{ color: unreliable ? 'var(--color-text-secondary)' : labelColor(signal.score) }}>
          {SIGNAL_LABEL[signal.label]}
        </span>
        <span className="tabular text-sm" style={{ color: 'var(--color-text-secondary)' }}>
          امتیاز <bdi>{formatNumber(Math.round(signal.score))}</bdi> (در مقیاس منفی ۱۰۰ تا مثبت ۱۰۰)
        </span>
        {unreliable && (
          <span className="text-sm font-semibold" style={{ color: 'var(--color-danger)' }}>
            (قابل اتکا نیست)
          </span>
        )}
      </div>

      <div className="mt-4" aria-hidden dir="ltr">
        <div
          className="relative h-2 rounded-full"
          style={{
            background:
              'linear-gradient(90deg, var(--chart-down), color-mix(in srgb, var(--chart-neutral) 60%, transparent) 50%, var(--chart-up))',
            opacity: unreliable ? 0.4 : 0.85,
          }}
        >
          <div
            className="absolute top-1/2 size-4 -translate-x-1/2 -translate-y-1/2 rounded-full border-2"
            style={{ left: `${pos}%`, backgroundColor: 'var(--color-card-background)', borderColor: 'var(--color-text-heading)' }}
          />
        </div>
        <div className="mt-1.5 flex justify-between text-[11px]" style={{ color: 'var(--color-text-muted)' }}>
          <span>نزولی</span>
          <span>خنثی</span>
          <span>صعودی</span>
        </div>
      </div>

      <div className="mt-5 flex gap-3 rounded-xl p-3" style={{ backgroundColor: `color-mix(in srgb, ${rel.color} 9%, transparent)` }}>
        <Icon className="mt-0.5 size-5 shrink-0" style={{ color: rel.color }} aria-hidden />
        <div>
          <div className="text-sm font-bold" style={{ color: rel.color }}>
            میزان اعتبار: {RELIABILITY_LABEL[signal.reliability]}
          </div>
          <p className="mt-1 text-xs leading-6" style={{ color: 'var(--color-text-secondary)' }}>
            {rel.text}
          </p>
          <p className="mt-1 text-[11px]" style={{ color: 'var(--color-text-muted)' }}>
            امتیاز مهارت (Brier): <bdi>{formatPct(signal.skill_score, 1)}</bdi> · دقت نسبت به حدس ساده:{' '}
            <bdi>{formatPct(signal.accuracy_edge, 1)}</bdi>
          </p>
        </div>
      </div>
    </SectionCard>
  );
};

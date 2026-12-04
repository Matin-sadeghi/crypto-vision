'use client';

import { DsSkeleton } from '@crypto/ui';
import { CheckCircle2, CircleHelp, Clock, Scale, XCircle } from 'lucide-react';
import { useMemo, useState } from 'react';

import { usePredictionHistory } from '../hooks';
import type { SavedPrediction, TrackScore } from '../types';
import {
  callChance,
  coinName,
  daysUntilResult,
  DIRECTION_VERB,
  directionColor,
  formatDate,
  formatNumber,
  formatPct,
  formatPrice,
  horizonLabel,
} from '../utils';
import { ChangeText, DirectionIcon, PriceRange, SectionCard, Segmented } from './primitives';

const MIN_FOR_VERDICT = 20;
const PAGE = 10;

/** Plain-language judgement of the live record, with a 95% confidence check against a coin flip. */
const verdict = (s: TrackScore) => {
  const n = s.directional;
  if (n < MIN_FOR_VERDICT || s.accuracy === null) {
    return {
      tone: 'var(--color-warning)',
      icon: CircleHelp,
      title: 'هنوز برای قضاوت زود است',
      text: `تا الان ${formatNumber(n)} پیش‌بینی جهت‌دار نتیجه گرفته است. برای اینکه بفهمیم مدل واقعاً از «شیر یا خط» (۵۰٪) بهتر است، دست‌کم ${formatNumber(MIN_FOR_VERDICT)} نتیجه لازم است. تا آن موقع به این پیش‌بینی‌ها تکیه نکنید.`,
    };
  }
  const margin = 1.96 * Math.sqrt((s.accuracy * (1 - s.accuracy)) / n);
  if (s.accuracy - margin > 0.5) {
    return {
      tone: 'var(--color-success)',
      icon: CheckCircle2,
      title: 'تا اینجا بهتر از شیر یا خط',
      text: `دقت ${formatPct(s.accuracy, 0, false)} از ${formatNumber(n)} پیش‌بینی، به‌طور معنادار بالاتر از ۵۰٪ است. با این حال عملکرد گذشته تضمینی برای آینده نیست.`,
    };
  }
  if (s.accuracy + margin < 0.5) {
    return {
      tone: 'var(--color-danger)',
      icon: XCircle,
      title: 'تا اینجا بدتر از شیر یا خط',
      text: `دقت ${formatPct(s.accuracy, 0, false)} از ${formatNumber(n)} پیش‌بینی، به‌طور معنادار پایین‌تر از ۵۰٪ است. به این مدل اعتماد نکنید.`,
    };
  }
  return {
    tone: 'var(--color-text-secondary)',
    icon: Scale,
    title: 'فرقی با شیر یا خط ندارد',
    text: `دقت ${formatPct(s.accuracy, 0, false)} از ${formatNumber(n)} پیش‌بینی است، اما این عدد از نظر آماری با ۵۰٪ (شیر یا خط) تفاوت معناداری ندارد.`,
  };
};

const ResultBadge = ({ p }: { p: SavedPrediction }) => {
  let color = 'var(--color-text-secondary)';
  let Icon = Clock;
  let title = 'در انتظار نتیجه';
  let sub = '';
  if (p.status === 'pending') {
    const d = daysUntilResult(p.target_date);
    sub = d === 0 ? 'به‌زودی' : `${formatNumber(d)} روز دیگر`;
  } else if (p.correct === null) {
    Icon = CircleHelp;
    title = 'بدون پیش‌بینی جهت';
    sub = 'در دقت حساب نمی‌شود';
  } else if (p.correct) {
    color = 'var(--color-success)';
    Icon = CheckCircle2;
    title = 'درست بود';
  } else {
    color = 'var(--color-danger)';
    Icon = XCircle;
    title = 'غلط بود';
  }
  return (
    <div
      className="flex w-28 shrink-0 flex-col items-center justify-center gap-1 rounded-xl px-2 py-3 text-center"
      style={{ color, backgroundColor: `color-mix(in srgb, ${color} 11%, transparent)` }}
    >
      <Icon className="size-6" aria-hidden />
      <span className="text-sm font-bold">{title}</span>
      {sub && <span className="text-[11px] opacity-80">{sub}</span>}
    </div>
  );
};

const PredictionRow = ({ p, showCoin }: { p: SavedPrediction; showCoin: boolean }) => {
  const color = directionColor(p.direction);
  const hasBand = p.low_price !== null && p.high_price !== null;
  return (
    <li
      className="flex gap-4 rounded-2xl border p-4"
      style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-card-background)' }}
    >
      <ResultBadge p={p} />
      <div className="min-w-0 flex-1 space-y-1.5 text-sm leading-7" style={{ color: 'var(--color-text-primary)' }}>
        <div className="flex flex-wrap items-center gap-x-2 text-xs" style={{ color: 'var(--color-text-secondary)' }}>
          {showCoin && (
            <span className="font-bold" style={{ color: 'var(--color-text-heading)' }}>
              {coinName(p.symbol)} ({p.symbol})
            </span>
          )}
          <span>
            پیش‌بینی {formatDate(p.base_date, true)} برای {horizonLabel(p.horizon)} بعد (تا {formatDate(p.target_date, true)})
          </span>
          {p.model_version !== '2.0' && <span className="opacity-70">· مدل قدیمی v{p.model_version}</span>}
        </div>

        <div>
          <span style={{ color: 'var(--color-text-secondary)' }}>مدل گفت: </span>
          <span className="inline-flex items-center gap-1 font-bold" style={{ color }}>
            <DirectionIcon direction={p.direction} className="size-4" />
            {DIRECTION_VERB[p.direction]}
          </span>
          <span style={{ color: 'var(--color-text-secondary)' }}> — {callChance(p.direction, p.prob_up)}</span>
        </div>

        <div>
          <span style={{ color: 'var(--color-text-secondary)' }}>قیمت در روز پیش‌بینی: </span>
          <bdi className="tabular font-medium">{formatPrice(p.base_price)}</bdi>
          <span className="mx-2" style={{ color: 'var(--color-text-muted)' }}>
            ←
          </span>
          {p.status === 'done' && p.actual_price !== null ? (
            <>
              <span style={{ color: 'var(--color-text-secondary)' }}>قیمت واقعی در {formatDate(p.target_date)}: </span>
              <bdi className="tabular font-bold">{formatPrice(p.actual_price)}</bdi>{' '}
              <ChangeText value={p.actual_change_pct === null ? null : p.actual_change_pct / 100} />
            </>
          ) : (
            <span style={{ color: 'var(--color-text-muted)' }}>قیمت واقعی هنوز مشخص نیست</span>
          )}
        </div>

        {hasBand && (
          <div className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            بازه‌ی محتمل (۸۰٪): <PriceRange low={p.low_price!} high={p.high_price!} format={formatPrice} />
            {p.within_band === true && (
              <span className="ms-2 font-semibold" style={{ color: 'var(--color-success)' }}>
                ✓ قیمت داخل بازه ماند
              </span>
            )}
            {p.within_band === false && (
              <span className="ms-2 font-semibold" style={{ color: 'var(--color-danger)' }}>
                ✗ قیمت از بازه بیرون زد
              </span>
            )}
          </div>
        )}
      </div>
    </li>
  );
};

export const TrackRecord = ({ symbol }: { symbol?: string }) => {
  const { history, isLoading } = usePredictionHistory(symbol);
  const [status, setStatus] = useState<'all' | 'done' | 'pending'>('all');
  const [horizon, setHorizon] = useState<number>(0);
  const [shown, setShown] = useState(PAGE);

  const rows = useMemo(
    () =>
      (history?.predictions ?? [])
        .filter((p) => status === 'all' || p.status === status)
        .filter((p) => horizon === 0 || p.horizon === horizon)
        .sort((a, b) => (a.status === b.status ? b.target_date.localeCompare(a.target_date) : a.status === 'done' ? -1 : 1)),
    [history, status, horizon],
  );

  const s = history?.summary;
  const v = s ? verdict(s) : null;
  const wrong = s ? s.directional - s.correct : 0;

  return (
    <SectionCard
      title="کارنامه‌ی پیش‌بینی‌ها: چه گفتیم و چه شد"
      subtitle="هر پیش‌بینی ذخیره می‌شود و وقتی تاریخ هدفش رسید، با قیمت واقعی مقایسه می‌شود. «درست» یعنی جهت حرکت قیمت (بالا یا پایین) را درست گفته است."
    >
      {s && v && (
        <div className="mb-5 grid gap-4 lg:grid-cols-[1fr_1.3fr]">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-2 xl:grid-cols-4">
            <Score label="درست" value={s.correct} color="var(--color-success)" />
            <Score label="غلط" value={wrong} color="var(--color-danger)" />
            <Score label="در انتظار" value={s.pending} color="var(--color-text-secondary)" />
            <Score
              label="دقت (شیر یا خط = ۵۰٪)"
              value={s.accuracy === null ? '—' : formatPct(s.accuracy, 0, false)}
              color="var(--color-text-heading)"
            />
          </div>
          <div
            className="flex gap-3 rounded-xl p-4"
            style={{ backgroundColor: `color-mix(in srgb, ${v.tone} 10%, transparent)` }}
          >
            <v.icon className="mt-0.5 size-6 shrink-0" style={{ color: v.tone }} aria-hidden />
            <div>
              <div className="font-bold" style={{ color: v.tone }}>
                {v.title}
              </div>
              <p className="mt-1 text-xs leading-6" style={{ color: 'var(--color-text-secondary)' }}>
                {v.text}
                {s.band_coverage !== null &&
                  ` قیمت واقعی در ${formatPct(s.band_coverage, 0, false)} موارد داخل بازه‌ی ۸۰٪ پیش‌بینی‌شده ماند.`}
              </p>
            </div>
          </div>
        </div>
      )}

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Segmented
          ariaLabel="وضعیت"
          value={status}
          onChange={(x) => {
            setStatus(x);
            setShown(PAGE);
          }}
          options={[
            { value: 'all', label: 'همه' },
            { value: 'done', label: 'نتیجه‌دار' },
            { value: 'pending', label: 'در انتظار' },
          ]}
        />
        <Segmented
          ariaLabel="مدت"
          value={horizon}
          onChange={(x) => {
            setHorizon(x);
            setShown(PAGE);
          }}
          options={[{ value: 0, label: 'همه‌ی مدت‌ها' }, ...[1, 3, 7, 14, 30].map((h) => ({ value: h, label: horizonLabel(h) }))]}
        />
      </div>

      {isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <DsSkeleton key={i} height={110} className="rounded-2xl" />
          ))}
        </div>
      ) : rows.length === 0 ? (
        <p className="py-8 text-center text-sm" style={{ color: 'var(--color-text-muted)' }}>
          پیش‌بینی‌ای با این فیلتر وجود ندارد.
        </p>
      ) : (
        <>
          <ul className="space-y-3">
            {rows.slice(0, shown).map((p) => (
              <PredictionRow key={p.id} p={p} showCoin={!symbol} />
            ))}
          </ul>
          {rows.length > shown && (
            <div className="mt-4 text-center">
              <button
                type="button"
                onClick={() => setShown((n) => n + PAGE)}
                className="cursor-pointer rounded-lg border px-4 py-2 text-sm font-semibold"
                style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-primary)' }}
              >
                نمایش {formatNumber(Math.min(PAGE, rows.length - shown))} مورد دیگر (از {formatNumber(rows.length - shown)})
              </button>
            </div>
          )}
        </>
      )}
    </SectionCard>
  );
};

const Score = ({ label, value, color }: { label: string; value: number | string; color: string }) => (
  <div className="rounded-xl border p-3" style={{ borderColor: 'var(--color-border)' }}>
    <div className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
      {label}
    </div>
    <div className="mt-1 text-2xl font-bold" style={{ color }}>
      {typeof value === 'number' ? formatNumber(value) : value}
    </div>
  </div>
);

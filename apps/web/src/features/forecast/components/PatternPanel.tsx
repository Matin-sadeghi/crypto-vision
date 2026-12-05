'use client';

import { ChevronDown } from 'lucide-react';

import type { ChartPattern } from '../types';
import { coinName, DIRECTION_LABEL, formatDate, formatNumber, formatPct, PATTERN_TEXT } from '../utils';
import { DirectionIcon, Pill, SectionCard } from './primitives';

const VERDICT: Record<ChartPattern['verdict'], { label: string; tone: 'success' | 'neutral' | 'warning' }> = {
  works: { label: 'اثر قابل اعتماد داشته', tone: 'success' },
  no_better: { label: 'فرق معناداری با روز معمولی نداشته', tone: 'neutral' },
  opposite: { label: 'برعکس عمل کرده', tone: 'warning' },
  too_few: { label: 'داده‌ی کافی نیست', tone: 'neutral' },
};

const text = (key: string) => PATTERN_TEXT[key] ?? { name: key, claim: '' };

const bookCall = (p: ChartPattern) =>
  p.expected === 'NEUTRAL' ? 'حرکت بزرگ' : DIRECTION_LABEL[p.expected];

/** «۷ روز بعد قیمت در ۵۳٪ موارد بالاتر بود؛ در یک روز معمولی ۵۲٪.» */
const realitySentence = (p: ChartPattern, coin: string) => {
  if (p.hit_rate === null || p.base_rate === null) return `این الگو تا امروز در تاریخچه‌ی ${coin} دیده نشده است.`;
  const seen =
    p.kind === 'event'
      ? `در تاریخچه‌ی ${coin} این الگو ${formatNumber(p.occurrences)} بار دیده شده`
      : `${coin} ${formatNumber(p.occurrences)} روز در این وضعیت بوده`;
  const what =
    p.expected === 'UP'
      ? 'قیمت بالاتر بود'
      : p.expected === 'DOWN'
        ? 'قیمت پایین‌تر بود'
        : 'حرکت قیمت بزرگ‌تر از حد معمول بود';
  const looksBig = p.verdict === 'no_better' && Math.abs(p.hit_rate - p.base_rate) >= 0.08;
  return `${seen}؛ ۷ روز بعد در ${formatPct(p.hit_rate, 0, false)} موارد ${what}. در یک روز معمولی همین اتفاق ${formatPct(p.base_rate, 0, false)} مواقع می‌افتد.${
    looksBig
      ? ` این اختلاف بزرگ به نظر می‌رسد، اما با این تعداد کم نمونه می‌تواند کاملاً تصادفی باشد؛ مثل سکه‌ای که در ${formatNumber(p.occurrences)} بار پرتاب، چند بار بیشتر شیر بیاید.`
      : ''
  }`;
};

const Bars = ({ p }: { p: ChartPattern }) => {
  if (p.hit_rate === null || p.base_rate === null) return null;
  const rows = [
    { label: 'بعد از این الگو', value: p.hit_rate, color: 'var(--chart-1)' },
    { label: 'یک روز معمولی', value: p.base_rate, color: 'var(--chart-neutral)' },
  ];
  return (
    <div className="mt-3 space-y-1.5" role="img" aria-label={`بعد از الگو ${formatPct(p.hit_rate, 0, false)}، روز معمولی ${formatPct(p.base_rate, 0, false)}`}>
      {rows.map((r) => (
        <div key={r.label} className="flex items-center gap-2 text-[11px]" style={{ color: 'var(--color-text-secondary)' }}>
          <span className="w-24 shrink-0">{r.label}</span>
          <span className="relative h-2 flex-1 overflow-hidden rounded-full" style={{ backgroundColor: 'var(--chart-grid)' }}>
            <span className="absolute inset-y-0 start-0 rounded-full" style={{ width: `${r.value * 100}%`, backgroundColor: r.color }} />
          </span>
          <span className="tabular w-9 shrink-0 text-end font-semibold" style={{ color: 'var(--color-text-primary)' }}>
            {formatPct(r.value, 0, false)}
          </span>
        </div>
      ))}
    </div>
  );
};

const ActiveCard = ({ p, coin }: { p: ChartPattern; coin: string }) => {
  const t = text(p.key);
  const v = VERDICT[p.verdict];
  return (
    <div className="rounded-xl border p-4" style={{ borderColor: 'var(--color-border)' }}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-bold" style={{ color: 'var(--color-text-heading)' }}>
          {t.name}
        </span>
        <Pill tone={v.tone}>{v.label}</Pill>
      </div>
      <p className="mt-2 text-xs leading-6" style={{ color: 'var(--color-text-secondary)' }}>
        <span className="inline-flex items-center gap-1 font-semibold" style={{ color: 'var(--color-text-primary)' }}>
          کتاب‌ها می‌گویند: <DirectionIcon direction={p.expected} className="size-3.5" /> {bookCall(p)}
        </span>{' '}
        — {t.claim}
      </p>
      <p className="mt-2 text-sm leading-7" style={{ color: 'var(--color-text-primary)' }}>
        <b>در عمل: </b>
        {realitySentence(p, coin)}
      </p>
      <Bars p={p} />
    </div>
  );
};

export const PatternPanel = ({ patterns, symbol }: { patterns?: ChartPattern[]; symbol: string }) => {
  if (!patterns?.length) return null;
  const coin = coinName(symbol);
  const active = patterns.filter((p) => p.active);
  const tested = patterns.filter((p) => p.verdict !== 'too_few');
  const working = patterns.filter((p) => p.verdict === 'works');

  return (
    <SectionCard
      title="الگوهای نموداری: کتاب‌ها چه می‌گویند، در عمل چه شد؟"
      subtitle={`برای هر الگوی کلاسیک تحلیل تکنیکال، همه‌ی دفعاتی که روی نمودار ${coin} ظاهر شده بررسی شده: آیا ۷ روز بعد قیمت همان‌طور حرکت کرد که کتاب‌ها می‌گویند، و آیا این از یک روز معمولی بیشتر بود؟`}
    >
      <div
        className="mb-5 rounded-xl p-3 text-sm leading-7"
        style={{ backgroundColor: 'var(--color-table-header-background)', color: 'var(--color-text-primary)' }}
      >
        {working.length === 0 ? (
          <>
            از {formatNumber(tested.length)} الگویی که داده‌ی کافی داشتند،{' '}
            <b>هیچ‌کدام به‌تنهایی برای {coin} بهتر از یک روز معمولی عمل نکرده است.</b> مدل همه‌ی این الگوها را با هم و کنار
            عوامل دیگر به کار می‌برد و ترکیبشان کمی دقت را بالا برده، اما دیدن یک الگو روی نمودار به‌تنهایی دلیل خرید یا فروش
            نیست.
          </>
        ) : (
          <>
            از {formatNumber(tested.length)} الگویی که داده‌ی کافی داشتند، {formatNumber(working.length)} الگو برای {coin} اثر
            قابل اعتمادی نشان داده‌اند ({working.map((p) => text(p.key).name).join('، ')}). حتی این‌ها هم فقط شانس را کمی تغییر
            می‌دهند و بارها اشتباه کرده‌اند.
          </>
        )}
      </div>

      <h3 className="mb-3 text-sm font-bold" style={{ color: 'var(--color-text-heading)' }}>
        الگوهایی که الان روی نمودار هستند ({formatNumber(active.length)})
      </h3>
      {active.length ? (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {active.map((p) => (
            <ActiveCard key={p.key} p={p} coin={coin} />
          ))}
        </div>
      ) : (
        <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
          امروز هیچ‌کدام از الگوهای کلاسیک روی نمودار {coin} دیده نمی‌شود.
        </p>
      )}

      <details className="group mt-5">
        <summary
          className="flex cursor-pointer list-none items-center gap-1 text-sm font-semibold"
          style={{ color: 'var(--color-primary)' }}
        >
          <ChevronDown className="size-4 transition-transform group-open:rotate-180" aria-hidden />
          کارنامه‌ی همه‌ی {formatNumber(patterns.length)} الگو برای {coin}
        </summary>
        <div className="mt-3 overflow-x-auto">
          <table className="tabular w-full text-sm">
            <thead>
              <tr className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
                <th className="py-2 pe-3 text-start font-medium">الگو</th>
                <th className="py-2 pe-3 text-start font-medium">کتاب‌ها می‌گویند</th>
                <th className="py-2 pe-3 text-start font-medium">دفعات</th>
                <th className="py-2 pe-3 text-start font-medium">درست درآمد (۷ روز بعد)</th>
                <th className="py-2 pe-3 text-start font-medium">روز معمولی</th>
                <th className="py-2 pe-3 text-start font-medium">نتیجه</th>
                <th className="py-2 text-start font-medium">آخرین بار</th>
              </tr>
            </thead>
            <tbody>
              {patterns.map((p) => {
                const v = VERDICT[p.verdict];
                return (
                  <tr key={p.key} className="border-t" style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-primary)' }}>
                    <td className="py-2 pe-3 font-medium whitespace-nowrap">
                      {text(p.key).name}
                      {p.active && (
                        <span className="ms-1.5 text-[10px] font-bold" style={{ color: 'var(--color-primary)' }}>
                          ● الان
                        </span>
                      )}
                    </td>
                    <td className="py-2 pe-3 whitespace-nowrap">
                      <span className="inline-flex items-center gap-1">
                        <DirectionIcon direction={p.expected} className="size-3.5" /> {bookCall(p)}
                      </span>
                    </td>
                    <td className="py-2 pe-3">
                      {formatNumber(p.occurrences)} {p.kind === 'event' ? 'بار' : 'روز'}
                    </td>
                    <td className="py-2 pe-3">{p.hit_rate === null ? '—' : formatPct(p.hit_rate, 0, false)}</td>
                    <td className="py-2 pe-3" style={{ color: 'var(--color-text-secondary)' }}>
                      {p.base_rate === null ? '—' : formatPct(p.base_rate, 0, false)}
                    </td>
                    <td className="py-2 pe-3">
                      <Pill tone={v.tone}>{v.label}</Pill>
                    </td>
                    <td className="py-2 whitespace-nowrap" style={{ color: 'var(--color-text-secondary)' }}>
                      {p.last_seen ? formatDate(p.last_seen) : '—'}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <p className="mt-3 text-xs leading-6" style={{ color: 'var(--color-text-muted)' }}>
            «اثر قابل اعتماد» یعنی اختلاف با یک روز معمولی آن‌قدر بزرگ بوده که به احتمال زیاد تصادفی نیست (بیش از ۳ برابر خطای
            آماری). چون ۲۳ الگو با هم بررسی می‌شوند، معیار عمداً سخت‌گیرانه است تا الگویی فقط از روی شانس «کارا» به نظر نرسد.
            الگوهایی که «روز» شمرده شده‌اند وضعیتی پایدارند و روزهای پشت‌سرهم آن‌ها مستقل نیستند.
          </p>
        </div>
      </details>
    </SectionCard>
  );
};

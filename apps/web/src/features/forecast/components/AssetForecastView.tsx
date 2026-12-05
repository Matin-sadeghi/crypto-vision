'use client';

import { ApiError } from '@crypto/common';
import { DsSkeleton } from '@crypto/ui';
import { AlertTriangle, CheckCircle2, Info, RefreshCw, XCircle } from 'lucide-react';
import Link from 'next/link';
import { useState } from 'react';

import { ROUTES } from '~/constants';

import { useForecast, useMarkets, usePredictionHistory } from '../hooks';
import type { Forecast, HorizonForecast } from '../types';
import {
  callChance,
  coinName,
  DIRECTION_VERB,
  directionColor,
  formatDate,
  formatPct,
  formatPrice,
  horizonCall,
  horizonLabel,
} from '../utils';
import { BacktestPanel } from './BacktestPanel';
import { PatternPanel } from './PatternPanel';
import { DriversChart } from './DriversChart';
import { HorizonLadder } from './HorizonLadder';
import { IndicatorPanel } from './IndicatorPanel';
import { CoinBadge } from './MarketCard';
import { PriceForecastChart } from './PriceForecastChart';
import { ChangeText, DirectionIcon, DirectionPill, PriceRange, RiskBanner, SectionCard, StatTile } from './primitives';
import { SignalCard } from './SignalCard';
import { TrackRecord } from './TrackRecord';

export const Disclaimer = () => (
  <div
    className="flex gap-3 rounded-2xl border p-4 text-xs leading-6"
    style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)' }}
  >
    <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
    <p>
      این پیش‌بینی‌ها را یک مدل آماری از روی قیمت‌های روزانه‌ی گذشته می‌سازد. قیمت ارز دیجیتال در کوتاه‌مدت عمدتاً غیرقابل
      پیش‌بینی است؛ احتمال‌ها را تمایل‌های ضعیف ببینید و بازه‌های قیمت را برای فهم میزان ریسک به کار ببرید. این یک ابزار
      آزمایشی است و توصیه‌ی مالی نیست.
    </p>
  </div>
);

export const errorMessage = (error: unknown, symbol?: string) => {
  if (error instanceof ApiError) {
    if (error.status === 404) return `${symbol ?? 'این ارز'} جزو ارزهای پشتیبانی‌شده نیست.`;
    if (error.status === 503) return 'داده‌ی بازار فعلاً در دسترس نیست. چند دقیقه‌ی دیگر دوباره تلاش کنید.';
    if (error.status === 422) return 'تاریخچه‌ی قیمت این ارز برای پیش‌بینی کافی نیست.';
    if (error.status === 401) return 'نشست شما منقضی شده است. دوباره وارد شوید.';
  }
  return 'دریافت اطلاعات انجام نشد. اتصال اینترنت را بررسی کنید و دوباره تلاش کنید.';
};

const CoinSwitcher = ({ current }: { current: string }) => {
  const { markets } = useMarkets();
  if (!markets) return null;
  return (
    <nav className="flex flex-wrap gap-1.5" aria-label="انتخاب ارز">
      {markets.assets.map((a) => {
        const active = a.symbol === current;
        return (
          <Link
            key={a.symbol}
            href={ROUTES.DASHBOARD.AI_ANALYSIS_ASSET(a.symbol)}
            aria-current={active ? 'page' : undefined}
            className="rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors"
            style={{
              backgroundColor: active ? 'var(--color-primary)' : 'var(--color-card-background)',
              color: active ? 'var(--color-text-yellow-btn)' : 'var(--color-text-secondary)',
              border: `1px solid ${active ? 'transparent' : 'var(--color-border)'}`,
            }}
          >
            {coinName(a.symbol)}
          </Link>
        );
      })}
    </nav>
  );
};

const LoadingState = () => (
  <div className="space-y-6">
    <div className="flex items-center gap-3 text-sm" style={{ color: 'var(--color-text-secondary)' }}>
      <RefreshCw className="size-4 animate-spin" aria-hidden />
      در حال آموزش مدل روی آخرین قیمت روزانه… اولین پیش‌بینی هر روز حدود ۱۵ ثانیه طول می‌کشد.
    </div>
    <DsSkeleton height={150} className="rounded-2xl" />
    <div className="grid gap-4 md:grid-cols-4">
      {Array.from({ length: 4 }).map((_, i) => (
        <DsSkeleton key={i} height={104} className="rounded-2xl" />
      ))}
    </div>
    <DsSkeleton height={460} className="rounded-2xl" />
  </div>
);

/** The prediction in one sentence, so nobody has to decode the charts to know what is being said. */
const PlainCall = ({ forecast, h }: { forecast: Forecast; h: HorizonForecast }) => {
  const name = coinName(forecast.symbol, forecast.name);
  const color = directionColor(h.direction);
  const unreliable = forecast.signal.reliability === 'No proven edge';
  return (
    <SectionCard>
      <div className="flex flex-wrap items-start gap-4">
        <div
          className="flex size-14 shrink-0 items-center justify-center rounded-2xl"
          style={{ color, backgroundColor: `color-mix(in srgb, ${color} 13%, transparent)` }}
        >
          <DirectionIcon direction={h.direction} className="size-8" />
        </div>
        <div className="min-w-0 flex-1 space-y-2 leading-8">
          <div className="text-xs font-semibold" style={{ color: 'var(--color-text-secondary)' }}>
            پیش‌بینی امروز برای {name} · {horizonLabel(h.horizon)} آینده (تا {formatDate(h.target_date, true)})
          </div>
          <p className="text-xl font-bold" style={{ color: 'var(--color-text-heading)' }}>
            مدل می‌گوید: <span style={{ color }}>{DIRECTION_VERB[h.direction]}</span>
            <span className="text-base font-semibold" style={{ color: 'var(--color-text-secondary)' }}>
              {' '}
              ({callChance(h.direction, h.prob_up)})
            </span>
          </p>
          <p className="text-sm" style={{ color: 'var(--color-text-primary)' }}>
            قیمت امروز <bdi className="font-bold">{formatPrice(forecast.base_price)}</bdi> است. محتمل‌ترین قیمت در{' '}
            {formatDate(h.target_date)}: <bdi className="font-bold">{formatPrice(h.prices.p50)}</bdi> (
            <bdi>{formatPct(h.median_return)}</bdi>). با احتمال ۸۰٪ قیمت{' '}
            <PriceRange low={h.prices.p10} high={h.prices.p90} format={formatPrice} /> خواهد بود
            {h.prices.p10 < forecast.base_price ? (
              <>
                ؛ یعنی ممکن است تا{' '}
                <bdi className="font-semibold" style={{ color: 'var(--color-danger)' }}>
                  {formatPct(Math.abs(h.prices.p10 / forecast.base_price - 1), 0, false)}
                </bdi>{' '}
                افت کند و ۱۰٪ احتمال دارد افت از این هم بیشتر باشد.
              </>
            ) : (
              '.'
            )}
          </p>
          {unreliable && (
            <p className="text-sm font-semibold" style={{ color: 'var(--color-danger)' }}>
              توجه: این مدل برای {name} در آزمون روی گذشته بهتر از شیر یا خط نبوده است؛ روی جهت این پیش‌بینی حساب نکنید.
            </p>
          )}
        </div>
      </div>
    </SectionCard>
  );
};

/** The latest scored prediction for this coin: what was said, what happened. */
const LastResult = ({ symbol }: { symbol: string }) => {
  const { history } = usePredictionHistory(symbol);
  if (!history) return null;
  const last = history.predictions
    .filter((p) => p.status === 'done' && p.correct !== null)
    .sort((a, b) => b.target_date.localeCompare(a.target_date))[0];
  const s = history.by_symbol.find((x) => x.symbol === symbol);
  return (
    <SectionCard title="آخرین پیش‌بینی که نتیجه‌اش معلوم شد">
      {last ? (
        <div className="flex items-start gap-3 text-sm leading-7" style={{ color: 'var(--color-text-primary)' }}>
          {last.correct ? (
            <CheckCircle2 className="mt-1 size-6 shrink-0" style={{ color: 'var(--color-success)' }} aria-hidden />
          ) : (
            <XCircle className="mt-1 size-6 shrink-0" style={{ color: 'var(--color-danger)' }} aria-hidden />
          )}
          <p>
            در {formatDate(last.base_date, true)} مدل گفت تا {formatDate(last.target_date)} «{DIRECTION_VERB[last.direction]}» (
            {callChance(last.direction, last.prob_up)}). قیمت از <bdi>{formatPrice(last.base_price)}</bdi> به{' '}
            <bdi>{formatPrice(last.actual_price)}</bdi> رسید (
            <ChangeText value={last.actual_change_pct === null ? null : last.actual_change_pct / 100} />
            ).{' '}
            <b style={{ color: last.correct ? 'var(--color-success)' : 'var(--color-danger)' }}>
              پیش‌بینی {last.correct ? 'درست' : 'غلط'} بود.
            </b>
          </p>
        </div>
      ) : (
        <p className="text-sm leading-7" style={{ color: 'var(--color-text-secondary)' }}>
          هنوز هیچ پیش‌بینی‌ای برای این ارز به تاریخ هدفش نرسیده است
          {s && s.pending > 0 && ` (${s.pending.toLocaleString('fa-IR')} پیش‌بینی در انتظار نتیجه)`}. نتیجه‌ها در بخش «کارنامه» پایین
          همین صفحه نمایش داده می‌شوند.
        </p>
      )}
    </SectionCard>
  );
};

export const AssetForecastView = ({ symbol }: { symbol: string }) => {
  const sym = symbol.toUpperCase();
  const { forecast, isLoading, isError, error, refetch, isFetching, isPlaceholderData } = useForecast(sym);
  const [horizon, setHorizon] = useState(7);

  const ready = forecast && !isPlaceholderData;
  const header = (
    <div className="flex flex-wrap items-center justify-between gap-4">
      <div className="flex items-center gap-3">
        <CoinBadge symbol={sym} size={44} />
        <div>
          <h1 className="text-2xl font-bold" style={{ color: 'var(--color-text-heading)' }}>
            پیش‌بینی {coinName(sym)}{' '}
            <span className="text-base font-normal" style={{ color: 'var(--color-text-muted)' }}>
              ({sym})
            </span>
          </h1>
          {ready && (
            <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
              بر اساس قیمت پایانی روز {formatDate(forecast.base_date, true)} · نسخه‌ی مدل {forecast.model_version}
            </p>
          )}
        </div>
      </div>
      <CoinSwitcher current={sym} />
    </div>
  );

  if (isError) {
    const notFound = error instanceof ApiError && error.status === 404;
    return (
      <div className="space-y-6">
        {header}
        <SectionCard>
          <div className="flex flex-col items-center gap-3 py-10 text-center">
            <AlertTriangle className="size-8" style={{ color: 'var(--color-warning)' }} aria-hidden />
            <p style={{ color: 'var(--color-text-primary)' }}>{errorMessage(error, sym)}</p>
            {!notFound && (
              <button
                type="button"
                onClick={() => void refetch()}
                className="cursor-pointer rounded-lg px-4 py-2 text-sm font-semibold"
                style={{ backgroundColor: 'var(--color-primary)', color: 'var(--color-text-yellow-btn)' }}
              >
                تلاش دوباره
              </button>
            )}
          </div>
        </SectionCard>
      </div>
    );
  }

  if (isLoading || !forecast) {
    return (
      <div className="space-y-6">
        {header}
        <RiskBanner provenEdge={null} />
        <LoadingState />
      </div>
    );
  }

  const m = forecast.market;
  const sel = forecast.horizons.find((h) => h.horizon === horizon) ?? forecast.horizons[0];

  return (
    <div
      className="space-y-6 transition-opacity"
      style={{ opacity: isPlaceholderData && isFetching ? 0.55 : 1 }}
      aria-busy={isFetching}
    >
      {header}

      <RiskBanner provenEdge={forecast.signal.reliability !== 'No proven edge'} />

      <PlainCall forecast={forecast} h={sel} />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatTile
          label="آخرین قیمت پایانی"
          value={<bdi>{formatPrice(m.price)}</bdi>}
          hint={
            <span className="flex gap-3">
              <span>
                ۲۴ ساعت <ChangeText value={m.change_1d} />
              </span>
              <span>
                ۷ روز <ChangeText value={m.change_7d} />
              </span>
            </span>
          }
        />
        <StatTile
          label={`قیمت میانه تا ${horizonLabel(sel.horizon)} دیگر`}
          value={<bdi>{formatPrice(sel.prices.p50)}</bdi>}
          accent={<DirectionPill direction={sel.direction} size="sm" label={horizonCall(sel)} />}
          hint={
            <>
              <bdi>{formatPct(sel.median_return)}</bdi> نسبت به امروز — نیمی از حالت‌ها بالاتر، نیمی پایین‌تر
            </>
          }
        />
        <StatTile
          label="بازه‌ی محتمل (۸۰٪)"
          value={
            <span className="text-lg">
              <PriceRange low={sel.prices.p10} high={sel.prices.p90} format={formatPrice} />
            </span>
          }
          hint={`تا ${formatDate(sel.target_date, true)}`}
        />
        <StatTile
          label="کف و سقف ۵۲ هفته"
          value={
            <span className="text-lg">
              <PriceRange low={m.low_52w} high={m.high_52w} format={formatPrice} />
            </span>
          }
          hint={
            <>
              نوسان ۳۰ روزه (سالانه): <bdi>{formatPct(m.volatility_30d, 0, false)}</bdi>
            </>
          }
        />
      </div>

      <SectionCard
        title="نمودار قیمت و پیش‌بینی"
        subtitle={`قیمت واقعی تا آخرین روز بسته‌شده (آبی)، سپس محدوده‌ی پیش‌بینی برای ${horizonLabel(horizon)} آینده (نارنجی). نوار پررنگ: ۵۰٪ احتمال، نوار کم‌رنگ: ۹۰٪ احتمال. خط‌چین: محتمل‌ترین مسیر.`}
      >
        <PriceForecastChart forecast={forecast} horizon={horizon} />
      </SectionCard>

      <HorizonLadder horizons={forecast.horizons} basePrice={forecast.base_price} selected={horizon} onSelect={setHorizon} />

      <LastResult symbol={sym} />

      <div className="grid gap-6 lg:grid-cols-2">
        <SignalCard forecast={forecast} />
        <DriversChart drivers={forecast.drivers} />
      </div>

      <PatternPanel patterns={forecast.patterns} symbol={sym} />

      <BacktestPanel forecast={forecast} horizon={horizon} />

      <TrackRecord symbol={sym} />

      <IndicatorPanel history={forecast.history} technicals={forecast.technicals} />

      <Disclaimer />
    </div>
  );
};

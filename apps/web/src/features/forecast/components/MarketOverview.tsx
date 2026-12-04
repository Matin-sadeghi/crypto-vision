'use client';

import { DsSkeleton } from '@crypto/ui';
import { AlertTriangle } from 'lucide-react';

import { useForecasts, useMarkets } from '../hooks';
import type { MarketSummary } from '../types';
import { formatDate, formatNumber, formatPct } from '../utils';
import { Disclaimer, errorMessage } from './AssetForecastView';
import { MarketCard } from './MarketCard';
import { RiskBanner, SectionCard, StatTile } from './primitives';
import { SignalBoard } from './SignalBoard';
import { TrackRecord } from './TrackRecord';

export const MarketOverview = () => {
  const { markets, isLoading, isError, error } = useMarkets();
  const assets = markets?.assets ?? [];
  const symbols = assets.map((a) => a.symbol);
  const forecasts = useForecasts(symbols);

  const ok = assets.filter((a): a is MarketSummary => !a.error);
  const loaded = Object.values(forecasts).flatMap((f) => (f.forecast ? [f.forecast] : []));
  const count = (d: string) => loaded.filter((f) => f.horizons.find((h) => h.horizon === 7)?.direction === d).length;
  const withEdge = loaded.filter((f) => f.signal.reliability !== 'No proven edge').length;
  const breadth = ok.length ? ok.filter((a) => (a.change_7d ?? 0) > 0).length / ok.length : null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold" style={{ color: 'var(--color-text-heading)' }}>
          پیش‌بینی بازار
        </h1>
        <p className="mt-1 text-sm leading-7" style={{ color: 'var(--color-text-secondary)' }}>
          قیمت‌های لحظه‌ای و نظر مدل هوش مصنوعی درباره‌ی مسیر هر ارز در ۱ تا ۳۰ روز آینده.
          {ok[0] && ` آخرین روز بسته‌شده: ${formatDate(ok[0].date, true)}.`}
        </p>
      </div>

      <RiskBanner provenEdge={loaded.length ? withEdge > 0 : null} />

      {isError && (
        <SectionCard>
          <div className="flex items-center gap-3 text-sm" style={{ color: 'var(--color-text-primary)' }}>
            <AlertTriangle className="size-5" style={{ color: 'var(--color-warning)' }} aria-hidden />
            {errorMessage(error)}
          </div>
        </SectionCard>
      )}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatTile label="ارزهای تحت پوشش" value={isLoading ? '—' : formatNumber(ok.length)} hint="به‌روزرسانی هر ۵ دقیقه" />
        <StatTile
          label="پیش‌بینی ۷ روزه: صعودی / نزولی"
          value={
            loaded.length ? (
              <span>
                <span style={{ color: 'var(--chart-up)' }}>{formatNumber(count('UP'))}</span>
                <span style={{ color: 'var(--color-text-muted)' }}> / </span>
                <span style={{ color: 'var(--chart-down)' }}>{formatNumber(count('DOWN'))}</span>
              </span>
            ) : (
              '—'
            )
          }
          hint={loaded.length ? `${formatNumber(count('NEUTRAL'))} ارز بدون جهت مشخص` : 'در حال بارگذاری پیش‌بینی‌ها…'}
        />
        <StatTile
          label="وضعیت بازار"
          value={breadth === null ? '—' : formatPct(breadth, 0, false)}
          hint="از ارزها در هفته‌ی گذشته مثبت بوده‌اند"
        />
        <StatTile
          label="ارزهایی که مدل برایشان برتری دارد"
          value={loaded.length ? `${formatNumber(withEdge)} از ${formatNumber(loaded.length)}` : '—'}
          hint="ارزهایی که در آزمون روی گذشته بهتر از حدس ساده بوده‌اند"
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {isLoading
          ? Array.from({ length: 8 }).map((_, i) => <DsSkeleton key={i} height={200} className="rounded-2xl" />)
          : ok.map((m) => <MarketCard key={m.symbol} market={m} forecast={forecasts[m.symbol]} />)}
      </div>

      {markets && <SignalBoard assets={ok} horizons={markets.horizons} forecasts={forecasts} />}

      <TrackRecord />

      <Disclaimer />
    </div>
  );
};

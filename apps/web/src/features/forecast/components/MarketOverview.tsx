'use client';

import { DsSkeleton } from '@crypto/ui';
import { AlertTriangle } from 'lucide-react';

import { useForecasts, useMarkets } from '../hooks';
import type { MarketSummary } from '../types';
import { formatDate, formatPct } from '../utils';
import { Disclaimer } from './AssetForecastView';
import { MarketCard } from './MarketCard';
import { SectionCard, StatTile } from './primitives';
import { SignalBoard } from './SignalBoard';
import { TrackRecord } from './TrackRecord';

export const MarketOverview = ({ showTrackRecord = true }: { showTrackRecord?: boolean }) => {
  const { markets, isLoading, isError, error } = useMarkets();
  const assets = markets?.assets ?? [];
  const symbols = assets.map((a) => a.symbol);
  const forecasts = useForecasts(symbols);

  const ok = assets.filter((a): a is MarketSummary => !a.error);
  const loaded = Object.values(forecasts).flatMap((f) => (f.forecast ? [f.forecast] : []));
  const count = (d: string) => loaded.filter((f) => f.horizons.find((h) => h.horizon === 7)?.direction === d).length;
  const breadth = ok.length ? ok.filter((a) => (a.change_7d ?? 0) > 0).length / ok.length : null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold" style={{ color: 'var(--color-text-heading)' }}>
          Market forecast
        </h1>
        <p className="mt-1 text-sm" style={{ color: 'var(--color-text-secondary)' }}>
          Live prices, and where the AI model thinks each coin is heading over the next 1 to 30 days.
          {ok[0] && ` Daily candles up to ${formatDate(ok[0].date, true)}.`}
        </p>
      </div>

      {isError && (
        <SectionCard>
          <div className="flex items-center gap-3 text-sm" style={{ color: 'var(--color-text-primary)' }}>
            <AlertTriangle className="size-5" style={{ color: 'var(--color-warning)' }} aria-hidden />
            {error?.message ?? 'Could not load market data.'}
          </div>
        </SectionCard>
      )}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatTile label="Coins tracked" value={isLoading ? '—' : ok.length} hint="Updated every 5 minutes" />
        <StatTile
          label="7-day calls: up / down"
          value={
            loaded.length ? (
              <span>
                <span style={{ color: 'var(--chart-up)' }}>{count('UP')}</span>
                <span style={{ color: 'var(--color-text-muted)' }}> / </span>
                <span style={{ color: 'var(--chart-down)' }}>{count('DOWN')}</span>
              </span>
            ) : (
              '—'
            )
          }
          hint={loaded.length ? `${count('NEUTRAL')} with no clear edge` : 'Forecasts loading…'}
        />
        <StatTile
          label="Market breadth"
          value={breadth === null ? '—' : formatPct(breadth, 0, false)}
          hint="of coins are up over the past week"
        />
        <StatTile
          label="Model edge"
          value={
            loaded.length
              ? `${loaded.filter((f) => f.signal.reliability !== 'No proven edge').length} / ${loaded.length}`
              : '—'
          }
          hint="coins where the backtest beat the baseline"
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {isLoading
          ? Array.from({ length: 8 }).map((_, i) => <DsSkeleton key={i} height={190} className="rounded-2xl" />)
          : ok.map((m) => <MarketCard key={m.symbol} market={m} forecast={forecasts[m.symbol]} />)}
      </div>

      {markets && <SignalBoard assets={ok} horizons={markets.horizons} forecasts={forecasts} />}

      {showTrackRecord && <TrackRecord limit={15} />}

      <Disclaimer />
    </div>
  );
};

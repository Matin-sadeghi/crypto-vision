'use client';

import { DsSkeleton } from '@crypto/ui';
import { ApiError } from '@crypto/common';
import { AlertTriangle, Info, RefreshCw } from 'lucide-react';
import Link from 'next/link';

import { ROUTES } from '~/constants';
import { useState } from 'react';

import { useForecast, useMarkets } from '../hooks';
import { formatDate, formatPct, formatPrice, horizonLabel } from '../utils';
import { BacktestPanel } from './BacktestPanel';
import { DriversChart } from './DriversChart';
import { HorizonLadder } from './HorizonLadder';
import { IndicatorPanel } from './IndicatorPanel';
import { CoinBadge } from './MarketCard';
import { PriceForecastChart } from './PriceForecastChart';
import { ChangeText, DirectionPill, SectionCard, StatTile } from './primitives';
import { SignalCard } from './SignalCard';
import { TrackRecord } from './TrackRecord';

export const Disclaimer = () => (
  <div
    className="flex gap-3 rounded-2xl border p-4 text-xs leading-relaxed"
    style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)' }}
  >
    <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
    <p>
      Forecasts come from a statistical model trained on past daily prices. Crypto prices are mostly unpredictable day
      to day, so read the probabilities as mild tilts and the ranges as the more useful output. This is an experiment,
      not financial advice.
    </p>
  </div>
);

const CoinSwitcher = ({ current }: { current: string }) => {
  const { markets } = useMarkets();
  if (!markets) return null;
  return (
    <nav className="flex flex-wrap gap-1.5" aria-label="Switch coin">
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
            {a.symbol}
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
      Training the models on the latest daily candle. The first forecast of the day takes about 15 seconds.
    </div>
    <div className="grid gap-4 md:grid-cols-4">
      {Array.from({ length: 4 }).map((_, i) => (
        <DsSkeleton key={i} height={104} className="rounded-2xl" />
      ))}
    </div>
    <DsSkeleton height={460} className="rounded-2xl" />
    <div className="grid gap-3 md:grid-cols-5">
      {Array.from({ length: 5 }).map((_, i) => (
        <DsSkeleton key={i} height={170} className="rounded-2xl" />
      ))}
    </div>
  </div>
);

export const AssetForecastView = ({ symbol }: { symbol: string }) => {
  const sym = symbol.toUpperCase();
  const { forecast, isLoading, isError, error, refetch, isFetching, isPlaceholderData } = useForecast(sym);
  const [horizon, setHorizon] = useState(7);

  const header = (
    <div className="flex flex-wrap items-center justify-between gap-4">
      <div className="flex items-center gap-3">
        <CoinBadge symbol={sym} size={44} />
        <div>
          <h1 className="text-2xl font-semibold" style={{ color: 'var(--color-text-heading)' }}>
            {forecast && !isPlaceholderData ? forecast.name : sym}{' '}
            <span className="text-base font-normal" style={{ color: 'var(--color-text-muted)' }}>
              AI forecast
            </span>
          </h1>
          {forecast && !isPlaceholderData && (
            <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
              Based on the daily close of {formatDate(forecast.base_date, true)} · model v{forecast.model_version}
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
            <p style={{ color: 'var(--color-text-primary)' }}>
              {notFound ? `${sym} is not one of the supported coins.` : (error?.message ?? 'Could not load the forecast.')}
            </p>
            {!notFound && (
              <button
                type="button"
                onClick={() => void refetch()}
                className="cursor-pointer rounded-lg px-4 py-2 text-sm font-semibold"
                style={{ backgroundColor: 'var(--color-primary)', color: 'var(--color-text-yellow-btn)' }}
              >
                Try again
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

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatTile
          label="Last close"
          value={formatPrice(m.price)}
          hint={
            <span className="flex gap-3">
              <span>
                24h <ChangeText value={m.change_1d} />
              </span>
              <span>
                7d <ChangeText value={m.change_7d} />
              </span>
            </span>
          }
        />
        <StatTile
          label={`Forecast in ${horizonLabel(sel.horizon)}`}
          value={formatPrice(sel.prices.p50)}
          accent={<DirectionPill direction={sel.direction} size="sm" label={sel.direction === 'NEUTRAL' ? 'Neutral' : undefined} />}
          hint={`median, ${formatPct(sel.median_return)} from today`}
        />
        <StatTile
          label="Likely range (80%)"
          value={
            <span className="text-xl">
              {formatPrice(sel.prices.p10)} – {formatPrice(sel.prices.p90)}
            </span>
          }
          hint={`by ${formatDate(sel.target_date, true)}`}
        />
        <StatTile
          label="52-week range"
          value={
            <span className="text-xl">
              {formatPrice(m.low_52w)} – {formatPrice(m.high_52w)}
            </span>
          }
          hint={`30d volatility ${formatPct(m.volatility_30d, 0, false)} annualised`}
        />
      </div>

      <SectionCard
        title="Price and forecast"
        subtitle={`History up to the last daily close, then the forecast cone for the next ${horizonLabel(horizon)}. Darker band: 50% likely, lighter: 90%.`}
      >
        <PriceForecastChart forecast={forecast} horizon={horizon} />
      </SectionCard>

      <HorizonLadder horizons={forecast.horizons} basePrice={forecast.base_price} selected={horizon} onSelect={setHorizon} />

      <div className="grid gap-6 lg:grid-cols-2">
        <SignalCard forecast={forecast} />
        <DriversChart drivers={forecast.drivers} />
      </div>

      <IndicatorPanel history={forecast.history} technicals={forecast.technicals} />

      <BacktestPanel forecast={forecast} horizon={horizon} />

      <TrackRecord symbol={sym} />

      <Disclaimer />
    </div>
  );
};

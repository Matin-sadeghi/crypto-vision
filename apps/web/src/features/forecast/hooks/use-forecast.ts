'use client';

import { keepPreviousData, useQueries, useQuery } from '@tanstack/react-query';

import { forecastApi, marketsApi, predictionHistoryApi } from '../api';
import type { Forecast } from '../types';
import { forecastKeys } from './forecast.query-name';

const FIVE_MINUTES = 5 * 60 * 1000;

export const useMarkets = () => {
  const query = useQuery({
    queryKey: forecastKeys.markets(),
    queryFn: marketsApi,
    staleTime: FIVE_MINUTES,
    refetchInterval: FIVE_MINUTES,
  });
  return { ...query, markets: query.data?.data };
};

const forecastQuery = (symbol: string) => ({
  queryKey: forecastKeys.asset(symbol),
  queryFn: () => forecastApi(symbol),
  // A forecast only changes once a day, when a new daily candle closes.
  staleTime: 30 * 60 * 1000,
  retry: 1,
});

export const useForecast = (symbol: string) => {
  const query = useQuery({ ...forecastQuery(symbol), placeholderData: keepPreviousData });
  return { ...query, forecast: query.data?.data };
};

export type ForecastState = { forecast?: Forecast; isLoading: boolean; isError: boolean };

export const useForecasts = (symbols: string[]): Record<string, ForecastState> =>
  useQueries({
    queries: symbols.map((s) => forecastQuery(s)),
    combine: (results) =>
      Object.fromEntries(
        symbols.map((s, i) => [
          s,
          {
            forecast: results[i].data?.data,
            isLoading: results[i].isLoading,
            isError: results[i].isError,
          },
        ]),
      ),
  });

export const usePredictionHistory = (symbol?: string) => {
  const query = useQuery({
    queryKey: forecastKeys.history(symbol),
    queryFn: () => predictionHistoryApi(symbol),
    staleTime: FIVE_MINUTES,
  });
  return { ...query, history: query.data?.data };
};

import { API_ENDPOINTS } from '@crypto/frontend-core';

import { api } from '~/api';

import type { Forecast, MarketsResponse, PredictionHistory } from '../types';

export const marketsApi = () => api.get<MarketsResponse>(API_ENDPOINTS.forecast.markets);

export const forecastApi = (symbol: string) =>
  api.get<Forecast>(API_ENDPOINTS.forecast.asset(symbol));

export const predictionHistoryApi = (symbol?: string) =>
  api.get<PredictionHistory>(
    symbol
      ? `${API_ENDPOINTS.forecast.predictions}?symbol=${encodeURIComponent(symbol)}`
      : API_ENDPOINTS.forecast.predictions,
  );

import { API_ENDPOINTS } from '@crypto/frontend-core';

import { api } from '~/api';

import type { MlAsset, MlCoverage, MlOverview, MlPerformance } from '../types';

export const mlOverviewApi = () => api.get<MlOverview>(API_ENDPOINTS.ml.overview);
export const mlAssetApi = (symbol: string) => api.get<MlAsset>(API_ENDPOINTS.ml.asset(symbol));
export const mlPerformanceApi = () => api.get<MlPerformance>(API_ENDPOINTS.ml.performance);
export const mlCoverageApi = () => api.get<MlCoverage>(API_ENDPOINTS.ml.coverage);

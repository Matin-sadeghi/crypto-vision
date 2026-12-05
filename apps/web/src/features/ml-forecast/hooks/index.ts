'use client';

import { keepPreviousData, useQuery } from '@tanstack/react-query';

import { mlAssetApi, mlCoverageApi, mlOverviewApi, mlPerformanceApi } from '../api';

const keys = {
  all: ['ml'] as const,
  overview: () => [...keys.all, 'overview'] as const,
  asset: (s: string) => [...keys.all, 'asset', s] as const,
  performance: () => [...keys.all, 'performance'] as const,
  coverage: () => [...keys.all, 'coverage'] as const,
};
const TEN_MINUTES = 10 * 60 * 1000;

export const useMlOverview = () => {
  const q = useQuery({ queryKey: keys.overview(), queryFn: mlOverviewApi, staleTime: TEN_MINUTES, retry: 1 });
  return { ...q, overview: q.data?.data };
};

export const useMlAsset = (symbol: string) => {
  const q = useQuery({
    queryKey: keys.asset(symbol),
    queryFn: () => mlAssetApi(symbol),
    staleTime: TEN_MINUTES,
    retry: 1,
    placeholderData: keepPreviousData,
  });
  return { ...q, asset: q.data?.data };
};

export const useMlPerformance = () => {
  const q = useQuery({ queryKey: keys.performance(), queryFn: mlPerformanceApi, staleTime: TEN_MINUTES, retry: 1 });
  return { ...q, performance: q.data?.data };
};

export const useMlCoverage = () => {
  const q = useQuery({ queryKey: keys.coverage(), queryFn: mlCoverageApi, staleTime: 5 * 60 * 1000, retry: 1 });
  return { ...q, coverage: q.data?.data };
};

export const forecastKeys = {
  all: ['forecast'] as const,
  markets: () => [...forecastKeys.all, 'markets'] as const,
  asset: (symbol: string) => [...forecastKeys.all, 'asset', symbol] as const,
  history: (symbol?: string) => [...forecastKeys.all, 'history', symbol ?? 'all'] as const,
};

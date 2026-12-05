export const API_ENDPOINTS = {
  auth: {
    login: '/auth/login/',
    me: '/auth/me/',
    refresh: '/auth/refresh/',
    logout: '/auth/logout/',
    register: '/auth/register/',
  },
  forecast: {
    markets: '/forecast/markets/',
    assets: '/forecast/assets/',
    asset: (symbol: string) => `/forecast/assets/${encodeURIComponent(symbol)}/`,
    predictions: '/forecast/predictions/',
  },
  ml: {
    overview: '/forecast/ml/overview/',
    asset: (symbol: string) => `/forecast/ml/assets/${encodeURIComponent(symbol)}/`,
    performance: '/forecast/ml/performance/',
    coverage: '/forecast/ml/coverage/',
  },
} as const;

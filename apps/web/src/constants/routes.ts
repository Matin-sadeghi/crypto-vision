/**
 * Absolute app paths for navigation and redirects.
 * Keep in sync with `app/routes.ts`.
 */
export const ROUTES = {
  DASHBOARD: {
    OVERVIEW: '/dashboard',
    MARKETS: '/mrkets',
    MY_WATCHLIST: '/wtach-list',
    AI_ANALYSIS: '/ai-analysis',
    AI_ANALYSIS_ASSET: (symbol: string) => `/ai-analysis/${symbol}`,
    ML_ANALYSIS: '/ml-analysis',
    ML_ANALYSIS_ASSET: (symbol: string) => `/ml-analysis/${symbol}`,
    ML_PERFORMANCE: '/ml-performance',
    ML_DATA: '/ml-data',
    NEWS_EVENTS: '/news-events',
    PROFOLIO_TRACKER: '/profolio-tracker',
    PRICE_ALERTS: '/price-alerts',
  },
  SIGNUP: '/login',
} as const;

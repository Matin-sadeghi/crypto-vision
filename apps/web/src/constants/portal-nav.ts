import type { DsNavSectionConfig } from '@crypto/ui';
import { Activity, BrainCircuit, ChartLine, Database, FileText, Gauge, HomeIcon, IdCard, UsersRound } from 'lucide-react';
import { ROUTES } from './routes';

export const NAV_SECTIONS: DsNavSectionConfig[] = [
  {
    title: 'فضای کار',
    items: [
      { name: 'نمای کلی', href: ROUTES.DASHBOARD.OVERVIEW, icon: HomeIcon },
      { name: 'بازارها', href: ROUTES.DASHBOARD.MARKETS, icon: ChartLine },
      { name: 'دیده‌بان من', href: ROUTES.DASHBOARD.MY_WATCHLIST, icon: FileText },
      { name: 'تحلیل هوش مصنوعی', href: ROUTES.DASHBOARD.AI_ANALYSIS, icon: BrainCircuit },
      { name: 'پیش‌بینی ۷ روزه (ML)', href: ROUTES.DASHBOARD.ML_ANALYSIS, icon: Activity },
      { name: 'عملکرد واقعی مدل', href: ROUTES.DASHBOARD.ML_PERFORMANCE, icon: Gauge },
      { name: 'منابع و کیفیت داده', href: ROUTES.DASHBOARD.ML_DATA, icon: Database },
      { name: 'اخبار و رویدادها', href: ROUTES.DASHBOARD.NEWS_EVENTS, icon: FileText },
    ],
  },
  {
    title: 'ابزارها',
    items: [
      { name: 'پرتفوی', href: ROUTES.DASHBOARD.PROFOLIO_TRACKER, icon: UsersRound },
      { name: 'هشدار قیمت', href: ROUTES.DASHBOARD.PRICE_ALERTS, icon: IdCard },
    ],
  },
];

export type UserNavItem = { name: string; href: string } | { name: string; action: 'logout' };

export const USER_NAVIGATION: UserNavItem[] = [
  { name: 'پروفایل من', href: ROUTES.DASHBOARD.OVERVIEW },
  { name: 'خروج', action: 'logout' },
];

export const NOTIFICATION_COUNT = 5;

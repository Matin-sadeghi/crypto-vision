'use client';

import {
  DsAppLayoutNotifications,
  DsAppLayoutSearchBar,
  DsAppLayoutToolbar,
  DsTypography,
} from '@crypto/ui';

import { NOTIFICATION_COUNT } from '~/constants/portal-nav';
import { ConsoleUserMenu } from './ConsoleUserMenu';
import { DsCustomButton } from '@crypto/ui';
import { useThemeStore } from '@crypto/frontend-core';
import { Moon, Sun } from 'lucide-react';
import { usePathname } from 'next/navigation';
export const LeftPart = () => {
  const pathname = usePathname();
  const title = pathname.startsWith('/ai-analysis') ? 'تحلیل هوش مصنوعی' : 'نمای کلی';
  return (
    <DsTypography as={'span'} variant="helperText">
      فضای کار /{' '}
      <DsTypography as={'span'} variant="body">
        {title}
      </DsTypography>
    </DsTypography>
  );
};

export const ConsoleToolbar = () => {
  const { toggleTheme, theme } = useThemeStore();
  return (
    <DsAppLayoutToolbar leftSection={<LeftPart />}>
      <DsAppLayoutSearchBar placeholder="جستجو…" onSubmit={(query) => console.log({ search: query })} />
      <DsAppLayoutNotifications count={NOTIFICATION_COUNT} />
      <DsCustomButton
        size="sm"
        variant="ghost"
        onClick={toggleTheme}
        aria-label={theme === 'dark' ? 'حالت روشن' : 'حالت تیره'}
      >
        {theme === 'dark' ? <Moon /> : <Sun />}
      </DsCustomButton>
      <ConsoleUserMenu />
    </DsAppLayoutToolbar>
  );
};

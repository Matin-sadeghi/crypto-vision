import type { Metadata } from 'next';
import { Geist_Mono, Vazirmatn } from 'next/font/google';

import { AppProviders } from '~/providers/app-providers';

import './globals.css';

const vazirmatn = Vazirmatn({
  variable: '--font-vazirmatn',
  subsets: ['arabic', 'latin'],
});

const geistMono = Geist_Mono({
  variable: '--font-geist-mono',
  subsets: ['latin'],
});

export const metadata: Metadata = {
  title: 'کریپتو ویژن',
  description: 'قیمت لحظه‌ای و پیش‌بینی هوش مصنوعی برای ارزهای دیجیتال',
};

const themeInitScript = `try{var t=JSON.parse(localStorage.getItem('theme-storage-v1')||'{}').state;if(t&&t.theme==='dark')document.documentElement.classList.add('dark')}catch(e){}`;

export default function RootLayout({ children }: LayoutProps<'/'>) {
  return (
    <html
      lang="fa"
      dir="rtl"
      className={`${vazirmatn.variable} ${geistMono.variable}`}
      suppressHydrationWarning
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeInitScript }} />
      </head>
      <body suppressHydrationWarning>
        <AppProviders>{children}</AppProviders>
      </body>
    </html>
  );
}

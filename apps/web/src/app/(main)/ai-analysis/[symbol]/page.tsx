import { Suspense } from 'react';

import { AssetForecastView } from '~/features/forecast';

const SUPPORTED = ['BTC', 'ETH', 'BNB', 'SOL', 'XRP', 'ADA', 'DOGE', 'AVAX'];

export function generateStaticParams() {
  return SUPPORTED.map((symbol) => ({ symbol }));
}

async function ForecastForParams({ params }: { params: Promise<{ symbol: string }> }) {
  const { symbol } = await params;
  return <AssetForecastView symbol={symbol} />;
}

export default function AssetForecastPage({ params }: { params: Promise<{ symbol: string }> }) {
  return (
    <Suspense fallback={null}>
      <ForecastForParams params={params} />
    </Suspense>
  );
}

import { Suspense } from 'react';

import { MlAssetView } from '~/features/ml-forecast';

const SUPPORTED = ['BTC', 'ETH', 'BNB', 'SOL', 'XRP', 'ADA', 'DOGE', 'AVAX'];

export function generateStaticParams() {
  return SUPPORTED.map((symbol) => ({ symbol }));
}

async function ForParams({ params }: { params: Promise<{ symbol: string }> }) {
  const { symbol } = await params;
  return <MlAssetView symbol={symbol.toUpperCase()} />;
}

export default function MlAssetPage({ params }: { params: Promise<{ symbol: string }> }) {
  return (
    <Suspense fallback={null}>
      <ForParams params={params} />
    </Suspense>
  );
}

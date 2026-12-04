'use client';

import { DsSkeleton } from '@crypto/ui';
import { Check, Clock, X } from 'lucide-react';
import { useState } from 'react';

import { usePredictionHistory } from '../hooks';
import type { SavedPrediction } from '../types';
import { formatDate, formatPct, formatPrice, formatProb, horizonLabel } from '../utils';
import { DirectionPill, Pill, SectionCard, Segmented } from './primitives';

const Outcome = ({ p }: { p: SavedPrediction }) => {
  if (p.status === 'pending')
    return (
      <span className="inline-flex items-center gap-1 text-xs" style={{ color: 'var(--color-text-muted)' }}>
        <Clock className="size-3.5" aria-hidden /> Waiting
      </span>
    );
  if (p.correct === null)
    return (
      <span className="text-xs" style={{ color: 'var(--color-text-muted)' }}>
        No call made
      </span>
    );
  return p.correct ? (
    <span className="inline-flex items-center gap-1 text-xs font-semibold" style={{ color: 'var(--color-success)' }}>
      <Check className="size-3.5" aria-hidden /> Correct
    </span>
  ) : (
    <span className="inline-flex items-center gap-1 text-xs font-semibold" style={{ color: 'var(--color-danger)' }}>
      <X className="size-3.5" aria-hidden /> Wrong
    </span>
  );
};

export const TrackRecord = ({ symbol, limit = 25 }: { symbol?: string; limit?: number }) => {
  const { history, isLoading } = usePredictionHistory(symbol);
  const [filter, setFilter] = useState<'all' | 'done' | 'pending'>('all');

  const rows = (history?.predictions ?? []).filter((p) => filter === 'all' || p.status === filter).slice(0, limit);
  const s = history?.summary;

  return (
    <SectionCard
      title="Live track record"
      subtitle="Every forecast is saved and scored automatically once its target date closes."
      actions={
        <Segmented
          ariaLabel="Filter predictions"
          value={filter}
          onChange={setFilter}
          options={[
            { value: 'all', label: 'All' },
            { value: 'done', label: 'Scored' },
            { value: 'pending', label: 'Pending' },
          ]}
        />
      }
    >
      {s && (
        <div className="mb-4 flex flex-wrap gap-2">
          <Pill tone="info">{s.total} saved</Pill>
          <Pill>{s.pending} pending</Pill>
          <Pill tone={s.accuracy !== null && s.accuracy >= 0.5 ? 'success' : 'neutral'}>
            {s.accuracy === null ? 'No scored calls yet' : `${formatPct(s.accuracy, 0, false)} correct (${s.correct}/${s.directional})`}
          </Pill>
          {s.band_coverage !== null && <Pill>{formatPct(s.band_coverage, 0, false)} inside 80% range</Pill>}
        </div>
      )}
      {isLoading ? (
        <div className="space-y-2">
          {Array.from({ length: 5 }).map((_, i) => (
            <DsSkeleton key={i} height={28} />
          ))}
        </div>
      ) : rows.length === 0 ? (
        <p className="py-6 text-center text-sm" style={{ color: 'var(--color-text-muted)' }}>
          No predictions here yet.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="tabular w-full text-sm">
            <thead>
              <tr className="text-left text-xs" style={{ color: 'var(--color-text-secondary)' }}>
                {!symbol && <th className="py-2 pr-3 font-medium">Coin</th>}
                <th className="py-2 pr-3 font-medium">Made on</th>
                <th className="py-2 pr-3 font-medium">Horizon</th>
                <th className="py-2 pr-3 font-medium">Call</th>
                <th className="py-2 pr-3 font-medium">Chance up</th>
                <th className="py-2 pr-3 font-medium">Price then</th>
                <th className="py-2 pr-3 font-medium">Target date</th>
                <th className="py-2 pr-3 font-medium">Actual move</th>
                <th className="py-2 font-medium">Result</th>
              </tr>
            </thead>
            <tbody style={{ color: 'var(--color-text-primary)' }}>
              {rows.map((p) => (
                <tr key={p.id} className="border-t" style={{ borderColor: 'var(--color-border)' }}>
                  {!symbol && <td className="py-2 pr-3 font-semibold">{p.symbol}</td>}
                  <td className="py-2 pr-3">{formatDate(p.base_date)}</td>
                  <td className="py-2 pr-3">
                    {horizonLabel(p.horizon)}
                    {p.model_version !== '2.0' && (
                      <span className="ml-1 text-[11px]" style={{ color: 'var(--color-text-muted)' }}>
                        v{p.model_version}
                      </span>
                    )}
                  </td>
                  <td className="py-2 pr-3">
                    <DirectionPill direction={p.direction} size="sm" label={p.direction === 'NEUTRAL' ? 'Neutral' : undefined} />
                  </td>
                  <td className="py-2 pr-3">{formatProb(p.prob_up)}</td>
                  <td className="py-2 pr-3">{formatPrice(p.base_price)}</td>
                  <td className="py-2 pr-3">{formatDate(p.target_date)}</td>
                  <td className="py-2 pr-3">
                    {p.actual_change_pct === null ? '—' : formatPct(p.actual_change_pct / 100, 2)}
                  </td>
                  <td className="py-2">
                    <Outcome p={p} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </SectionCard>
  );
};

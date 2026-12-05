'use client';

import { DsSkeleton } from '@crypto/ui';

import { errorMessage } from '~/features/forecast/components/AssetForecastView';
import { Pill, SectionCard } from '~/features/forecast/components/primitives';

import { useMlCoverage } from '../hooks';
import { formatDateTime, GROUP_LABEL, num, pct, STATE_LABEL, STATE_TONE } from '../utils';

export const MlDataView = () => {
  const { coverage, isLoading, isError, error } = useMlCoverage();
  if (isLoading) return <DsSkeleton className="h-[80vh] w-full rounded-2xl" />;
  if (isError || !coverage)
    return (
      <SectionCard title="خطا">
        <p className="text-sm">{errorMessage(error)}</p>
      </SectionCard>
    );
  return (
    <div className="space-y-5" dir="rtl">
      <h1 className="text-xl font-bold" style={{ color: 'var(--color-text-heading)' }}>
        منابع داده، پوشش و رویدادهای سیستم
      </h1>
      <SectionCard
        title="پوشش گروه‌های ویژگی"
        subtitle="سهم مقادیر موجود در کل تاریخچه و در ۳۰ روز اخیر. داده‌ی ناموجود هرگز ساختگی پر نمی‌شود."
      >
        <table className="w-full text-sm">
          <thead>
            <tr className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
              <th className="p-1.5 text-start">گروه</th>
              <th className="p-1.5 text-start">محتوا</th>
              <th className="p-1.5">منبع</th>
              <th className="p-1.5">ویژگی‌ها</th>
              <th className="p-1.5">پوشش کل</th>
              <th className="p-1.5">پوشش ۳۰ روز اخیر</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(coverage.groups).map(([g, c]) => (
              <tr key={g} className="border-t text-center" style={{ borderColor: 'var(--color-border)' }}>
                <td className="p-1.5 text-start font-semibold">{GROUP_LABEL[g] ?? g}</td>
                <td className="p-1.5 text-start text-xs" dir="ltr">{c.description}</td>
                <td className="p-1.5 text-xs" dir="ltr">{c.source}</td>
                <td className="tabular p-1.5">{num(c.features, 0)}</td>
                <td className="tabular p-1.5">{pct(c.overall)}</td>
                <td className="tabular p-1.5">{pct(c.recent)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </SectionCard>
      <SectionCard title="همه‌ی سری‌های داده" subtitle={`داده‌ی روزانه تا ${coverage.data_end}`}>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr style={{ color: 'var(--color-text-secondary)' }}>
                <th className="p-1.5 text-start">سری</th>
                <th className="p-1.5">منبع</th>
                <th className="p-1.5">وضعیت</th>
                <th className="p-1.5">ردیف</th>
                <th className="p-1.5">از</th>
                <th className="p-1.5">تا</th>
                <th className="p-1.5">عمر (ساعت)</th>
                <th className="p-1.5 text-start">توضیح / خطا</th>
              </tr>
            </thead>
            <tbody>
              {coverage.series.map((s) => (
                <tr key={s.series} className="border-t text-center" style={{ borderColor: 'var(--color-border)' }}>
                  <td className="p-1.5 text-start" dir="ltr">{s.series}</td>
                  <td className="p-1.5" dir="ltr">{(s.sources?.length ? s.sources : [s.source]).join(', ')}</td>
                  <td className="p-1.5"><Pill tone={STATE_TONE[s.state]}>{STATE_LABEL[s.state]}</Pill></td>
                  <td className="tabular p-1.5">{num(s.rows, 0)}</td>
                  <td className="p-1.5" dir="ltr">{s.first?.slice(0, 10) ?? '—'}</td>
                  <td className="p-1.5" dir="ltr">{s.last?.slice(0, 16).replace('T', ' ') ?? '—'}</td>
                  <td className="tabular p-1.5">{num(s.age_hours, 0)}</td>
                  <td className="p-1.5 text-start" dir="ltr" style={{ color: s.error ? 'var(--color-danger)' : 'var(--color-text-muted)' }}>
                    {s.error || s.note}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>
      <SectionCard title="رویدادهای پایش" subtitle="Drift، افت عملکرد، تغییر رژیم، آموزش مجدد، ارتقا یا رد مدل و خطای منابع داده">
        {coverage.events.length === 0 ? (
          <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>رویدادی ثبت نشده است.</p>
        ) : (
          <ul className="space-y-2 text-sm">
            {coverage.events.map((e, i) => (
              <li key={i} className="flex flex-wrap gap-2">
                <Pill tone={e.severity === 'critical' ? 'danger' : e.severity === 'warning' ? 'warning' : 'info'}>{e.kind}</Pill>
                <span className="text-xs" style={{ color: 'var(--color-text-muted)' }}>{formatDateTime(e.created_at)}</span>
                <span dir="ltr">{e.message}</span>
              </li>
            ))}
          </ul>
        )}
      </SectionCard>
    </div>
  );
};

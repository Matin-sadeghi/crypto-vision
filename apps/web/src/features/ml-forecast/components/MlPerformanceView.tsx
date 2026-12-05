'use client';

import { DsSkeleton } from '@crypto/ui';
import { useState } from 'react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from 'recharts';

import { errorMessage } from '~/features/forecast/components/AssetForecastView';
import { Pill, SectionCard, Segmented, StatTile } from '~/features/forecast/components/primitives';
import { formatDate, formatPct } from '~/features/forecast/utils';

import { useMlPerformance } from '../hooks';
import type { BacktestSection, MlClass, MlPerformance } from '../types';
import { BASELINE_LABEL, CLASS_COLOR, CLASS_LABEL, GROUP_LABEL, MODEL_LABEL, num, pct, REGIME_LABEL } from '../utils';

const WINDOWS = ['7', '30', '90', '180'];
const tone = (v: number | null | undefined) => (v == null ? undefined : v > 0 ? 'var(--chart-up)' : v < 0 ? 'var(--chart-down)' : undefined);

/* ---------------------------------------------------------------- live */
const Live = ({ perf }: { perf: MlPerformance }) => {
  const [w, setW] = useState('30');
  const win = perf.live[w];
  const hs = Object.keys(win?.horizons ?? {});
  return (
    <SectionCard
      title="عملکرد واقعی (پیش‌بینی‌های ثبت‌شده و ارزیابی‌شده)"
      subtitle="فقط پیش‌بینی‌های رسمی که پیش از وقوع ذخیره شده‌اند و افق آن‌ها تمام شده است. هیچ پیش‌بینی‌ای حذف یا گزینش نمی‌شود."
      actions={
        <Segmented
          ariaLabel="بازه"
          value={w}
          onChange={setW}
          options={WINDOWS.map((x) => ({ value: x, label: `${num(Number(x), 0)} روز` }))}
        />
      }
    >
      <p className="mb-3 text-sm">
        ارزیابی‌شده: <b>{num(win?.resolved ?? 0, 0)}</b> · در انتظار نتیجه: <b>{num(win?.pending ?? 0, 0)}</b>
      </p>
      {hs.length === 0 ? (
        <p className="text-sm leading-7" style={{ color: 'var(--color-text-secondary)' }}>
          هنوز هیچ پیش‌بینی‌ای در این بازه به تاریخ هدف خود نرسیده است. عملکرد واقعی فقط با گذشت زمان قابل اندازه‌گیری است؛
          تا آن زمان به نتایج آزمون خارج از نمونه‌ی پایین صفحه مراجعه کنید.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
                <th className="p-2 text-start">افق</th>
                <th className="p-2">تعداد</th>
                <th className="p-2">دقت</th>
                <th className="p-2">دقت نرخ پایه</th>
                <th className="p-2">بهبود Log Loss</th>
                <th className="p-2">دقت جهت</th>
                <th className="p-2">پوشش سیگنال</th>
                <th className="p-2">دقت سیگنال</th>
                <th className="p-2">بازده خالص هر سیگنال</th>
                <th className="p-2">پوشش بازه‌ی ۸۰٪</th>
              </tr>
            </thead>
            <tbody>
              {hs.map((h) => {
                const r = win.horizons[h];
                return (
                  <tr key={h} className="border-t text-center" style={{ borderColor: 'var(--color-border)' }}>
                    <td className="p-2 text-start">{num(Number(h), 0)} روز</td>
                    <td className="tabular p-2">{num(r.ensemble.n, 0)}</td>
                    <td className="tabular p-2">{pct(r.ensemble.accuracy, 1)}</td>
                    <td className="tabular p-2">{pct(r.ensemble.prior_accuracy, 1)}</td>
                    <td className="tabular p-2" style={{ color: tone(r.ensemble.log_loss_skill) }}>
                      {formatPct(r.ensemble.log_loss_skill, 2)}
                    </td>
                    <td className="tabular p-2">{pct(r.ensemble.directional_accuracy, 1)}</td>
                    <td className="tabular p-2">{pct(r.signals.coverage, 1)}</td>
                    <td className="tabular p-2">{r.signals.accuracy == null ? '—' : pct(r.signals.accuracy, 1)}</td>
                    <td className="tabular p-2" style={{ color: tone(r.signals.avg_net_return) }}>
                      {r.signals.avg_net_return == null ? '—' : formatPct(r.signals.avg_net_return, 2)}
                    </td>
                    <td className="tabular p-2">{pct(r.interval_coverage, 1)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </SectionCard>
  );
};

/* ---------------------------------------------------------------- backtest */
const ModelTable = ({ sec }: { sec: BacktestSection }) => (
  <div className="overflow-x-auto">
    <table className="w-full text-xs">
      <thead>
        <tr style={{ color: 'var(--color-text-secondary)' }}>
          <th className="p-1.5 text-start">مدل / مبنا</th>
          <th className="p-1.5">دقت</th>
          <th className="p-1.5">دقت متوازن</th>
          <th className="p-1.5">F1</th>
          <th className="p-1.5">Precision</th>
          <th className="p-1.5">Recall</th>
          <th className="p-1.5">Log Loss</th>
          <th className="p-1.5">Brier</th>
          <th className="p-1.5">بهبود LL</th>
          <th className="p-1.5">p (بهتر از نرخ پایه)</th>
          <th className="p-1.5">ROC-AUC</th>
          <th className="p-1.5">دقت جهت</th>
          <th className="p-1.5">پوشش سیگنال</th>
          <th className="p-1.5">دقت سیگنال</th>
          <th className="p-1.5">Sharpe</th>
          <th className="p-1.5">بیشترین افت</th>
          <th className="p-1.5">Profit Factor</th>
          <th className="p-1.5">Win Rate</th>
        </tr>
      </thead>
      <tbody>
        {Object.entries(sec.models).map(([m, r]) => (
          <tr key={m} className="border-t text-center" style={{ borderColor: 'var(--color-border)', fontWeight: m === 'ensemble' ? 700 : 400 }}>
            <td className="p-1.5 text-start">{MODEL_LABEL[m] ?? m}</td>
            <td className="tabular p-1.5">{pct(r.accuracy, 1)}</td>
            <td className="tabular p-1.5">{pct(r.balanced_accuracy, 1)}</td>
            <td className="tabular p-1.5">{num(r.f1_macro, 3)}</td>
            <td className="tabular p-1.5">{num(r.precision_macro, 3)}</td>
            <td className="tabular p-1.5">{num(r.recall_macro, 3)}</td>
            <td className="tabular p-1.5">{num(r.log_loss, 4)}</td>
            <td className="tabular p-1.5">{num(r.brier, 4)}</td>
            <td className="tabular p-1.5" style={{ color: tone(r.log_loss_skill) }}>{formatPct(r.log_loss_skill, 2)}</td>
            <td className="tabular p-1.5">{num(r.p_value_vs_prior, 3)}</td>
            <td className="tabular p-1.5">{num(r.roc_auc_ovr, 3)}</td>
            <td className="tabular p-1.5">{pct(r.directional_accuracy, 1)}</td>
            <td className="tabular p-1.5">{pct(r.signals.coverage, 1)}</td>
            <td className="tabular p-1.5">{r.signals.directional_accuracy == null ? '—' : pct(r.signals.directional_accuracy, 1)}</td>
            <td className="tabular p-1.5" style={{ color: tone(r.trading.strategy_sharpe) }}>{num(r.trading.strategy_sharpe, 2)}</td>
            <td className="tabular p-1.5">{formatPct(r.trading.strategy_max_drawdown, 1)}</td>
            <td className="tabular p-1.5">{num(r.trading.profit_factor, 2)}</td>
            <td className="tabular p-1.5">{r.trading.win_rate == null ? '—' : pct(r.trading.win_rate, 1)}</td>
          </tr>
        ))}
        {Object.entries(sec.baselines).map(([b, r]) => {
          const x = r as Record<string, number | undefined>;
          return (
            <tr key={b} className="border-t text-center" style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)' }}>
              <td className="p-1.5 text-start">مبنا: {BASELINE_LABEL[b] ?? b}</td>
              <td className="tabular p-1.5">{x.accuracy == null ? '—' : pct(x.accuracy, 1)}</td>
              <td className="tabular p-1.5">{x.balanced_accuracy == null ? '—' : pct(x.balanced_accuracy, 1)}</td>
              <td className="tabular p-1.5">{num(x.f1_macro, 3)}</td>
              <td colSpan={4} />
              <td className="tabular p-1.5">{x.log_loss_skill == null ? '—' : formatPct(x.log_loss_skill, 2)}</td>
              <td colSpan={2} />
              <td className="tabular p-1.5">{x.directional_accuracy == null ? '—' : pct(x.directional_accuracy, 1)}</td>
              <td colSpan={2} />
              <td className="tabular p-1.5">{num(x.buy_hold_sharpe, 2)}</td>
              <td className="tabular p-1.5">{x.buy_hold_max_drawdown == null ? '' : formatPct(x.buy_hold_max_drawdown, 1)}</td>
              <td colSpan={2} />
            </tr>
          );
        })}
      </tbody>
    </table>
  </div>
);

const CalibrationChart = ({ sec }: { sec: BacktestSection }) => (
  <div dir="ltr" className="h-72">
    <ResponsiveContainer>
      <ScatterChart margin={{ left: 0, right: 10 }}>
        <CartesianGrid stroke="var(--chart-grid)" />
        <XAxis type="number" dataKey="predicted" domain={[0, 1]} name="predicted" tick={{ fontSize: 11 }} stroke="var(--chart-axis)" />
        <YAxis type="number" dataKey="observed" domain={[0, 1]} name="observed" tick={{ fontSize: 11 }} stroke="var(--chart-axis)" />
        <ZAxis type="number" dataKey="n" range={[20, 200]} />
        <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} stroke="var(--chart-axis)" strokeDasharray="4 4" />
        <Tooltip />
        <Legend />
        {(Object.keys(sec.calibration_curve) as MlClass[]).map((c) => (
          <Scatter key={c} name={`${c} (ECE ${num(sec.calibration_curve[c].ece, 3)})`} data={sec.calibration_curve[c].curve} fill={CLASS_COLOR[c]} line />
        ))}
      </ScatterChart>
    </ResponsiveContainer>
  </div>
);

const Equity = ({ sec }: { sec: BacktestSection }) => {
  if (!sec.equity) return null;
  const bh = new Map((sec.buy_hold_equity ?? []).map((p) => [p.date, p.value]));
  const data = sec.equity.map((p) => ({ date: p.date, strategy: p.value, buyhold: bh.get(p.date) ?? null }));
  return (
    <div dir="ltr" className="h-64">
      <ResponsiveContainer>
        <LineChart data={data}>
          <CartesianGrid stroke="var(--chart-grid)" vertical={false} />
          <XAxis dataKey="date" tickFormatter={(d) => formatDate(d)} minTickGap={50} tick={{ fontSize: 11 }} stroke="var(--chart-axis)" />
          <YAxis tick={{ fontSize: 11 }} stroke="var(--chart-axis)" scale="log" domain={['auto', 'auto']} />
          <Tooltip />
          <Legend />
          <Line dataKey="strategy" name="سیگنال‌های مدل (پس از هزینه)" stroke="var(--chart-1)" dot={false} isAnimationActive={false} />
          <Line dataKey="buyhold" name="خرید و نگهداری" stroke="var(--chart-4)" dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
};

const Breakdown = ({ title, data, labels }: { title: string; data: BacktestSection['by_regime']; labels?: Record<string, string> }) => (
  <div>
    <h3 className="mb-2 text-sm font-bold">{title}</h3>
    <table className="w-full text-xs">
      <thead>
        <tr style={{ color: 'var(--color-text-secondary)' }}>
          <th className="p-1.5 text-start">بخش</th>
          <th className="p-1.5">ردیف</th>
          <th className="p-1.5">دقت مدل</th>
          <th className="p-1.5">دقت نرخ پایه</th>
          <th className="p-1.5">بهبود LL</th>
          <th className="p-1.5">پوشش سیگنال</th>
          <th className="p-1.5">دقت سیگنال</th>
          <th className="p-1.5">بهترین مدل پایه (LL)</th>
        </tr>
      </thead>
      <tbody>
        {Object.entries(data).map(([k, r]) => {
          const e = r.models.ensemble;
          const best = Object.entries(r.models)
            .filter(([m]) => m !== 'ensemble')
            .sort((a, b) => b[1].log_loss_skill - a[1].log_loss_skill)[0];
          return (
            <tr key={k} className="border-t text-center" style={{ borderColor: 'var(--color-border)' }}>
              <td className="p-1.5 text-start">{labels?.[k] ?? k}</td>
              <td className="tabular p-1.5">{num(r.rows, 0)}</td>
              <td className="tabular p-1.5">{pct(e.accuracy, 1)}</td>
              <td className="tabular p-1.5">{pct(r.prior_accuracy, 1)}</td>
              <td className="tabular p-1.5" style={{ color: tone(e.log_loss_skill) }}>{formatPct(e.log_loss_skill, 2)}</td>
              <td className="tabular p-1.5">{pct(e.signal_coverage, 1)}</td>
              <td className="tabular p-1.5">{e.signal_accuracy == null ? '—' : pct(e.signal_accuracy, 1)}</td>
              <td className="p-1.5">{best ? `${MODEL_LABEL[best[0]] ?? best[0]} (${formatPct(best[1].log_loss_skill, 1)})` : '—'}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  </div>
);

const Confusion = ({ sec }: { sec: BacktestSection }) => {
  const names: MlClass[] = ['BEARISH', 'NEUTRAL', 'BULLISH'];
  return (
    <table className="text-xs">
      <thead>
        <tr>
          <th className="p-1.5">واقعی ↓ / پیش‌بینی →</th>
          {names.map((n) => (
            <th key={n} className="p-1.5" style={{ color: CLASS_COLOR[n] }}>{CLASS_LABEL[n]}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {sec.confusion_matrix.map((row, i) => (
          <tr key={names[i]}>
            <th className="p-1.5" style={{ color: CLASS_COLOR[names[i]] }}>{CLASS_LABEL[names[i]]}</th>
            {row.map((v, j) => (
              <td key={j} className="tabular p-1.5 text-center" style={{ backgroundColor: i === j ? 'color-mix(in srgb, var(--chart-up) 12%, transparent)' : undefined }}>
                {num(v, 0)}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
};

const Backtest = ({ perf }: { perf: MlPerformance }) => {
  const hs = Object.keys(perf.backtest ?? {});
  const [h, setH] = useState(hs.includes('7') ? '7' : hs[0]);
  const [set, setSet] = useState<'holdout' | 'development'>('holdout');
  if (!perf.backtest || !h) return null;
  const bh = perf.backtest[h];
  const sec = bh[set] ?? bh.development;
  if (!sec) return null;
  return (
    <SectionCard
      title="آزمون خارج از نمونه (Walk-Forward با Purging و Embargo)"
      subtitle={`دوره‌ی Walk-Forward: ${bh.scored_period?.map((d) => formatDate(d, true)).join(' تا ')} · Holdout دست‌نخورده از ${formatDate(bh.holdout_start, true)} · هزینه‌ی هر معامله‌ی رفت‌وبرگشت ۰٫۳٪ (کارمزد + لغزش)`}
      actions={
        <div className="flex flex-wrap gap-2">
          <Segmented ariaLabel="افق" value={h} onChange={setH} options={hs.map((x) => ({ value: x, label: `${num(Number(x), 0)} روز` }))} />
          <Segmented
            ariaLabel="مجموعه"
            value={set}
            onChange={setSet}
            options={[
              { value: 'holdout', label: 'Holdout نهایی' },
              { value: 'development', label: 'Walk-Forward' },
            ]}
          />
        </div>
      }
    >
      <div className="space-y-6">
        <ModelTable sec={sec} />
        <div className="grid gap-6 lg:grid-cols-2">
          <div>
            <h3 className="mb-2 text-sm font-bold">منحنی کالیبراسیون (احتمال پیش‌بینی‌شده در برابر فراوانی واقعی)</h3>
            <CalibrationChart sec={sec} />
          </div>
          <div>
            <h3 className="mb-2 text-sm font-bold">ارزش پرتفوی سیگنال‌ها در برابر خرید و نگهداری</h3>
            <Equity sec={sec} />
            <div className="mt-3 flex flex-wrap gap-4">
              <div>
                <h3 className="mb-1 text-sm font-bold">ماتریس درهم‌ریختگی</h3>
                <Confusion sec={sec} />
              </div>
              {sec.return_forecast && (
                <div className="text-xs leading-6">
                  <h3 className="mb-1 text-sm font-bold">بازه‌ی بازده</h3>
                  پوشش واقعی بازه‌ی ۸۰٪: <b>{pct(sec.return_forecast.interval_coverage, 1)}</b>
                  <br />
                  خطای بازده مورد انتظار: {formatPct(sec.return_forecast.expected_return_mae, 2, false)} (پیش‌بینی صفر:{' '}
                  {formatPct(sec.return_forecast.zero_forecast_mae, 2, false)})
                </div>
              )}
            </div>
          </div>
        </div>
        <div className="grid gap-6 xl:grid-cols-2">
          <Breakdown title="به تفکیک وضعیت بازار (بر اساس روند BTC در همان روز)" data={sec.by_regime} labels={REGIME_LABEL} />
          <Breakdown title="به تفکیک سال" data={sec.by_year} />
        </div>
        <Breakdown title="به تفکیک ارز" data={sec.by_asset} />
        {bh.holdout_stage2 && (
          <p className="text-xs leading-6" style={{ color: 'var(--color-text-muted)' }}>
            وزن‌های آموخته‌شده‌ی Ensemble:{' '}
            {Object.entries(bh.holdout_stage2.weights)
              .map(([m, v]) => `${MODEL_LABEL[m] ?? m} ${pct(v)}`)
              .join('، ')}
            . کالیبراسیون: {bh.holdout_stage2.calibration?.chosen} · آستانه‌ی سیگنال:{' '}
            {bh.holdout_stage2.threshold?.theta == null ? 'هیچ (سیستم سیگنال صادر نمی‌کند)' : pct(bh.holdout_stage2.threshold.theta)}
          </p>
        )}
      </div>
    </SectionCard>
  );
};

/* ---------------------------------------------------------------- ablation + versions */
const Ablation = ({ perf }: { perf: MlPerformance }) => {
  const a = perf.ablation;
  if (!a) return null;
  const rows = Object.entries(a.groups).sort((x, y) => (y[1].delta_log_loss_when_removed ?? 0) - (x[1].delta_log_loss_when_removed ?? 0));
  return (
    <SectionCard
      title="آزمایش حذف گروه‌های داده (Ablation)"
      subtitle={`افق ${num(a.horizon, 0)} روزه، فقط روی دوره‌ی توسعه. مقدار مثبت یعنی حذف آن گروه پیش‌بینی را بدتر کرده (گروه مفید است). بازه‌ها ۹۰٪ با Block Bootstrap.`}
    >
      <table className="w-full text-xs">
        <thead>
          <tr style={{ color: 'var(--color-text-secondary)' }}>
            <th className="p-1.5 text-start">گروه حذف‌شده</th>
            <th className="p-1.5">تغییر Log Loss</th>
            <th className="p-1.5">بازه‌ی ۹۰٪</th>
            <th className="p-1.5">بهبود LL بدون این گروه</th>
            <th className="p-1.5">نتیجه</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([g, r]) => (
            <tr key={g} className="border-t text-center" style={{ borderColor: 'var(--color-border)' }}>
              <td className="p-1.5 text-start">{GROUP_LABEL[g] ?? g}</td>
              <td className="tabular p-1.5">{num(r.delta_log_loss_when_removed, 5)}</td>
              <td className="tabular p-1.5" dir="ltr">[{num(r.ci90[0], 5)}, {num(r.ci90[1], 5)}]</td>
              <td className="tabular p-1.5">{formatPct(r.log_loss_skill, 2)}</td>
              <td className="p-1.5">
                <Pill tone={r.verdict === 'helps' ? 'success' : r.verdict === 'hurts' ? 'danger' : 'neutral'}>
                  {r.verdict === 'helps' ? 'مفید' : r.verdict === 'hurts' ? 'مضر' : 'اثر معنادار ندارد'}
                </Pill>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {a.redundancy.length > 0 && (
        <details className="mt-4 text-xs">
          <summary className="cursor-pointer font-semibold">ویژگی‌های تکراری (همبستگی رتبه‌ای ≥ ۰٫۹): {num(a.redundancy.length, 0)} جفت</summary>
          <ul className="mt-2 grid gap-1 sm:grid-cols-2" dir="ltr">
            {a.redundancy.slice(0, 40).map((p) => (
              <li key={`${p.a}-${p.b}`}>
                {p.a} ~ {p.b} ({p.rho.toFixed(2)})
              </li>
            ))}
          </ul>
        </details>
      )}
    </SectionCard>
  );
};

const Versions = ({ perf }: { perf: MlPerformance }) => (
  <SectionCard title="نسخه‌های مدل" subtitle="هر مدل جدید ابتدا Candidate است و فقط اگر از مدل فعلی و نرخ پایه بدتر نباشد جایگزین می‌شود.">
    <table className="w-full text-xs">
      <thead>
        <tr style={{ color: 'var(--color-text-secondary)' }}>
          <th className="p-1.5 text-start">نسخه</th>
          <th className="p-1.5">وضعیت</th>
          <th className="p-1.5">داده تا</th>
          <th className="p-1.5">دلیل تصمیم</th>
        </tr>
      </thead>
      <tbody>
        {perf.versions.map((v) => (
          <tr key={v.version} className="border-t text-center" style={{ borderColor: 'var(--color-border)' }}>
            <td className="p-1.5 text-start" dir="ltr">{v.version}</td>
            <td className="p-1.5">
              <Pill tone={v.status === 'champion' ? 'success' : v.status === 'rejected' ? 'danger' : 'neutral'}>{v.status}</Pill>
            </td>
            <td className="p-1.5">{formatDate(v.data_end, true)}</td>
            <td className="p-1.5" dir="ltr">{((v.decision?.reasons as string[]) ?? []).join('; ') || (v.decision?.promoted ? 'passed all gates' : '—')}</td>
          </tr>
        ))}
      </tbody>
    </table>
  </SectionCard>
);

export const MlPerformanceView = () => {
  const { performance, isLoading, isError, error } = useMlPerformance();
  if (isLoading) return <DsSkeleton className="h-[80vh] w-full rounded-2xl" />;
  if (isError || !performance)
    return (
      <SectionCard title="خطا">
        <p className="text-sm">{errorMessage(error)}</p>
      </SectionCard>
    );
  const p7 = performance.backtest?.['7']?.holdout?.models?.ensemble;
  const holm = performance.multiple_testing ?? {};
  const significant = Object.entries(holm).filter(([, v]) => v < 0.05);
  return (
    <div className="space-y-5" dir="rtl">
      <h1 className="text-xl font-bold" style={{ color: 'var(--color-text-heading)' }}>
        عملکرد واقعی سیستم پیش‌بینی
      </h1>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatTile label="مدل فعال" value={<span dir="ltr" className="text-base">{performance.model?.version ?? '—'}</span>} hint={performance.model ? `داده تا ${formatDate(performance.model.data_end, true)}` : 'هنوز مدلی تأیید نشده'} />
        <StatTile label="دقت ۷ روزه در Holdout" value={p7 ? pct(p7.accuracy, 1) : '—'} hint="سه کلاس؛ حدس تصادفی ≈ ۳۳٪" />
        <StatTile label="پوشش سیگنال ۷ روزه" value={p7 ? pct(p7.signals.coverage, 1) : '—'} hint={p7?.signals.directional_accuracy != null ? `دقت جهت سیگنال‌ها ${pct(p7.signals.directional_accuracy, 1)}` : 'در Holdout سیگنالی صادر نشد'} />
        <StatTile
          label="برتری معنادار پس از اصلاح آزمون‌های چندگانه"
          value={significant.length ? `${num(significant.length, 0)} مورد` : 'هیچ'}
          hint="Holm-Bonferroni روی همه‌ی ترکیب‌های مدل × افق (p < ۰٫۰۵)"
        />
      </div>
      <Live perf={performance} />
      <Backtest perf={performance} />
      <Ablation perf={performance} />
      <Versions perf={performance} />
    </div>
  );
};

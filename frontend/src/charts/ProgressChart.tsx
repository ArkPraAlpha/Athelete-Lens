import React from 'react';
import {
  CartesianGrid,
  ComposedChart,
  ErrorBar,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { AthleteProgress } from '../api/types';

export const ProgressChart: React.FC<{ progress: AthleteProgress | null }> = ({ progress }) => {
  if (!progress) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-5 text-sm text-slate-500">
        Select an athlete to view longitudinal CMJ progress.
      </div>
    );
  }

  const data = progress.series.map((pt) => ({
    date: new Date(pt.recorded_at).toLocaleDateString(),
    comparableVal: pt.comparable_to_baseline ? pt.value : null,
    nonComparableVal: !pt.comparable_to_baseline ? pt.value : null,
    uncertainty: pt.uncertainty ?? 0,
    state: pt.comparison_state,
    reasons: pt.non_comparable_reasons.join(', '),
  }));

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-2 mb-3">
        <div>
          <h3 className="text-base font-semibold text-slate-900">
            Same-Athlete Longitudinal Progress ({progress.metric_id})
          </h3>
          <p className="text-xs text-slate-500">
            Error bars show measurement uncertainty (±cm). Non-comparable captures are plotted separately and excluded from progress claims.
          </p>
        </div>
        <div className="flex gap-3 text-xs text-slate-600">
          <span>TE: <strong>{progress.typical_error_cm != null ? `${progress.typical_error_cm} cm` : 'n/a'}</strong></span>
          <span>CV: <strong>{progress.cv_percent != null ? `${progress.cv_percent}%` : 'n/a'}</strong></span>
          <span>RCI: <strong>{progress.rci_latest ?? 'n/a'}</strong></span>
        </div>
      </div>

      <div className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
            <XAxis dataKey="date" tick={{ fontSize: 12 }} />
            <YAxis unit=" cm" tick={{ fontSize: 12 }} domain={['auto', 'auto']} />
            <Tooltip
              formatter={(value: unknown, name: string) => [
                value != null ? `${value} cm` : 'withheld',
                name === 'comparableVal' ? 'Comparable CMJ' : 'Not Comparable (excluded)',
              ]}
            />
            {progress.baseline_value != null && (
              <ReferenceLine
                y={progress.baseline_value}
                stroke="#64748b"
                strokeDasharray="4 4"
                label={{ value: `Baseline ${progress.baseline_value} cm`, position: 'insideTopRight', fontSize: 11 }}
              />
            )}
            <Line
              type="monotone"
              dataKey="comparableVal"
              stroke="#0f766e"
              strokeWidth={2}
              connectNulls={false}
              dot={{ r: 5, fill: '#0f766e' }}
            >
              <ErrorBar dataKey="uncertainty" width={6} strokeWidth={1.5} stroke="#0f766e" />
            </Line>
            <Scatter dataKey="nonComparableVal" fill="#dc2626" shape="cross" />
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      <p className="mt-2 text-xs text-slate-500">{progress.statistical_note}</p>
    </div>
  );
};

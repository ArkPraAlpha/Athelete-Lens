import React from 'react';
import type { CoachProcessDashboard } from '../api/types';

export const CoachProcessPanel: React.FC<{ data: CoachProcessDashboard | null }> = ({ data }) => {
  if (!data) return null;

  const pct = (v?: number | null) => (v != null ? `${Math.round(v * 100)}%` : 'n/a');

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
      <div>
        <h3 className="text-base font-semibold text-slate-900">
          Coach Operational Process Panel (Last {data.period_days} Days)
        </h3>
        <p className="text-xs text-slate-600 mt-0.5">{data.non_ranking_notice}</p>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
          <div className="text-xs text-slate-500">Assessment Coverage</div>
          <div className="text-xl font-bold text-slate-900">{pct(data.assessment_coverage_rate)}</div>
          <div className="text-xs text-slate-500">
            {data.assessment_coverage_numerator} / {data.assessment_coverage_denominator} eligible athletes
          </div>
        </div>

        <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
          <div className="text-xs text-slate-500">Comparable Cadence</div>
          <div className="text-xl font-bold text-slate-900">
            {data.median_cadence_days != null ? `${data.median_cadence_days} d` : 'n/a'}
          </div>
          <div className="text-xs text-slate-500">
            {data.non_comparable_session_count} non-comparable excluded
          </div>
        </div>

        <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
          <div className="text-xs text-slate-500">Flag Review Turnaround</div>
          <div className="text-xl font-bold text-slate-900">
            {data.median_flag_turnaround_hours != null ? `${data.median_flag_turnaround_hours} h` : 'n/a'}
          </div>
          <div className="text-xs text-slate-500">
            n={data.flag_turnaround_sample_count} | {data.unresolved_flag_count} unresolved
          </div>
        </div>

        <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
          <div className="text-xs text-slate-500">Log Completeness</div>
          <div className="text-xl font-bold text-slate-900">{pct(data.session_log_completeness_rate)}</div>
          <div className="text-xs text-slate-500">
            Accept: {data.override_action_breakdown.accept ?? 0} | Override: {data.override_action_breakdown.override ?? 0}
          </div>
        </div>
      </div>
    </div>
  );
};

import React from 'react';
import type { Athlete } from '../api/types';

export const AthleteContextCard: React.FC<{ athlete: Athlete }> = ({ athlete }) => {
  const weekly = String(athlete.context_metadata?.weekly_training_sessions ?? 'Not logged');
  const facility = String(athlete.context_metadata?.facility ?? 'Not logged');

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div>
          <span className="text-xs font-mono uppercase tracking-wide text-sky-700 bg-sky-50 px-2 py-0.5 rounded">
            {athlete.pseudonym_id}
          </span>
          <h2 className="text-lg font-semibold text-slate-900 mt-1">{athlete.display_name}</h2>
          <p className="text-sm text-slate-600">{athlete.sport}</p>
        </div>
        <div className="text-right">
          <div className="text-xs text-slate-500">Protocol Baseline (CMJ)</div>
          <div className="text-xl font-bold text-slate-900">
            {athlete.baseline_cmj_cm != null ? `${athlete.baseline_cmj_cm.toFixed(1)} cm` : 'Pending'}
          </div>
          {athlete.baseline_date && (
            <div className="text-xs text-slate-500">Recorded {athlete.baseline_date}</div>
          )}
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-3 border-t border-slate-100 text-sm">
        <div>
          <div className="text-xs text-slate-500">Age Category</div>
          <div className="font-medium text-slate-800">{athlete.age_category}</div>
        </div>
        <div>
          <div className="text-xs text-slate-500">Training Age</div>
          <div className="font-medium text-slate-800">
            {athlete.training_age_years != null ? `${athlete.training_age_years} yrs` : 'Not logged'}
          </div>
        </div>
        <div>
          <div className="text-xs text-slate-500">Weekly Exposure</div>
          <div className="font-medium text-slate-800">{weekly} sessions/wk</div>
        </div>
        <div>
          <div className="text-xs text-slate-500">Facility / Surface</div>
          <div className="font-medium text-slate-800">{facility}</div>
        </div>
      </div>

      <p className="mt-3 text-xs text-slate-500">
        Context reminder: Age category alone does not indicate biological maturity. Compare changes within the same athlete and protocol.
      </p>
    </div>
  );
};

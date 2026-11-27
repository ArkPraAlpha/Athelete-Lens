import React, { useState } from 'react';
import { api } from '../api/client';
import type { GroundedReport } from '../api/types';
import { StatusBadge } from './StatusBadge';

export const ReportViewer: React.FC<{ sessionId: string | null }> = ({ sessionId }) => {
  const [report, setReport] = useState<GroundedReport | null>(null);
  const [lang, setLang] = useState<'en' | 'hi'>('en');
  const [loading, setLoading] = useState(false);

  const generate = async () => {
    if (!sessionId) return;
    setLoading(true);
    try {
      const res = await api.generateReport(sessionId, lang);
      setReport(res);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-base font-semibold text-slate-900">Grounded Explanation Report</h3>
          <p className="text-xs text-slate-500">
            Pseudonymized payload only; numbers and direction labels bound deterministically with template fallback.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={lang}
            onChange={(e) => setLang(e.target.value as 'en' | 'hi')}
            className="text-xs rounded border border-slate-300 px-2 py-1"
          >
            <option value="en">English</option>
            <option value="hi">Hindi (हिन्दी)</option>
          </select>
          <button
            onClick={generate}
            disabled={!sessionId || loading}
            className="px-3 py-1.5 rounded-lg bg-sky-700 text-white text-xs font-medium hover:bg-sky-800 disabled:opacity-50"
          >
            {loading ? 'Generating...' : 'Generate Grounded Report'}
          </button>
        </div>
      </div>

      {report && (
        <div className="space-y-3 pt-2 border-t border-slate-100 text-sm">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <StatusBadge status={report.verification_status} />
            <span className="text-slate-500">
              Provider: <strong>{report.provider}</strong> ({report.model_version}) | Pseudonym: <code>{report.pseudonym_id}</code>
            </span>
          </div>
          <p className="text-slate-800 leading-relaxed">{report.rendered_summary}</p>
          <ul className="space-y-1 text-xs text-slate-700 list-disc pl-5">
            {Object.entries(report.rendered_metric_notes).map(([mid, text]) => (
              <li key={mid}>{text}</li>
            ))}
          </ul>
          <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 text-xs text-slate-600 space-y-1">
            <div><strong>Limitations:</strong> {report.limitations_note}</div>
            <div><strong>Coach follow-up:</strong> {report.coach_follow_up_prompt}</div>
          </div>
        </div>
      )}
    </div>
  );
};

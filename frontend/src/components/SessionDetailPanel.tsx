import React from 'react';
import { API_BASE } from '../api/client';
import type { SessionRecord } from '../api/types';
import { StatusBadge } from './StatusBadge';

export const SessionDetailPanel: React.FC<{ session: SessionRecord | null }> = ({ session }) => {
  if (!session) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-5 text-sm text-slate-500">
        Select a session to inspect quality gates, metrics, evidence frames, and annotated output.
      </div>
    );
  }

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-base font-semibold text-slate-900">
            Session {session.id.slice(0, 8)} — {session.protocol_version}
          </h3>
          <p className="text-xs text-slate-500">
            Recorded {new Date(session.recorded_at).toLocaleString()} | Job status: {session.status}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge status={session.quality_status} />
          <a
            href={`${API_BASE}/sessions/${session.id}/summary.pdf`}
            target="_blank"
            rel="noreferrer"
            className="text-xs px-2.5 py-1 rounded border border-slate-300 text-slate-700 hover:bg-slate-50"
          >
            Summary PDF
          </a>
        </div>
      </div>

      {session.quality_reasons.length > 0 && (
        <div className="rounded-lg bg-amber-50 border border-amber-200 p-3 text-xs text-amber-900">
          <strong>Quality gate notices:</strong> {session.quality_reasons.join(' | ')}
        </div>
      )}

      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-slate-200 text-xs text-slate-500">
              <th className="py-2 pr-3">Metric ID</th>
              <th className="py-2 pr-3">Measurement</th>
              <th className="py-2 pr-3">Uncertainty</th>
              <th className="py-2 pr-3">Status</th>
              <th className="py-2">Evidence Frames</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {session.metrics.map((m) => (
              <tr key={m.id}>
                <td className="py-2 pr-3 font-mono text-xs text-slate-800">{m.metric_id}</td>
                <td className="py-2 pr-3 font-medium">
                  {m.value != null ? `${m.value.toFixed(2)} ${m.units}` : 'Withheld'}
                </td>
                <td className="py-2 pr-3 text-slate-600">
                  {m.uncertainty != null ? `±${m.uncertainty.toFixed(2)} ${m.units}` : '—'}
                </td>
                <td className="py-2 pr-3">
                  <StatusBadge status={m.quality_status} />
                </td>
                <td className="py-2 font-mono text-xs text-slate-600">
                  {m.evidence_frames.length > 0 ? m.evidence_frames.join(', ') : '—'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {session.annotated_available && (
        <div className="pt-2">
          <div className="text-xs font-medium text-slate-700 mb-1">Neutral Skeleton Overlay Output</div>
          <video
            controls
            className="w-full max-h-72 rounded-lg bg-slate-950"
            src={`${API_BASE}/sessions/${session.id}/annotated`}
          />
        </div>
      )}
    </div>
  );
};

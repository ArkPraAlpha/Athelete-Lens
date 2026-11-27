import React, { useState } from 'react';
import { api } from '../api/client';
import type { FlagItem } from '../api/types';
import { StatusBadge } from './StatusBadge';

interface Props {
  flags: FlagItem[];
  onActionRecorded: () => void;
}

export const ReviewQueue: React.FC<Props> = ({ flags, onActionRecorded }) => {
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [busyId, setBusyId] = useState<string | null>(null);

  const act = async (flagId: string, action: 'accept' | 'override' | 'dismiss' | 'request_rerecord') => {
    setBusyId(flagId);
    try {
      await api.submitFlagAction(flagId, action, notes[flagId] || '');
      onActionRecorded();
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="text-base font-semibold text-slate-900">Coach Review Queue</h3>
        <span className="text-xs text-slate-500">
          {flags.filter((f) => f.status === 'pending').length} pending
        </span>
      </div>

      {flags.length === 0 ? (
        <p className="text-sm text-slate-500">No review flags in queue.</p>
      ) : (
        <div className="space-y-3">
          {flags.map((fl) => (
            <div key={fl.id} className="rounded-lg border border-slate-200 p-3.5 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="font-mono text-xs text-slate-800">
                  {fl.rubric_id} <span className="text-slate-500">v{fl.rubric_version}</span>
                </div>
                <div className="flex gap-1.5">
                  <StatusBadge status={fl.result} />
                  <StatusBadge status={fl.status} />
                </div>
              </div>
              <p className="text-xs text-slate-700">{fl.coach_cue}</p>
              <div className="text-xs text-slate-500">
                Evidence frames: <span className="font-mono">{fl.evidence_frames.join(', ') || 'none'}</span>
                {fl.reason_codes.length > 0 && ` | Reasons: ${fl.reason_codes.join(', ')}`}
              </div>

              {fl.status === 'pending' && (
                <div className="pt-1 space-y-2">
                  <input
                    type="text"
                    placeholder="Optional coach review note..."
                    value={notes[fl.id] || ''}
                    onChange={(e) => setNotes({ ...notes, [fl.id]: e.target.value })}
                    className="w-full text-xs rounded border border-slate-300 px-2.5 py-1.5"
                  />
                  <div className="flex flex-wrap gap-2">
                    {(['accept', 'override', 'dismiss', 'request_rerecord'] as const).map((action) => (
                      <button
                        key={action}
                        disabled={busyId === fl.id}
                        onClick={() => act(fl.id, action)}
                        className="px-2.5 py-1 rounded text-xs font-medium border border-slate-300 hover:bg-slate-100 disabled:opacity-50"
                      >
                        {action.replace('_', ' ')}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

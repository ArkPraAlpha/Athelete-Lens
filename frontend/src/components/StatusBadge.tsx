import React from 'react';

const STYLES: Record<string, string> = {
  within_protocol: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  review_indicated: 'bg-amber-50 text-amber-800 border-amber-200',
  insufficient_evidence: 'bg-rose-50 text-rose-800 border-rose-200',
  not_comparable: 'bg-slate-200 text-slate-800 border-slate-300',
  verified: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  template_fallback: 'bg-sky-50 text-sky-800 border-sky-200',
  pending: 'bg-amber-50 text-amber-800 border-amber-200',
  reviewed: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  rerecord_requested: 'bg-rose-50 text-rose-800 border-rose-200',
};

export const StatusBadge: React.FC<{ status?: string | null }> = ({ status }) => {
  const key = status || 'insufficient_evidence';
  const cls = STYLES[key] || 'bg-slate-100 text-slate-700 border-slate-200';
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${cls}`}>
      {key.replace(/_/g, ' ')}
    </span>
  );
};

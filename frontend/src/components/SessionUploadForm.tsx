import React, { useState } from 'react';
import { api } from '../api/client';
import type { SessionRecord } from '../api/types';

interface Props {
  athleteId: string;
  onUploaded: (session: SessionRecord) => void;
}

export const SessionUploadForm: React.FC<Props> = ({ athleteId, onUploaded }) => {
  const [file, setFile] = useState<File | null>(null);
  const [surface, setSurface] = useState('indoor_track');
  const [cameraView, setCameraView] = useState('side_90deg');
  const [angleDev, setAngleDev] = useState('0');
  const [trials, setTrials] = useState('3');
  const [restSec, setRestSec] = useState('45');
  const [skeletonOnly, setSkeletonOnly] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      setError('Select a standardized CMJ video clip (.mp4/.mov).');
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append('athlete_id', athleteId);
      fd.append('protocol_version', 'cmj_v0.1');
      fd.append('camera_view', cameraView);
      fd.append('camera_angle_deviation_deg', angleDev);
      fd.append('surface', surface);
      fd.append('trials_completed', trials);
      fd.append('rest_interval_sec', restSec);
      fd.append('skeleton_only', String(skeletonOnly));
      fd.append('video', file);
      const created = await api.uploadSession(fd);
      setFile(null);
      onUploaded(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-base font-semibold text-slate-900">Upload CMJ Session (Protocol v0.1)</h3>
        <span className="text-xs text-slate-500">Side 90° | Tripod | ≥60 fps</span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
        <label className="block">
          <span className="text-xs font-medium text-slate-700">Camera View</span>
          <select
            value={cameraView}
            onChange={(e) => setCameraView(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5"
          >
            <option value="side_90deg">Side 90° (Protocol)</option>
            <option value="oblique">Oblique (Non-comparable)</option>
            <option value="frontal">Frontal (Not in MVP)</option>
          </select>
        </label>

        <label className="block">
          <span className="text-xs font-medium text-slate-700">Camera Angle Deviation (deg)</span>
          <select
            value={angleDev}
            onChange={(e) => setAngleDev(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5"
          >
            <option value="0">0° (Aligned)</option>
            <option value="10">10° (Boundary)</option>
            <option value="20">20° (Triggers not_comparable)</option>
          </select>
        </label>

        <label className="block">
          <span className="text-xs font-medium text-slate-700">Surface</span>
          <input
            type="text"
            value={surface}
            onChange={(e) => setSurface(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5"
          />
        </label>

        <div className="grid grid-cols-2 gap-2">
          <label className="block">
            <span className="text-xs font-medium text-slate-700">Trials</span>
            <input
              type="number"
              min={1}
              max={10}
              value={trials}
              onChange={(e) => setTrials(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5"
            />
          </label>
          <label className="block">
            <span className="text-xs font-medium text-slate-700">Rest (sec)</span>
            <input
              type="number"
              min={10}
              max={300}
              value={restSec}
              onChange={(e) => setRestSec(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5"
            />
          </label>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <input
          type="file"
          accept="video/mp4,video/quicktime,video/x-msvideo"
          onChange={(e) => setFile(e.target.files?.[0] || null)}
          className="text-xs text-slate-600 file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:bg-slate-100 file:text-slate-700 hover:file:bg-slate-200"
        />
        <label className="inline-flex items-center gap-2 text-xs text-slate-700">
          <input
            type="checkbox"
            checked={skeletonOnly}
            onChange={(e) => setSkeletonOnly(e.target.checked)}
            className="rounded border-slate-300"
          />
          Skeleton-only privacy output
        </label>
      </div>

      {error && <p className="text-xs text-rose-600">{error}</p>}

      <button
        type="submit"
        disabled={submitting}
        className="w-full sm:w-auto px-4 py-2 rounded-lg bg-slate-900 text-white text-sm font-medium hover:bg-slate-800 disabled:opacity-50"
      >
        {submitting ? 'Uploading & Queueing...' : 'Upload & Analyze CMJ'}
      </button>
    </form>
  );
};

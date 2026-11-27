import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  BookOpen,
  ClipboardCheck,
  LayoutGrid,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  Upload,
  Users,
  Video,
  X,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  API_BASE,
  api,
  type AlertItem,
  type ConsentRecord,
  type RubricSummary,
} from '../api/client';
import type {
  Athlete,
  AthleteProgress,
  CoachProcessDashboard,
  FlagItem,
  SessionRecord,
} from '../api/types';
import { ProgressChart } from '../charts/ProgressChart';
import { AthleteContextCard } from '../components/AthleteContextCard';
import { ReportViewer } from '../components/ReportViewer';
import { SessionDetailPanel } from '../components/SessionDetailPanel';
import { SessionUploadForm } from '../components/SessionUploadForm';
import { StatusBadge } from '../components/StatusBadge';

type WorkspaceTab = 'operations' | 'athletes' | 'review' | 'upload' | 'rubrics' | 'evaluation';

// Clearly labelled synthetic demo series matching eval/sample_pilot_data.csv outputs
const SYNTHETIC_BA_DATA = [
  { mean: 27.3, diff: 1.0 },
  { mean: 29.0, diff: 0.7 },
  { mean: 30.1, diff: 0.6 },
  { mean: 31.8, diff: 0.7 },
  { mean: 33.6, diff: 0.75 },
  { mean: 35.2, diff: 0.95 },
  { mean: 36.3, diff: 0.6 },
  { mean: 38.7, diff: 0.67 },
];

const SYNTHETIC_COVERAGE_DATA = [
  { threshold: '0.4', coverage: 100, mae: 1.2 },
  { threshold: '0.5', coverage: 91.7, mae: 0.91 },
  { threshold: '0.6', coverage: 87.5, mae: 0.74 },
  { threshold: '0.8', coverage: 83.3, mae: 0.71 },
  { threshold: '0.9', coverage: 54.2, mae: 0.66 },
];

const SYNTHETIC_CAMERA_DATA = [
  { angle: '0° Aligned', mae: 1.03, notComparablePct: 0 },
  { angle: '10° Boundary', mae: 1.72, notComparablePct: 0 },
  { angle: '20° Deviated', mae: 3.87, notComparablePct: 100 },
];

const PREFLIGHT_ITEMS = [
  'Side view at approximately 90° to jump plane',
  'Tripod at hip height, 3–4 m distance',
  'Full body and shoes visible with ≥0.5 m headroom',
  '60 fps minimum; 120 fps preferred (preserve timestamps)',
  'Hands on hips; 3 maximal trials with consistent rest',
  'Fixed camera with no pan or zoom',
];

export const DashboardPage: React.FC<{ coachName: string; onBackHome?: () => void }> = ({
  coachName,
  onBackHome,
}) => {
  const [tab, setTab] = useState<WorkspaceTab>('operations');
  const [athletes, setAthletes] = useState<Athlete[]>([]);
  const [selectedAthleteId, setSelectedAthleteId] = useState<string>('');
  const [sessions, setSessions] = useState<SessionRecord[]>([]);
  const [selectedSessionId, setSelectedSessionId] = useState<string | null>(null);
  const [progress, setProgress] = useState<AthleteProgress | null>(null);
  const [flags, setFlags] = useState<FlagItem[]>([]);
  const [selectedFlagId, setSelectedFlagId] = useState<string | null>(null);
  const [flagNote, setFlagNote] = useState('');
  const [flagBusy, setFlagBusy] = useState(false);
  const [processData, setProcessData] = useState<CoachProcessDashboard | null>(null);
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [alertFilter, setAlertFilter] = useState<string>('all');
  const [rubrics, setRubrics] = useState<RubricSummary[]>([]);
  const [consentsByAthlete, setConsentsByAthlete] = useState<Record<string, ConsentRecord[]>>({});
  const [athleteSearch, setAthleteSearch] = useState('');
  const [checklist, setChecklist] = useState<boolean[]>([true, true, true, true, false, false]);

  // New Athlete modal state
  const [showNewAth, setShowNewAth] = useState(false);
  const [athName, setAthName] = useState('');
  const [athSport, setAthSport] = useState('Track & Field');
  const [athAgeCat, setAthAgeCat] = useState('U-17');
  const [athTrainAge, setAthTrainAge] = useState('2.0');
  const [athBaseline, setAthBaseline] = useState('31.0');

  const loadGlobal = async () => {
    const [athList, flagList, proc, alertList, rubricList] = await Promise.all([
      api.listAthletes(),
      api.listFlags(),
      api.getCoachProcessDashboard(),
      api.listAlerts().catch(() => []),
      api.listRubrics().catch(() => []),
    ]);
    setAthletes(athList);
    setFlags(flagList);
    setProcessData(proc);
    setAlerts(alertList);
    setRubrics(rubricList);

    if (!selectedAthleteId && athList.length > 0) {
      setSelectedAthleteId(athList[0].id);
    }
    if (!selectedFlagId && flagList.length > 0) {
      setSelectedFlagId(flagList[0].id);
    }

    // Load consents for each athlete in parallel
    const entries = await Promise.all(
      athList.map(async (a) => [a.id, await api.listConsents(a.id).catch(() => [])] as const),
    );
    setConsentsByAthlete(Object.fromEntries(entries));
  };

  const loadAthleteData = async (athleteId: string) => {
    const [sessList, prog] = await Promise.all([
      api.listSessions(athleteId),
      api.getAthleteProgress(athleteId),
    ]);
    setSessions(sessList);
    setProgress(prog);
    setSelectedSessionId(sessList.length > 0 ? sessList[0].id : null);
  };

  useEffect(() => {
    loadGlobal();
  }, []);

  useEffect(() => {
    if (selectedAthleteId) loadAthleteData(selectedAthleteId);
  }, [selectedAthleteId]);

  const handleCreateAthlete = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!athName.trim()) return;
    const created = await api.createAthlete({
      display_name: athName.trim(),
      sport: athSport.trim(),
      age_category: athAgeCat.trim(),
      training_age_years: parseFloat(athTrainAge) || undefined,
      baseline_cmj_cm: parseFloat(athBaseline) || undefined,
    });
    setShowNewAth(false);
    setAthName('');
    await loadGlobal();
    setSelectedAthleteId(created.id);
  };

  const handleFlagAction = async (action: 'accept' | 'override' | 'dismiss' | 'request_rerecord') => {
    if (!selectedFlagId) return;
    setFlagBusy(true);
    try {
      await api.submitFlagAction(selectedFlagId, action, flagNote);
      setFlagNote('');
      await loadGlobal();
      if (selectedAthleteId) await loadAthleteData(selectedAthleteId);
    } finally {
      setFlagBusy(false);
    }
  };

  const pendingFlagsCount = flags.filter((f) => f.status === 'pending').length;
  const selectedAthlete = athletes.find((a) => a.id === selectedAthleteId) || null;
  const selectedSession = sessions.find((s) => s.id === selectedSessionId) || null;
  const selectedFlag = flags.find((f) => f.id === selectedFlagId) || flags[0] || null;

  const filteredAthletes = athletes.filter((a) => {
    const q = athleteSearch.toLowerCase();
    return (
      a.pseudonym_id.toLowerCase().includes(q) ||
      a.display_name.toLowerCase().includes(q) ||
      a.sport.toLowerCase().includes(q)
    );
  });

  const filteredAlerts = alerts.filter((a) => (alertFilter === 'all' ? true : a.alert_type === alertFilter));
  const pct = (v?: number | null) => (v != null ? `${Math.round(v * 100)}%` : 'n/a');

  return (
    <div className="min-h-screen bg-[#FAF8F3] text-[#0C3B2E] flex flex-col lg:flex-row">
      {/* Left Navigation Sidebar (Light Editorial Palette — Zero Dark Backgrounds) */}
      <aside className="w-full lg:w-64 shrink-0 bg-white border-b lg:border-b-0 lg:border-r-2 border-[#0C3B2E]/10 flex flex-col justify-between p-4">
        <div className="space-y-6">
          {/* Brand */}
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div>
                <div className="font-federant text-base text-[#0C3B2E] leading-none">ATHLETELENS</div>
                <div className="text-[10px] font-mono text-[#6D9773] mt-0.5">AI / PILOT ENVIRONMENT</div>
              </div>
            </div>
            {onBackHome && (
              <button
                onClick={onBackHome}
                className="text-[11px] font-bold text-[#0C3B2E]/70 hover:text-[#0C3B2E]"
              >
                Home
              </button>
            )}
          </div>

          {/* Monitor Nav */}
          <div className="space-y-1">
            <div className="text-[10px] font-mono uppercase tracking-wider text-[#0C3B2E]/50 px-2.5 mb-1">
              Monitor
            </div>
            {(
              [
                ['operations', 'Operations', LayoutGrid, null],
                ['athletes', 'Athletes', Users, athletes.length],
                ['review', 'Review queue', ClipboardCheck, pendingFlagsCount],
              ] as const
            ).map(([key, label, Icon, badge]) => (
              <button
                key={key}
                onClick={() => setTab(key)}
                className={`w-full flex items-center justify-between px-3 py-2 rounded-xl text-sm font-semibold transition-colors ${
                  tab === key
                    ? 'bg-[#0C3B2E] text-[#FFBA00]'
                    : 'text-[#0C3B2E]/80 hover:bg-[#FAF8F3]'
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="w-4 h-4" />
                  {label}
                </span>
                {badge !== null && (
                  <span
                    className={`text-[11px] font-mono px-2 py-0.5 rounded-full ${
                      tab === key ? 'bg-[#FFBA00] text-[#0C3B2E]' : 'bg-[#FAF8F3] text-[#0C3B2E]'
                    }`}
                  >
                    {badge}
                  </span>
                )}
              </button>
            ))}
          </div>

          {/* Tools Nav */}
          <div className="space-y-1">
            <div className="text-[10px] font-mono uppercase tracking-wider text-[#0C3B2E]/50 px-2.5 mb-1">
              Tools
            </div>
            {(
              [
                ['upload', 'Upload session', Upload],
                ['rubrics', 'Rubrics', BookOpen],
                ['evaluation', 'Evaluation', BarChart3],
              ] as const
            ).map(([key, label, Icon]) => (
              <button
                key={key}
                onClick={() => setTab(key)}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-sm font-semibold transition-colors ${
                  tab === key
                    ? 'bg-[#0C3B2E] text-[#FFBA00]'
                    : 'text-[#0C3B2E]/80 hover:bg-[#FAF8F3]'
                }`}
              >
                <Icon className="w-4 h-4" />
                {label}
              </button>
            ))}
          </div>

          {/* Protocol Status Box */}
          <div className="rounded-2xl border-2 border-[#6D9773] bg-[#FAF8F3] p-3.5 space-y-1">
            <div className="text-[10px] font-mono uppercase font-bold text-[#6D9773] flex items-center gap-1">
              <ShieldCheck className="w-3.5 h-3.5" />
              Protocol Status
            </div>
            <div className="font-federant text-base text-[#0C3B2E]">CMJ v0.1</div>
            <p className="text-[11px] text-[#0C3B2E]/70 leading-snug">
              Pilot tolerances remain provisional pending coach sign-off &amp; jump-mat validation.
            </p>
          </div>
        </div>

        {/* Coach Identity */}
        <div className="pt-4 mt-4 border-t border-[#0C3B2E]/10 flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-full bg-[#FFBA00] text-[#0C3B2E] font-bold text-xs flex items-center justify-center">
            {coachName.slice(0, 2).toUpperCase()}
          </div>
          <div className="min-w-0">
            <div className="text-xs font-bold text-[#0C3B2E] truncate">{coachName}</div>
            <div className="text-[10px] text-[#6D9773] font-semibold">Coach • Role Scoped</div>
          </div>
        </div>
      </aside>

      {/* Right Main Column */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Utility Bar */}
        <div className="bg-white border-b border-[#0C3B2E]/10 px-6 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="text-xs font-mono uppercase text-[#0C3B2E]/60">
            MONITOR <span className="mx-1.5">&gt;</span> <strong className="text-[#0C3B2E]">{tab}</strong>
          </div>
          <div className="flex items-center gap-2.5">
            <button
              onClick={loadGlobal}
              className="p-2 rounded-xl border border-[#0C3B2E]/15 hover:bg-[#FAF8F3]"
              title="Refresh data"
            >
              <RefreshCw className="w-4 h-4 text-[#0C3B2E]" />
            </button>
            <button
              onClick={() => setTab('upload')}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#FFBA00] text-[#0C3B2E] text-xs font-bold hover:bg-[#0C3B2E] hover:text-[#FFBA00] transition-colors"
            >
              <Upload className="w-3.5 h-3.5" />
              NEW ASSESSMENT
            </button>
          </div>
        </div>

        {/* Persistent Pilot Environment Banner */}
        <div className="bg-[#FAF8F3] border-b border-[#6D9773]/40 px-6 py-2 flex flex-wrap items-center justify-between gap-2 text-xs">
          <div>
            <span className="font-mono font-bold text-[#6D9773] mr-2">PILOT ENVIRONMENT</span>
            <span className="text-[#0C3B2E]/75">
              Thresholds and validation exhibits are provisional until independent jump-mat evaluation is complete.
            </span>
          </div>
          <button
            onClick={() => setTab('evaluation')}
            className="font-mono text-[11px] font-bold text-[#0C3B2E] hover:text-[#6D9773]"
          >
            Evidence note →
          </button>
        </div>

        {/* Active Tab Content */}
        <main className="flex-1 p-6 space-y-6 max-w-7xl w-full mx-auto">
          {/* TAB 1: OPERATIONS */}
          {tab === 'operations' && (
            <>
              <div>
                <div className="text-xs font-mono text-[#6D9773] uppercase font-bold">Coach Operations (Non-Ranking)</div>
                <h1 className="font-bogle text-4xl uppercase text-[#0C3B2E]">Operational Overview</h1>
                <p className="text-sm text-[#0C3B2E]/70">
                  {processData?.non_ranking_notice || 'Assessment coverage, review workload, and same-athlete progress.'}
                </p>
              </div>

              {/* 4 Operational KPI Cards */}
              <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
                <div className="bg-white rounded-2xl border-2 border-[#0C3B2E]/10 p-5">
                  <div className="text-[11px] font-mono uppercase text-[#6D9773] font-bold">Assessment Coverage</div>
                  <div className="font-federant text-3xl text-[#0C3B2E] mt-1">
                    {processData ? `${processData.assessment_coverage_numerator} / ${processData.assessment_coverage_denominator}` : '—'}
                  </div>
                  <div className="text-xs text-[#0C3B2E]/65 mt-1">
                    Eligible athletes • Last {processData?.period_days ?? 30} days ({pct(processData?.assessment_coverage_rate)})
                  </div>
                </div>

                <div className="bg-white rounded-2xl border-2 border-[#0C3B2E]/10 p-5">
                  <div className="text-[11px] font-mono uppercase text-[#6D9773] font-bold">Median Cadence</div>
                  <div className="font-federant text-3xl text-[#0C3B2E] mt-1">
                    {processData?.median_cadence_days != null ? `${processData.median_cadence_days} D` : 'n/a'}
                  </div>
                  <div className="text-xs text-[#BB8A52] font-semibold mt-1">
                    {processData?.non_comparable_session_count ?? 0} non-comparable excluded
                  </div>
                </div>

                <div className="bg-white rounded-2xl border-2 border-[#0C3B2E]/10 p-5">
                  <div className="text-[11px] font-mono uppercase text-[#6D9773] font-bold">Review Turnaround</div>
                  <div className="font-federant text-3xl text-[#0C3B2E] mt-1">
                    {processData?.median_flag_turnaround_hours != null ? `${processData.median_flag_turnaround_hours} H` : 'n/a'}
                  </div>
                  <div className="text-xs text-[#0C3B2E]/65 mt-1">
                    {processData?.unresolved_flag_count ?? 0} unresolved flags (n={processData?.flag_turnaround_sample_count ?? 0})
                  </div>
                </div>

                <div className="bg-white rounded-2xl border-2 border-[#0C3B2E]/10 p-5">
                  <div className="text-[11px] font-mono uppercase text-[#6D9773] font-bold">Log Completeness</div>
                  <div className="font-federant text-3xl text-[#0C3B2E] mt-1">
                    {pct(processData?.session_log_completeness_rate)}
                  </div>
                  <div className="text-xs text-[#0C3B2E]/65 mt-1">Required protocol session fields</div>
                </div>
              </div>

              {/* Alerts + Same-Athlete Longitudinal Chart */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                <div className="lg:col-span-5 bg-white rounded-2xl border-2 border-[#0C3B2E]/10 p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <div className="text-[11px] font-mono uppercase text-[#BB8A52] font-bold">Actionable Alerts</div>
                      <h2 className="font-federant text-xl text-[#0C3B2E]">Needs Attention ({alerts.length})</h2>
                    </div>
                    <button onClick={() => setTab('review')} className="text-xs font-bold text-[#6D9773] hover:underline">
                      Review queue →
                    </button>
                  </div>

                  <div className="flex flex-wrap gap-1.5 text-xs">
                    {(['all', 'pending_review', 'not_comparable', 'missing_assessment'] as const).map((f) => (
                      <button
                        key={f}
                        onClick={() => setAlertFilter(f)}
                        className={`px-2.5 py-1 rounded-full font-semibold border ${
                          alertFilter === f
                            ? 'bg-[#0C3B2E] text-[#FFBA00] border-[#0C3B2E]'
                            : 'bg-[#FAF8F3] text-[#0C3B2E]/75 border-[#0C3B2E]/15'
                        }`}
                      >
                        {f.replace('_', ' ')}
                      </button>
                    ))}
                  </div>

                  <div className="space-y-2 max-h-72 overflow-y-auto">
                    {filteredAlerts.length === 0 ? (
                      <p className="text-xs text-slate-500 py-4">No alerts in this category.</p>
                    ) : (
                      filteredAlerts.map((al, i) => (
                        <div key={i} className="p-3 rounded-xl bg-[#FAF8F3] border border-[#0C3B2E]/10 space-y-1">
                          <div className="flex items-center justify-between text-[11px]">
                            <StatusBadge status={al.alert_type} />
                            <span className="font-mono text-[#0C3B2E]/60">{al.pseudonym_id}</span>
                          </div>
                          <p className="text-xs text-[#0C3B2E]">{al.message}</p>
                        </div>
                      ))
                    )}
                  </div>
                </div>

                <div className="lg:col-span-7 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-mono uppercase font-bold text-[#6D9773]">
                      Same-Athlete Longitudinal Signal
                    </span>
                    <select
                      value={selectedAthleteId}
                      onChange={(e) => setSelectedAthleteId(e.target.value)}
                      className="rounded-xl bg-white border-2 border-[#0C3B2E]/15 px-3 py-1.5 text-xs font-bold"
                    >
                      {athletes.map((a) => (
                        <option key={a.id} value={a.id}>
                          {a.pseudonym_id} — {a.display_name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <ProgressChart progress={progress} />
                </div>
              </div>

              {/* Selected Athlete Context + Session Detail + Grounded Report */}
              {selectedAthlete && <AthleteContextCard athlete={selectedAthlete} />}
              <div className="bg-white rounded-2xl border border-slate-200 p-4">
                <div className="text-xs font-bold text-[#0C3B2E] mb-2">Sessions for {selectedAthlete?.pseudonym_id}</div>
                <div className="flex flex-wrap gap-2">
                  {sessions.map((s) => (
                    <button
                      key={s.id}
                      onClick={() => setSelectedSessionId(s.id)}
                      className={`px-3 py-1.5 rounded-lg border text-xs flex items-center gap-2 ${
                        s.id === selectedSessionId
                          ? 'border-[#0C3B2E] bg-[#0C3B2E] text-white'
                          : 'border-slate-200 bg-white text-[#0C3B2E] hover:bg-[#FAF8F3]'
                      }`}
                    >
                      <span>{new Date(s.recorded_at).toLocaleDateString()}</span>
                      <StatusBadge status={s.quality_status} />
                    </button>
                  ))}
                </div>
              </div>
              <SessionDetailPanel session={selectedSession} />
              <ReportViewer sessionId={selectedSessionId} />
            </>
          )}

          {/* TAB 2: ATHLETES REGISTRY */}
          {tab === 'athletes' && (
            <>
              <div className="flex flex-wrap items-end justify-between gap-4">
                <div>
                  <div className="text-xs font-mono text-[#6D9773] uppercase font-bold">
                    Athlete Registry / {athletes.length} Records
                  </div>
                  <h1 className="font-bogle text-4xl uppercase text-[#0C3B2E]">Athletes</h1>
                  <p className="text-sm text-[#0C3B2E]/70">
                    Pseudonymous profiles, assessment context, and granular consent scope.
                  </p>
                </div>
                <button
                  onClick={() => setShowNewAth(true)}
                  className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#FFBA00] text-[#0C3B2E] text-xs font-bold hover:bg-[#0C3B2E] hover:text-[#FFBA00]"
                >
                  <Plus className="w-4 h-4" />
                  ADD ATHLETE
                </button>
              </div>

              <div className="bg-white rounded-2xl border-2 border-[#0C3B2E]/10 p-5 space-y-4">
                <div className="relative max-w-md">
                  <Search className="w-4 h-4 text-[#0C3B2E]/50 absolute left-3 top-2.5" />
                  <input
                    value={athleteSearch}
                    onChange={(e) => setAthleteSearch(e.target.value)}
                    placeholder="Search pseudonymous ID, name, or sport..."
                    className="w-full pl-9 pr-3 py-2 rounded-xl border border-[#0C3B2E]/15 bg-[#FAF8F3] text-sm"
                  />
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="border-b border-[#0C3B2E]/15 text-[11px] font-mono uppercase text-[#0C3B2E]/60">
                        <th className="py-2.5 pr-3">Athlete ID</th>
                        <th className="py-2.5 pr-3">Name &amp; Sport</th>
                        <th className="py-2.5 pr-3">Category</th>
                        <th className="py-2.5 pr-3">Training Age</th>
                        <th className="py-2.5 pr-3">Baseline CMJ</th>
                        <th className="py-2.5 pr-3">Consent Scope</th>
                        <th className="py-2.5">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#0C3B2E]/10">
                      {filteredAthletes.map((a) => {
                        const activeConsents = (consentsByAthlete[a.id] || []).filter((c) => !c.withdrawn_at);
                        return (
                          <tr key={a.id} className="hover:bg-[#FAF8F3]">
                            <td className="py-3 pr-3 font-mono text-xs font-bold text-[#0C3B2E]">{a.pseudonym_id}</td>
                            <td className="py-3 pr-3">
                              <div className="font-semibold">{a.display_name}</div>
                              <div className="text-xs text-[#0C3B2E]/60">{a.sport}</div>
                            </td>
                            <td className="py-3 pr-3 text-xs font-medium">{a.age_category}</td>
                            <td className="py-3 pr-3 text-xs">{a.training_age_years != null ? `${a.training_age_years} y` : '—'}</td>
                            <td className="py-3 pr-3 font-mono text-xs font-bold">
                              {a.baseline_cmj_cm != null ? `${a.baseline_cmj_cm.toFixed(1)} cm` : 'Pending'}
                            </td>
                            <td className="py-3 pr-3">
                              {activeConsents.length > 0 ? (
                                <span className="text-[11px] font-mono font-bold px-2.5 py-1 rounded-full bg-[#6D9773]/20 text-[#0C3B2E] border border-[#6D9773]">
                                  {activeConsents.map((c) => c.purpose.toUpperCase()).join(' + ')}
                                </span>
                              ) : (
                                <button
                                  onClick={async () => {
                                    await api.addConsent(a.id, {
                                      purpose: 'assessment',
                                      scope: 'CMJ pilot video & longitudinal metrics',
                                      guardian_verified: true,
                                    });
                                    await loadGlobal();
                                  }}
                                  className="text-[11px] font-bold px-2.5 py-1 rounded-full bg-[#FFBA00] text-[#0C3B2E]"
                                >
                                  + Record Consent
                                </button>
                              )}
                            </td>
                            <td className="py-3">
                              <button
                                onClick={() => {
                                  setSelectedAthleteId(a.id);
                                  setTab('operations');
                                }}
                                className="text-xs font-bold text-[#6D9773] hover:underline"
                              >
                                Inspect →
                              </button>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          )}

          {/* TAB 3: REVIEW QUEUE */}
          {tab === 'review' && (
            <>
              <div className="flex flex-wrap items-end justify-between gap-3">
                <div>
                  <div className="text-xs font-mono text-[#6D9773] uppercase font-bold">
                    Coach Review / {pendingFlagsCount} Unresolved
                  </div>
                  <h1 className="font-bogle text-4xl uppercase text-[#0C3B2E]">Review Queue</h1>
                  <p className="text-sm text-[#0C3B2E]/70">
                    Evidence-linked flags ordered by recency. Every coach decision creates an immutable audit entry.
                  </p>
                </div>
                <button
                  onClick={loadGlobal}
                  className="px-3.5 py-2 rounded-xl bg-white border border-[#0C3B2E]/15 text-xs font-bold hover:bg-[#FAF8F3]"
                >
                  Refresh queue
                </button>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                {/* Left queue list */}
                <div className="lg:col-span-5 space-y-2.5">
                  {flags.length === 0 ? (
                    <div className="bg-white rounded-2xl border border-slate-200 p-6 text-sm text-slate-500">
                      No review flags in queue.
                    </div>
                  ) : (
                    flags.map((fl) => (
                      <button
                        key={fl.id}
                        onClick={() => setSelectedFlagId(fl.id)}
                        className={`w-full text-left p-4 rounded-2xl border-2 transition-all ${
                          selectedFlag?.id === fl.id
                            ? 'bg-white border-[#0C3B2E] shadow-sm'
                            : 'bg-white/70 border-[#0C3B2E]/10 hover:border-[#6D9773]'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2 mb-1.5">
                          <StatusBadge status={fl.result} />
                          <StatusBadge status={fl.status} />
                        </div>
                        <div className="font-bold text-sm text-[#0C3B2E]">
                          {fl.rubric_id} <span className="font-mono text-xs text-[#6D9773]">v{fl.rubric_version}</span>
                        </div>
                        <p className="text-xs text-[#0C3B2E]/70 mt-1 line-clamp-2">{fl.coach_cue}</p>
                        <div className="text-[11px] font-mono text-[#0C3B2E]/50 mt-2">
                          Frames: {fl.evidence_frames.join(', ') || 'none'} • {new Date(fl.created_at).toLocaleDateString()}
                        </div>
                      </button>
                    ))
                  )}
                </div>

                {/* Right evidence inspection pane */}
                <div className="lg:col-span-7 bg-white rounded-2xl border-2 border-[#0C3B2E]/15 p-6 space-y-4">
                  {!selectedFlag ? (
                    <p className="text-sm text-slate-500">Select a flag on the left to inspect evidence and record an action.</p>
                  ) : (
                    <>
                      <div className="rounded-xl bg-[#FAF8F3] border border-[#6D9773]/40 p-6 text-center space-y-2">
                        <Video className="w-7 h-7 text-[#6D9773] mx-auto" />
                        <div className="font-mono text-xs font-bold text-[#0C3B2E]">
                          SESSION {selectedFlag.session_id.slice(0, 8)} • EVIDENCE FRAMES: {selectedFlag.evidence_frames.join(', ') || 'N/A'}
                        </div>
                        <a
                          href={`${API_BASE}/sessions/${selectedFlag.session_id}/annotated`}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-block text-xs font-bold text-[#6D9773] hover:underline"
                        >
                          Open neutral skeleton overlay video →
                        </a>
                      </div>

                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <div className="text-xs font-mono text-[#6D9773] uppercase font-bold">
                            {selectedFlag.rubric_id} / v{selectedFlag.rubric_version}
                          </div>
                          <h2 className="font-federant text-2xl text-[#0C3B2E]">{selectedFlag.metric_id}</h2>
                        </div>
                        <StatusBadge status={selectedFlag.result} />
                      </div>

                      <p className="text-sm text-[#0C3B2E]/80">{selectedFlag.coach_cue}</p>
                      <div className="text-xs text-[#0C3B2E]/65 bg-[#FAF8F3] p-3 rounded-xl border border-[#0C3B2E]/10">
                        <strong>Reasons:</strong> {selectedFlag.reason_codes.join(' | ') || 'Coach review requested'}
                        <div className="mt-1">
                          Exploratory 2D image-plane value — not an injury-risk classification or autonomous technique verdict.
                        </div>
                      </div>

                      <textarea
                        rows={3}
                        value={flagNote}
                        onChange={(e) => setFlagNote(e.target.value)}
                        placeholder="Add a coach note for the audit trail..."
                        className="w-full rounded-xl border-2 border-[#0C3B2E]/15 p-3 text-sm bg-[#FAF8F3] focus:outline-none focus:border-[#6D9773]"
                      />

                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                        {(
                          [
                            ['accept', 'Accept', 'bg-[#0C3B2E] text-[#FFBA00]'],
                            ['override', 'Override', 'bg-white border-2 border-[#0C3B2E] text-[#0C3B2E]'],
                            ['dismiss', 'Dismiss', 'bg-white border-2 border-[#6D9773] text-[#0C3B2E]'],
                            ['request_rerecord', 'Request re-record', 'bg-[#BB8A52] text-white'],
                          ] as const
                        ).map(([action, label, cls]) => (
                          <button
                            key={action}
                            disabled={flagBusy}
                            onClick={() => handleFlagAction(action)}
                            className={`py-2.5 px-3 rounded-xl text-xs font-bold transition-opacity disabled:opacity-50 ${cls}`}
                          >
                            {label}
                          </button>
                        ))}
                      </div>
                    </>
                  )}
                </div>
              </div>
            </>
          )}

          {/* TAB 4: UPLOAD SESSION */}
          {tab === 'upload' && (
            <>
              <div>
                <div className="text-xs font-mono text-[#6D9773] uppercase font-bold">Standardised Capture</div>
                <h1 className="font-bogle text-4xl uppercase text-[#0C3B2E]">New CMJ Assessment</h1>
                <p className="text-sm text-[#0C3B2E]/70">
                  Protocol v0.1 metadata and original-quality video upload.
                </p>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                {/* Pre-Flight Capture Checklist */}
                <div className="lg:col-span-5 bg-white rounded-2xl border-2 border-[#0C3B2E]/10 p-5 space-y-4">
                  <div className="flex items-center justify-between">
                    <div>
                      <div className="text-[10px] font-mono uppercase text-[#6D9773] font-bold">Pre-Flight</div>
                      <h2 className="font-federant text-xl text-[#0C3B2E]">Capture Checklist</h2>
                    </div>
                    <span className="text-xs font-mono font-bold px-2.5 py-1 rounded-lg bg-[#FAF8F3] border border-[#6D9773] text-[#0C3B2E]">
                      CMJ v0.1
                    </span>
                  </div>

                  <div className="space-y-2.5">
                    {PREFLIGHT_ITEMS.map((item, idx) => (
                      <label key={item} className="flex items-start gap-2.5 text-sm text-[#0C3B2E] cursor-pointer">
                        <input
                          type="checkbox"
                          checked={checklist[idx]}
                          onChange={() =>
                            setChecklist((prev) => prev.map((v, i) => (i === idx ? !v : v)))
                          }
                          className="mt-1 rounded border-[#0C3B2E]"
                        />
                        <span>{item}</span>
                      </label>
                    ))}
                  </div>

                  <div className="rounded-xl bg-rose-50 border border-rose-200 p-3.5 text-xs text-rose-900 flex gap-2">
                    <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-rose-600" />
                    <div>
                      <strong>Original file required:</strong> Do not use compressed messaging-app exports (e.g., WhatsApp); re-encoding alters timestamps and FPS.
                    </div>
                  </div>
                </div>

                {/* Upload Form */}
                <div className="lg:col-span-7 space-y-4">
                  <div className="bg-white rounded-2xl border-2 border-[#0C3B2E]/10 p-4 flex items-center justify-between gap-3">
                    <span className="text-xs font-bold text-[#0C3B2E]">Target Athlete</span>
                    <select
                      value={selectedAthleteId}
                      onChange={(e) => setSelectedAthleteId(e.target.value)}
                      className="rounded-xl bg-[#FAF8F3] border border-[#0C3B2E]/20 px-3 py-1.5 text-sm font-semibold"
                    >
                      {athletes.map((a) => (
                        <option key={a.id} value={a.id}>
                          {a.pseudonym_id} — {a.display_name}
                        </option>
                      ))}
                    </select>
                  </div>

                  {selectedAthlete && (
                    <SessionUploadForm
                      athleteId={selectedAthlete.id}
                      onUploaded={async () => {
                        await loadAthleteData(selectedAthlete.id);
                        await loadGlobal();
                        setTab('operations');
                      }}
                    />
                  )}
                </div>
              </div>
            </>
          )}

          {/* TAB 5: VERSIONED RUBRICS */}
          {tab === 'rubrics' && (
            <>
              <div>
                <div className="text-xs font-mono text-[#6D9773] uppercase font-bold">Transparency Registry</div>
                <h1 className="font-bogle text-4xl uppercase text-[#0C3B2E]">Versioned Rubrics</h1>
                <p className="text-sm text-[#0C3B2E]/70">
                  Live YAML rules loaded by the assessment engine. Null tolerances never fabricate thresholds.
                </p>
              </div>

              <div className="bg-white rounded-2xl border-2 border-[#0C3B2E]/10 p-5 overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-[#0C3B2E]/15 text-[11px] font-mono uppercase text-[#0C3B2E]/60">
                      <th className="py-2.5 pr-3">Rule &amp; Version</th>
                      <th className="py-2.5 pr-3">Movement / Phase</th>
                      <th className="py-2.5 pr-3">Required View</th>
                      <th className="py-2.5 pr-3">Status</th>
                      <th className="py-2.5 pr-3">Tolerance</th>
                      <th className="py-2.5">Source &amp; Cue</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#0C3B2E]/10">
                    {rubrics.map((r) => (
                      <tr key={r.rule_id} className="hover:bg-[#FAF8F3]">
                        <td className="py-3 pr-3 font-mono text-xs font-bold text-[#0C3B2E]">
                          {r.rule_id} <span className="text-[#6D9773]">v{r.version}</span>
                        </td>
                        <td className="py-3 pr-3 text-xs">
                          <div className="font-semibold">{r.movement}</div>
                          <div className="text-[#0C3B2E]/60">{r.phase}</div>
                        </td>
                        <td className="py-3 pr-3 font-mono text-xs">{r.required_view}</td>
                        <td className="py-3 pr-3">
                          <span
                            className={`text-[11px] font-mono font-bold px-2.5 py-1 rounded-full border ${
                              r.is_evaluable_for_judgement
                                ? 'bg-[#6D9773]/20 text-[#0C3B2E] border-[#6D9773]'
                                : 'bg-[#FFBA00]/25 text-[#0C3B2E] border-[#FFBA00]'
                            }`}
                          >
                            {r.status.toUpperCase()}
                          </span>
                        </td>
                        <td className="py-3 pr-3 font-mono text-xs">
                          {r.tolerance.lower != null || r.tolerance.upper != null
                            ? `${r.tolerance.lower ?? '—'} to ${r.tolerance.upper ?? '—'} ${r.units}`
                            : 'NULL — Unset'}
                        </td>
                        <td className="py-3 text-xs text-[#0C3B2E]/75 max-w-xs">
                          <div className="font-medium text-[#0C3B2E]">{r.reference_source}</div>
                          <div className="text-[11px] text-[#0C3B2E]/60 mt-0.5">{r.coach_cue}</div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}

          {/* TAB 6: EVALUATION EXHIBITS (Real Recharts Plots, Explicitly Labelled Synthetic Demo) */}
          {tab === 'evaluation' && (
            <>
              <div>
                <div className="text-xs font-mono text-[#6D9773] uppercase font-bold">Pilot Evaluation</div>
                <h1 className="font-bogle text-4xl uppercase text-[#0C3B2E]">Evidence Exhibits</h1>
                <p className="text-sm text-[#0C3B2E]/70">
                  Planned validation outputs generated by <code className="font-mono">eval/bland_altman.py</code> and{' '}
                  <code className="font-mono">eval/abstention_and_camera.py</code>.
                </p>
              </div>

              <div className="rounded-xl bg-[#FFBA00]/20 border-2 border-[#FFBA00] px-4 py-2.5 text-xs font-mono font-bold text-[#0C3B2E]">
                PLANNED EVALUATION EXHIBIT / SYNTHETIC UI PREVIEW — NOT VALIDATED PILOT DATA
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                {/* Exhibit 01: Bland-Altman */}
                <div className="bg-white rounded-2xl border-2 border-[#0C3B2E]/10 p-5 space-y-3">
                  <div className="text-[10px] font-mono font-bold text-[#6D9773]">EXHIBIT 01</div>
                  <h2 className="font-federant text-xl text-[#0C3B2E]">Measurement Agreement</h2>
                  <div className="h-44">
                    <ResponsiveContainer width="100%" height="100%">
                      <ScatterChart margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis type="number" dataKey="mean" domain={[26, 40]} tick={{ fontSize: 10 }} />
                        <YAxis type="number" dataKey="diff" domain={[0, 1.5]} tick={{ fontSize: 10 }} />
                        <Tooltip />
                        <ReferenceLine y={0.75} stroke="#0C3B2E" strokeWidth={1.5} />
                        <ReferenceLine y={1.04} stroke="#BB8A52" strokeDasharray="3 3" />
                        <ReferenceLine y={0.45} stroke="#BB8A52" strokeDasharray="3 3" />
                        <Scatter data={SYNTHETIC_BA_DATA} fill="#6D9773" />
                      </ScatterChart>
                    </ResponsiveContainer>
                  </div>
                  <div className="font-federant text-2xl text-[#0C3B2E]">Bias +0.75 cm</div>
                  <p className="text-xs text-[#0C3B2E]/65">
                    Athlete-level means (n=8 synthetic) • ICC(2,1) = 0.981 [0.947–0.988]
                  </p>
                </div>

                {/* Exhibit 02: Honest Abstention */}
                <div className="bg-white rounded-2xl border-2 border-[#0C3B2E]/10 p-5 space-y-3">
                  <div className="text-[10px] font-mono font-bold text-[#6D9773]">EXHIBIT 02</div>
                  <h2 className="font-federant text-xl text-[#0C3B2E]">Honest Abstention</h2>
                  <div className="h-44">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={SYNTHETIC_COVERAGE_DATA} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="coverage" tick={{ fontSize: 10 }} unit="%" />
                        <YAxis tick={{ fontSize: 10 }} unit="cm" />
                        <Tooltip />
                        <Line type="monotone" dataKey="mae" stroke="#0C3B2E" strokeWidth={2.5} dot={{ fill: '#FFBA00', r: 4 }} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                  <div className="font-federant text-2xl text-[#0C3B2E]">87.5% coverage</div>
                  <p className="text-xs text-[#0C3B2E]/65">
                    MAE improves from 1.20 cm → 0.74 cm at vis ≥ 0.60 with reason-coded abstentions.
                  </p>
                </div>

                {/* Exhibit 03: Camera Sensitivity */}
                <div className="bg-white rounded-2xl border-2 border-[#0C3B2E]/10 p-5 space-y-3">
                  <div className="text-[10px] font-mono font-bold text-[#6D9773]">EXHIBIT 03</div>
                  <h2 className="font-federant text-xl text-[#0C3B2E]">Camera Sensitivity</h2>
                  <div className="h-44">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={SYNTHETIC_CAMERA_DATA} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="angle" tick={{ fontSize: 10 }} />
                        <YAxis tick={{ fontSize: 10 }} unit="cm" />
                        <Tooltip />
                        <Bar dataKey="mae" fill="#BB8A52" radius={[6, 6, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                  <div className="font-federant text-2xl text-[#0C3B2E]">0° / 10° / 20°</div>
                  <p className="text-xs text-[#0C3B2E]/65">
                    20° deviation triggers 100% <code className="font-mono">not_comparable</code> (MAE jumps to 3.87 cm).
                  </p>
                </div>
              </div>
            </>
          )}
        </main>

        {/* Bottom Persistent Non-Medical Footer */}
        <footer className="bg-white border-t border-[#0C3B2E]/10 px-6 py-3 flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#0C3B2E]/65">
          <span>
            AthleteLens AI is a coach-support measurement tool. Not a medical device, injury predictor, or autonomous technique grader.
          </span>
          <span className="font-mono font-bold text-[#6D9773]">SYSTEM STATUS: OPERATIONAL • API v0.3.0</span>
        </footer>
      </div>

      {/* Add Athlete Modal */}
      {showNewAth && (
        <div className="fixed inset-0 z-40 bg-black/25 flex items-center justify-center p-4">
          <form
            onSubmit={handleCreateAthlete}
            className="w-full max-w-md bg-white rounded-2xl border-2 border-[#0C3B2E]/15 p-6 space-y-4 shadow-lg"
          >
            <div className="flex items-center justify-between">
              <h3 className="font-federant text-xl text-[#0C3B2E]">Register Athlete Profile</h3>
              <button type="button" onClick={() => setShowNewAth(false)}>
                <X className="w-5 h-5 text-slate-500" />
              </button>
            </div>
            <label className="block text-xs font-bold">
              Display Name
              <input
                required
                value={athName}
                onChange={(e) => setAthName(e.target.value)}
                placeholder="e.g. Rohan M."
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal"
              />
            </label>
            <div className="grid grid-cols-2 gap-3">
              <label className="block text-xs font-bold">
                Sport
                <input
                  value={athSport}
                  onChange={(e) => setAthSport(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal"
                />
              </label>
              <label className="block text-xs font-bold">
                Age Category
                <input
                  value={athAgeCat}
                  onChange={(e) => setAthAgeCat(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal"
                />
              </label>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <label className="block text-xs font-bold">
                Training Age (yrs)
                <input
                  type="number"
                  step="0.5"
                  value={athTrainAge}
                  onChange={(e) => setAthTrainAge(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal"
                />
              </label>
              <label className="block text-xs font-bold">
                Baseline CMJ (cm)
                <input
                  type="number"
                  step="0.1"
                  value={athBaseline}
                  onChange={(e) => setAthBaseline(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal"
                />
              </label>
            </div>
            <button
              type="submit"
              className="w-full py-2.5 rounded-xl bg-[#0C3B2E] text-[#FFBA00] text-sm font-bold hover:bg-[#6D9773] hover:text-white"
            >
              Create Pseudonymized Athlete
            </button>
          </form>
        </div>
      )}
    </div>
  );
};

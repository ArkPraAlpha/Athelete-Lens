import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Calculator,
  CheckCircle2,
  ChevronDown,
  ClipboardCheck,
  FileCheck2,
  ShieldCheck,
  Sliders,
  Video,
} from 'lucide-react';
import { api, type CMJCalcResult } from '../api/client';

interface LandingPageProps {
  onLaunchApp: () => void;
}

const PIPELINE = [
  {
    step: '01',
    title: 'Measure',
    role: 'Python CV & Pixel-Space Geometry',
    desc: 'OpenCV probes real timestamps & rotation; MediaPipe extracts 33 landmarks in pixel space (x_px, y_px) for flight-time CMJ height.',
    tag: 'h = g · t² / 8',
    icon: Video,
  },
  {
    step: '02',
    title: 'Assess',
    role: 'Versioned YAML Rubrics & Quality Gates',
    desc: 'Visibility, framing, jitter, bone-length CV, and camera-angle gates run first. Weak clips abstain cleanly.',
    tag: 'within_protocol / abstain',
    icon: Sliders,
  },
  {
    step: '03',
    title: 'Explain',
    role: 'Grounded Reports & Template Fallback',
    desc: 'Pseudonymized payloads only. Deterministic code binds {cmj.height.v1} & direction labels with bilingual EN/HI fallback.',
    tag: '{cmj.height.v1}',
    icon: FileCheck2,
  },
  {
    step: '04',
    title: 'Present',
    role: 'Coach Authority & Process Panel',
    desc: 'Review evidence frames, record accept/override/re-record actions, and track operational coverage without coach rankings.',
    tag: 'Human-in-the-Loop',
    icon: ClipboardCheck,
  },
];

const FAQS = [
  {
    q: 'How does AthleteLens know whether a movement needs review?',
    a: 'It never guesses autonomously. It measures defined CMJ features in pixel space, runs recording quality gates first, evaluates only coach-reviewed YAML rubrics with established tolerances, and sends uncertain or mismatched clips to the coach queue.',
  },
  {
    q: 'Why use an LLM if numbers are deterministic?',
    a: 'The LLM only drafts clear explanatory prose around placeholder tokens like {cmj.height.v1}. Python binds every number and direction label deterministically, verifies zero clinical or ranking claims, and falls back to an offline template automatically.',
  },
  {
    q: 'How are coaches monitored without unfair rankings?',
    a: 'Through operational process indicators: assessment coverage (with numerator/denominator), comparable cadence, flag review turnaround, and session-log completeness—never coach leaderboards or causal score attribution.',
  },
  {
    q: 'How is youth athlete data protected?',
    a: 'Through explicit consent & withdrawal records, RBAC scoping, local video processing, skeleton-only review output, audit trails, and pseudonymized LLM payloads with zero raw video or landmark arrays.',
  },
];

/** Reusable Side-View 90-deg Hands-on-Hips CMJ Skeleton SVG (never frontal, never kettlebell) */
const SideViewCMJSkeleton: React.FC<{ isAligned: boolean; animated?: boolean }> = ({
  isAligned,
  animated = true,
}) => {
  const strokeMain = isAligned ? '#0C3B2E' : '#BB8A52';
  const dotFill = isAligned ? '#FFBA00' : '#E11D48';

  return (
    <svg
      viewBox="0 0 240 240"
      className="w-56 h-56 overflow-visible"
      aria-label="Side-view 90 degree hands-on-hips countermovement jump skeleton"
    >
      {/* Vertical Camera Alignment Axis */}
      <line
        x1="120"
        y1="14"
        x2="120"
        y2="220"
        stroke={isAligned ? '#6D9773' : '#E11D48'}
        strokeWidth="1.8"
        strokeDasharray="5 5"
      />
      <text
        x="126"
        y="24"
        fill={isAligned ? '#6D9773' : '#E11D48'}
        fontSize="9"
        fontFamily="monospace"
        fontWeight="bold"
      >
        {isAligned ? 'CAMERA AXIS 0° (SIDE 90°)' : 'CAMERA AXIS +20° DEVIATED'}
      </text>

      {/* Side-view athlete figure (skews slightly when 20 deg deviated to show perspective distortion) */}
      <g
        transform={isAligned ? 'translate(0,0)' : 'translate(14,0) skewX(-11)'}
        className="transition-transform duration-300"
      >
        <g className={animated ? 'animate-cmj-jump' : ''}>
          {/* Head (profile facing right) */}
          <circle cx="118" cy="52" r="12" fill="#FFFFFF" stroke={strokeMain} strokeWidth="3.5" />
          <line x1="128" y1="50" x2="133" y2="52" stroke={strokeMain} strokeWidth="2.5" strokeLinecap="round" />

          {/* Trunk: shoulder (114,68) -> hip (106,120) */}
          <line
            x1="114"
            y1="68"
            x2="106"
            y2="120"
            stroke={strokeMain}
            strokeWidth="4.8"
            strokeLinecap="round"
          />

          {/* Arms strictly hands-on-hips per CMJ Protocol v0.1 */}
          <polyline
            points="114,74 128,97 108,118"
            fill="none"
            stroke="#6D9773"
            strokeWidth="3.4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />

          {/* Thigh: hip (106,120) -> knee (128,162) */}
          <line
            x1="106"
            y1="120"
            x2="128"
            y2="162"
            stroke={strokeMain}
            strokeWidth="4.8"
            strokeLinecap="round"
          />

          {/* Shank: knee (128,162) -> ankle (108,204) */}
          <line
            x1="128"
            y1="162"
            x2="108"
            y2="204"
            stroke={strokeMain}
            strokeWidth="4.8"
            strokeLinecap="round"
          />

          {/* Shoe / foot on ground plane */}
          <line
            x1="101"
            y1="206"
            x2="130"
            y2="206"
            stroke="#0C3B2E"
            strokeWidth="4.2"
            strokeLinecap="round"
          />

          {/* Highlighted MediaPipe lower-body & trunk keypoints */}
          {[
            [114, 68, 'shoulder'],
            [106, 120, 'hip'],
            [128, 162, 'knee'],
            [108, 204, 'ankle'],
          ].map(([cx, cy, label]) => (
            <g key={String(label)}>
              <circle
                cx={Number(cx)}
                cy={Number(cy)}
                r="5.5"
                fill={dotFill}
                stroke="#0C3B2E"
                strokeWidth="2"
              />
            </g>
          ))}
        </g>
      </g>

      {/* Ground plane */}
      <line x1="24" y1="210" x2="216" y2="210" stroke="#0C3B2E" strokeOpacity="0.3" strokeWidth="2" />
    </svg>
  );
};

export const LandingPage: React.FC<LandingPageProps> = ({ onLaunchApp }) => {
  const [cameraDeviation, setCameraDeviation] = useState<0 | 20>(0);
  const [activePhase, setActivePhase] = useState(0);
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  const [flightTime, setFlightTime] = useState('0.50');
  const [fps, setFps] = useState('120');
  const [calcResult, setCalcResult] = useState<CMJCalcResult | null>(null);
  const [calcLoading, setCalcLoading] = useState(false);

  const phases = ['Quiet Stance', 'Countermovement', 'Takeoff (f48)', 'Flight (0.50 s)', 'Landing (f108)'];
  const isComparable = cameraDeviation === 0;

  useEffect(() => {
    const id = window.setInterval(() => setActivePhase((p) => (p + 1) % phases.length), 1100);
    return () => window.clearInterval(id);
  }, []);

  const runCalculator = async (e: React.FormEvent) => {
    e.preventDefault();
    setCalcLoading(true);
    try {
      const res = await api.calcCMJ(parseFloat(flightTime), parseFloat(fps));
      setCalcResult(res);
    } catch {
      const t = Math.max(0.15, parseFloat(flightTime) || 0.5);
      const f = Math.max(24, parseFloat(fps) || 120);
      const h = Number((((9.81 * t * t) / 8) * 100).toFixed(2));
      const unc = Number((((9.81 * t) / 4) * (2 / f) * 100).toFixed(2));
      setCalcResult({
        flight_time_sec: t,
        fps: f,
        jump_height_cm: h,
        timing_uncertainty_cm: unc,
        fps_quality_status: f >= 60 ? 'within_protocol' : 'insufficient_evidence',
        note: 'Calculated locally via h = g * t^2 / 8.',
      });
    } finally {
      setCalcLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#FAF8F3] text-[#0C3B2E]">
      {/* Centered Floating Pill Navbar */}
      <div className="sticky top-0 z-30 pt-4 px-4">
        <header className="max-w-5xl mx-auto bg-white border-2 border-[#0C3B2E]/15 rounded-full px-5 h-14 flex items-center justify-between shadow-sm">
          <div className="flex items-center gap-2.5">
            <div>
              <span className="font-federant text-base tracking-wide text-[#0C3B2E]">ATHLETELENS</span>
              <span className="hidden sm:inline-block ml-2 text-[10px] font-mono text-[#6D9773]">
                CMJ PILOT v0.1
              </span>
            </div>
          </div>

          <nav className="hidden md:flex items-center gap-6 text-sm font-semibold text-[#0C3B2E]/80">
            <a href="#quality-stage" className="hover:text-[#6D9773] transition-colors">Quality Gate</a>
            <a href="#pipeline" className="hover:text-[#6D9773] transition-colors">Workflow</a>
            <a href="#tools" className="hover:text-[#6D9773] transition-colors">CMJ Tool</a>
            <a href="#faq" className="hover:text-[#6D9773] transition-colors">FAQ</a>
          </nav>

          <button
            onClick={onLaunchApp}
            className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-full bg-[#FFBA00] text-[#0C3B2E] text-xs sm:text-sm font-bold border border-[#0C3B2E]/15 hover:bg-[#0C3B2E] hover:text-[#FFBA00] transition-all"
          >
            Coach Workspace
            <ArrowRight className="w-4 h-4" />
          </button>
        </header>
      </div>

      {/* HERO: Zero Collisions, CMJ-Matched Side-View Visual, Clean Dedicated Telemetry Row */}
      <section className="max-w-7xl mx-auto px-6 pt-12 pb-16 lg:pt-16">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-6">
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white border border-[#6D9773] text-xs font-mono font-bold text-[#0C3B2E]">
            <span className="relative flex h-2.5 w-2.5">
              <span className="animate-pulse-ring absolute inline-flex h-full w-full rounded-full bg-[#FFBA00]" />
              <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-[#6D9773]" />
            </span>
            CMJ PILOT v0.1 / SIDE VIEW 90°
          </div>
          <span className="font-cursive text-2xl sm:text-3xl text-[#BB8A52]">Built for coaches</span>
        </div>

        {/* Clean 12-Col Hero Grid — Headline + Visual + Copy Never Overlap */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-7 space-y-6">
            <h1 className="animate-slide-up font-bogle text-6xl sm:text-7xl lg:text-8xl uppercase leading-[0.94] text-[#0C3B2E]">
              Measure <span className="text-[#6D9773]">Movement.</span>
              <br />
              Coach With{' '}
              <span className="inline-block bg-[#FFBA00] text-[#0C3B2E] px-3 py-0.5 rounded-xl">
                Evidence.
              </span>
            </h1>

            <p className="animate-slide-up-delay-1 text-base text-[#0C3B2E]/80 max-w-xl leading-relaxed">
              A coach-first workspace for standardised CMJ capture, quality-gated measurements, and
              longitudinal monitoring with explicit uncertainty. Coaches retain interpretation authority.
            </p>

            {/* Non-overlapping Telemetry Chips Row */}
            <div className="animate-slide-up-delay-2 grid grid-cols-3 gap-3 max-w-lg">
              <div className="bg-white rounded-2xl border-2 border-[#6D9773]/50 p-3.5">
                <div className="font-federant text-2xl text-[#0C3B2E]">11/11</div>
                <div className="text-[11px] font-mono text-[#6D9773] font-bold">quality gates</div>
              </div>
              <div className="bg-white rounded-2xl border-2 border-[#0C3B2E]/15 p-3.5">
                <div className="font-federant text-2xl text-[#0C3B2E]">03</div>
                <div className="text-[11px] font-mono text-[#BB8A52] font-bold">accepted trials</div>
              </div>
              <div className="bg-white rounded-2xl border-2 border-[#FFBA00] p-3.5">
                <div className="font-federant text-2xl text-[#0C3B2E]">±1.9 cm</div>
                <div className="text-[11px] font-mono text-[#0C3B2E]/70 font-bold">visible band</div>
              </div>
            </div>

            <div className="animate-slide-up-delay-3 flex flex-wrap items-center gap-3 pt-1">
              <button
                onClick={onLaunchApp}
                className="inline-flex items-center gap-2 px-7 py-3.5 rounded-full bg-[#0C3B2E] text-[#FFBA00] text-sm font-bold hover:bg-[#6D9773] hover:text-white transition-all hover:-translate-y-0.5 shadow-sm"
              >
                Launch Coach Workspace
                <ArrowRight className="w-4 h-4" />
              </button>
              <a
                href="#quality-stage"
                className="inline-flex items-center gap-2 px-6 py-3.5 rounded-full bg-white border-2 border-[#0C3B2E] text-[#0C3B2E] text-sm font-bold hover:bg-[#FFBA00] transition-colors"
              >
                See the Failure Mode
              </a>
            </div>

            <div className="flex flex-wrap gap-5 pt-2 text-xs font-semibold text-[#0C3B2E]/75">
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-[#6D9773]" /> Human review required
              </span>
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-[#6D9773]" /> No autonomous verdicts
              </span>
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-[#6D9773]" /> Pseudonymous by default
              </span>
            </div>
          </div>

          {/* Right Hero Visual: Protocol-Matched Side-View Hands-on-Hips CMJ Simulation (No Kettlebell Mismatch) */}
          <div className="lg:col-span-5 animate-slide-up-delay-2">
            <div className="bg-white rounded-3xl border-2 border-[#0C3B2E]/15 p-6 shadow-sm space-y-4">
              <div className="flex items-center justify-between text-xs font-mono">
                <span className="text-[#6D9773] font-bold">SIDE-VIEW CMJ SIMULATION</span>
                <span className="px-2.5 py-0.5 rounded-full bg-[#FFBA00] text-[#0C3B2E] font-bold">
                  {phases[activePhase]}
                </span>
              </div>
              <div className="rounded-2xl bg-[#FAF8F3] border border-[#6D9773]/40 h-72 flex items-center justify-center relative overflow-hidden">
                <SideViewCMJSkeleton isAligned={true} animated={true} />
              </div>
              <div className="flex items-center justify-between text-[11px] font-mono text-[#0C3B2E]/65">
                <span>Hands on hips • 90° side plane</span>
                <span>Illustrative UI preview</span>
              </div>
            </div>
          </div>
        </div>

        {/* 4-Column Evidence Strip: PUT EVIDENCE BEFORE THE VERDICT. */}
        <div className="mt-14 pt-10 border-t-2 border-[#0C3B2E]/10">
          <div className="flex flex-wrap items-center justify-between gap-4 mb-6">
            <div>
              <div className="text-xs font-mono uppercase font-bold text-[#6D9773]">Ready to assess differently?</div>
              <h2 className="font-bogle text-3xl sm:text-4xl uppercase text-[#0C3B2E]">
                Put Evidence Before The Verdict.
              </h2>
            </div>
          </div>

          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              ['11', 'Explicit quality gates'],
              ['±', 'Uncertainty always visible'],
              ['1:1', 'Evidence-linked review'],
              ['0', 'Automated technique scores'],
            ].map(([big, label]) => (
              <div key={label} className="bg-white rounded-2xl border-2 border-[#0C3B2E]/10 p-5">
                <div className="font-federant text-4xl text-[#0C3B2E]">{big}</div>
                <div className="text-xs font-semibold text-[#0C3B2E]/70 mt-1">{label}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* LIVE QUALITY-GATE STAGE: BAD EVIDENCE SHOULD STOP THE METRIC. (Side-View Hands-on-Hips Skeleton) */}
      <section id="quality-stage" className="bg-white border-y-2 border-[#0C3B2E]/10 py-20">
        <div className="max-w-7xl mx-auto px-6 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-5 space-y-5">
            <div className="text-xs font-mono uppercase font-bold text-[#6D9773]">Live Quality-Gate Stage</div>
            <h2 className="font-bogle text-5xl sm:text-6xl uppercase leading-[0.95] text-[#0C3B2E]">
              Bad Evidence Should{' '}
              <span className="text-[#BB8A52]">Stop The Metric.</span>
            </h2>
            <p className="text-sm text-[#0C3B2E]/75 leading-relaxed">
              Switch the simulated camera angle. The exact same CMJ trial changes from an eligible
              measurement to explicit abstention—without producing a misleading score.
            </p>

            {/* 0° vs 20° Toggle */}
            <div className="inline-flex rounded-full bg-[#FAF8F3] p-1 border-2 border-[#0C3B2E]/15 text-xs font-bold">
              <button
                onClick={() => setCameraDeviation(0)}
                className={`px-4 py-2 rounded-full transition-all ${
                  isComparable ? 'bg-[#0C3B2E] text-[#FFBA00]' : 'text-[#0C3B2E]/70 hover:text-[#0C3B2E]'
                }`}
              >
                0° Aligned
              </button>
              <button
                onClick={() => setCameraDeviation(20)}
                className={`px-4 py-2 rounded-full transition-all ${
                  !isComparable ? 'bg-[#BB8A52] text-white' : 'text-[#0C3B2E]/70 hover:text-[#0C3B2E]'
                }`}
              >
                20° Deviated
              </button>
            </div>

            {/* Live State Output Box */}
            <div
              className={`rounded-2xl border-2 p-5 space-y-2 transition-colors ${
                isComparable
                  ? 'bg-[#FAF8F3] border-[#6D9773]'
                  : 'bg-rose-50 border-rose-300'
              }`}
            >
              <div className="flex items-center justify-between text-xs font-mono">
                <span className="text-[#0C3B2E]/65">OUTPUT STATE</span>
                <span className={`font-bold ${isComparable ? 'text-[#6D9773]' : 'text-rose-700'}`}>
                  {isComparable ? 'WITHIN_PROTOCOL' : 'NOT_COMPARABLE'}
                </span>
              </div>
              <div className="flex items-center justify-between text-xs font-mono">
                <span className="text-[#0C3B2E]/65">CMJ.HEIGHT.V1</span>
                <span className="font-bold text-[#0C3B2E]">
                  {isComparable ? '34.1 ± 1.9 cm' : 'WITHHELD (camera_mismatch)'}
                </span>
              </div>
              <div className="pt-2 border-t border-[#0C3B2E]/10 text-xs text-[#0C3B2E]/70 flex items-center gap-1.5">
                {isComparable ? (
                  <>
                    <CheckCircle2 className="w-4 h-4 text-[#6D9773]" />
                    Eligible under cmj_v0.1 • 3 accepted trials
                  </>
                ) : (
                  <>
                    <AlertTriangle className="w-4 h-4 text-rose-600" />
                    20° camera deviation exceeds 10° limit • Re-record queued
                  </>
                )}
              </div>
            </div>
          </div>

          {/* Right Side-View Hands-on-Hips Quality-Gate Canvas */}
          <div className="lg:col-span-7 bg-[#FAF8F3] rounded-3xl border-2 border-[#0C3B2E]/15 p-6 space-y-4">
            <div className="h-72 flex items-center justify-center">
              <SideViewCMJSkeleton isAligned={isComparable} animated={true} />
            </div>
            <div className="grid grid-cols-3 gap-3 pt-3 border-t border-[#0C3B2E]/10 text-center font-mono text-xs">
              <div>
                <span className="text-[#0C3B2E]/55 block text-[10px]">VIEW DEVIATION</span>
                <strong className={isComparable ? 'text-[#6D9773]' : 'text-rose-700'}>
                  {cameraDeviation}°
                </strong>
              </div>
              <div>
                <span className="text-[#0C3B2E]/55 block text-[10px]">FPS</span>
                <strong className="text-[#0C3B2E]">120</strong>
              </div>
              <div>
                <span className="text-[#0C3B2E]/55 block text-[10px]">GATES PASSED</span>
                <strong className={isComparable ? 'text-[#6D9773]' : 'text-rose-700'}>
                  {isComparable ? '11 / 11' : '10 / 11 (BLOCKED)'}
                </strong>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 4-Layer Pipeline */}
      <section id="pipeline" className="max-w-7xl mx-auto px-6 py-20">
        <div className="flex flex-wrap items-end justify-between gap-4 mb-10">
          <div>
            <span className="font-cursive text-2xl text-[#BB8A52]">Strict separation of concerns</span>
            <h2 className="font-federant text-3xl sm:text-4xl text-[#0C3B2E] mt-1">
              Four Auditable Layers. Zero Black-Box Claims.
            </h2>
          </div>
          <span className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white border border-[#6D9773] text-xs font-bold text-[#0C3B2E]">
            <ShieldCheck className="w-4 h-4 text-[#6D9773]" />
            12/12 Automated Guardrail Tests Passing
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          {PIPELINE.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.step}
                className="bg-white rounded-2xl border-2 border-[#0C3B2E]/10 p-6 hover:border-[#6D9773] hover:-translate-y-1 transition-all duration-200"
              >
                <div className="flex items-center justify-between mb-4">
                  <div className="w-11 h-11 rounded-xl bg-[#0C3B2E] text-[#FFBA00] flex items-center justify-center">
                    <Icon className="w-5 h-5" />
                  </div>
                  <span className="font-federant text-xl text-[#BB8A52]">{item.step}</span>
                </div>
                <h3 className="font-federant text-2xl text-[#0C3B2E]">{item.title}</h3>
                <div className="text-xs font-bold text-[#6D9773] mt-0.5">{item.role}</div>
                <p className="text-sm text-[#0C3B2E]/75 mt-3 leading-relaxed">{item.desc}</p>
                <div className="mt-4 inline-block text-[11px] font-mono font-bold px-3 py-1 rounded-full bg-[#FFBA00]/25 text-[#0C3B2E] border border-[#FFBA00]">
                  {item.tag}
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Live FastAPI CMJ Calculator */}
      <section id="tools" className="bg-white border-y border-[#0C3B2E]/10 py-16">
        <div className="max-w-7xl mx-auto px-6 grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
          <div className="lg:col-span-5 space-y-2">
            <span className="font-cursive text-2xl text-[#BB8A52]">Live FastAPI Endpoint</span>
            <h2 className="font-federant text-3xl text-[#0C3B2E]">
              CMJ Flight-Time &amp; Uncertainty Calculator
            </h2>
            <p className="text-sm text-[#0C3B2E]/75">
              Calls <code className="font-mono">POST /tools/cmj-calculator</code> to show how frame rate drives two-frame timing uncertainty.
            </p>
          </div>

          <div className="lg:col-span-7 bg-[#FAF8F3] rounded-3xl border-2 border-[#0C3B2E]/15 p-6">
            <form onSubmit={runCalculator} className="grid grid-cols-1 sm:grid-cols-3 gap-4 items-end">
              <label className="block">
                <span className="text-xs font-bold text-[#0C3B2E]">Flight Time (sec)</span>
                <input
                  type="number"
                  step="0.01"
                  min="0.15"
                  max="1.2"
                  value={flightTime}
                  onChange={(e) => setFlightTime(e.target.value)}
                  className="mt-1 w-full rounded-xl border-2 border-[#0C3B2E]/15 bg-white px-3 py-2 text-sm font-mono"
                />
              </label>
              <label className="block">
                <span className="text-xs font-bold text-[#0C3B2E]">Frame Rate</span>
                <select
                  value={fps}
                  onChange={(e) => setFps(e.target.value)}
                  className="mt-1 w-full rounded-xl border-2 border-[#0C3B2E]/15 bg-white px-3 py-2 text-sm font-mono"
                >
                  <option value="30">30 fps (Fails Gate)</option>
                  <option value="60">60 fps (Pilot Min)</option>
                  <option value="120">120 fps (Preferred)</option>
                </select>
              </label>
              <button
                type="submit"
                disabled={calcLoading}
                className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-[#0C3B2E] text-[#FFBA00] text-sm font-bold hover:bg-[#6D9773] hover:text-white"
              >
                <Calculator className="w-4 h-4" />
                {calcLoading ? 'Computing...' : 'Compute'}
              </button>
            </form>

            {calcResult && (
              <div className="mt-4 p-4 rounded-2xl bg-white border border-[#6D9773] grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <div className="text-[10px] font-mono text-[#0C3B2E]/60">JUMP HEIGHT</div>
                  <div className="font-federant text-2xl">{calcResult.jump_height_cm} cm</div>
                </div>
                <div>
                  <div className="text-[10px] font-mono text-[#0C3B2E]/60">2-FRAME UNCERTAINTY</div>
                  <div className="font-federant text-2xl text-[#BB8A52]">±{calcResult.timing_uncertainty_cm} cm</div>
                </div>
                <div>
                  <div className="text-[10px] font-mono text-[#0C3B2E]/60">FPS GATE</div>
                  <span className="mt-1 inline-block text-xs font-bold px-2.5 py-0.5 rounded-full bg-[#6D9773] text-white">
                    {calcResult.fps_quality_status}
                  </span>
                </div>
              </div>
            )}
          </div>
        </div>
      </section>

      {/* Judge Q&A FAQ */}
      <section id="faq" className="max-w-4xl mx-auto px-6 py-20">
        <div className="text-center mb-10">
          <span className="font-cursive text-2xl text-[#BB8A52]">Transparent by design</span>
          <h2 className="font-federant text-3xl sm:text-4xl text-[#0C3B2E] mt-1">Judge Q&amp;A</h2>
        </div>

        <div className="space-y-3">
          {FAQS.map((item, idx) => {
            const open = openFaq === idx;
            return (
              <div key={item.q} className="rounded-2xl border-2 border-[#0C3B2E]/10 bg-white overflow-hidden">
                <button
                  onClick={() => setOpenFaq(open ? null : idx)}
                  className="w-full px-5 py-4 flex items-center justify-between text-left font-bold text-sm sm:text-base text-[#0C3B2E]"
                >
                  <span>{item.q}</span>
                  <ChevronDown className={`w-5 h-5 text-[#6D9773] transition-transform ${open ? 'rotate-180' : ''}`} />
                </button>
                {open && <div className="px-5 pb-4 text-sm text-[#0C3B2E]/75 leading-relaxed">{item.a}</div>}
              </div>
            );
          })}
        </div>
      </section>

      {/* Non-Medical Disclaimer Footer */}
      <footer className="bg-white border-t border-[#0C3B2E]/10 px-6 py-8">
        <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-4">
          <p className="text-xs text-[#0C3B2E]/65 max-w-2xl">
            <strong>AthleteLens AI</strong> is a coach-support measurement pilot. Not a medical device, injury predictor, 3D lab system, or coach-ranking tool.
          </p>
          <button
            onClick={onLaunchApp}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-[#FFBA00] text-[#0C3B2E] text-xs font-bold hover:bg-[#0C3B2E] hover:text-[#FFBA00]"
          >
            Open Coach Workspace <ArrowRight className="w-4 h-4" />
          </button>
        </div>
      </footer>
    </div>
  );
};

import type {
  Athlete,
  AthleteProgress,
  CoachAction,
  CoachProcessDashboard,
  FlagItem,
  GroundedReport,
  SessionRecord,
  TokenResponse,
} from './types';

export const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export interface ConsentRecord {
  id: string;
  subject_athlete_id: string;
  purpose: string;
  scope: string;
  guardian_verified: boolean;
  granted_at: string;
  withdrawn_at?: string | null;
}

export interface AuditEventItem {
  id: string;
  actor_id?: string | null;
  action: string;
  resource: string;
  timestamp: string;
  outcome: string;
}

export interface CMJCalcResult {
  flight_time_sec: number;
  fps: number;
  jump_height_cm: number;
  timing_uncertainty_cm: number;
  fps_quality_status: string;
  note: string;
}

export interface RubricSummary {
  rule_id: string;
  version: string;
  sport: string;
  movement: string;
  phase: string;
  required_view: string;
  metric_name: string;
  units: string;
  status: string;
  reference_source: string;
  reference_population: string;
  reviewed_by?: string | null;
  is_evaluable_for_judgement: boolean;
  tolerance: {
    lower?: number | null;
    upper?: number | null;
    measurement_uncertainty?: number | null;
  };
  quality_gate: Record<string, unknown>;
  coach_cue: string;
}

export interface AlertItem {
  alert_type: string;
  severity: string;
  athlete_id: string;
  pseudonym_id: string;
  session_id?: string | null;
  flag_id?: string | null;
  message: string;
  created_at: string;
}

class ApiClient {
  private token: string | null = null;

  setToken(token: string | null) {
    this.token = token;
  }

  private headers(): HeadersInit {
    const h: Record<string, string> = {};
    if (this.token) h['Authorization'] = `Bearer ${this.token}`;
    return h;
  }

  async login(email: string, password: string): Promise<TokenResponse> {
    const body = new URLSearchParams({ username: email, password });
    const res = await fetch(`${API_BASE}/auth/token`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body,
    });
    if (!res.ok) throw new Error('Invalid credentials');
    const data: TokenResponse = await res.json();
    this.token = data.access_token;
    return data;
  }

  async register(email: string, fullName: string, password: string): Promise<TokenResponse> {
    const res = await fetch(`${API_BASE}/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, full_name: fullName, password, role: 'coach' }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Registration failed');
    }
    const data: TokenResponse = await res.json();
    this.token = data.access_token;
    return data;
  }

  async listAthletes(): Promise<Athlete[]> {
    const res = await fetch(`${API_BASE}/athletes`, { headers: this.headers() });
    if (!res.ok) throw new Error('Failed to load athletes');
    return res.json();
  }

  async createAthlete(payload: {
    display_name: string;
    sport: string;
    age_category: string;
    training_age_years?: number;
    baseline_cmj_cm?: number;
  }): Promise<Athlete> {
    const res = await fetch(`${API_BASE}/athletes`, {
      method: 'POST',
      headers: { ...this.headers(), 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error('Failed to create athlete');
    return res.json();
  }

  async listConsents(athleteId: string): Promise<ConsentRecord[]> {
    const res = await fetch(`${API_BASE}/athletes/${athleteId}/consents`, { headers: this.headers() });
    if (!res.ok) throw new Error('Failed to load consents');
    return res.json();
  }

  async addConsent(
    athleteId: string,
    payload: { purpose: 'assessment' | 'research' | 'demo'; scope: string; guardian_verified: boolean },
  ): Promise<ConsentRecord> {
    const res = await fetch(`${API_BASE}/athletes/${athleteId}/consents`, {
      method: 'POST',
      headers: { ...this.headers(), 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error('Failed to record consent');
    return res.json();
  }

  async withdrawConsent(consentId: string): Promise<ConsentRecord> {
    const res = await fetch(`${API_BASE}/consents/${consentId}/withdraw`, {
      method: 'POST',
      headers: this.headers(),
    });
    if (!res.ok) throw new Error('Failed to withdraw consent');
    return res.json();
  }

  async listAuditEvents(limit = 15): Promise<AuditEventItem[]> {
    const res = await fetch(`${API_BASE}/audit-events?limit=${limit}`, { headers: this.headers() });
    if (!res.ok) throw new Error('Failed to load audit trail');
    return res.json();
  }

  async listRubrics(): Promise<RubricSummary[]> {
    const res = await fetch(`${API_BASE}/rubrics`, { headers: this.headers() });
    if (!res.ok) throw new Error('Failed to load rubrics');
    return res.json();
  }

  async listAlerts(): Promise<AlertItem[]> {
    const res = await fetch(`${API_BASE}/alerts`, { headers: this.headers() });
    if (!res.ok) throw new Error('Failed to load alerts');
    return res.json();
  }

  async calcCMJ(flightTimeSec: number, fps: number): Promise<CMJCalcResult> {
    const res = await fetch(`${API_BASE}/tools/cmj-calculator`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ flight_time_sec: flightTimeSec, fps }),
    });
    if (!res.ok) throw new Error('Calculation failed');
    return res.json();
  }

  async listSessions(athleteId: string): Promise<SessionRecord[]> {
    const res = await fetch(`${API_BASE}/sessions?athlete_id=${athleteId}`, {
      headers: this.headers(),
    });
    if (!res.ok) throw new Error('Failed to load sessions');
    return res.json();
  }

  async uploadSession(formData: FormData): Promise<SessionRecord> {
    const res = await fetch(`${API_BASE}/sessions`, {
      method: 'POST',
      headers: this.headers(),
      body: formData,
    });
    if (!res.ok) throw new Error('Video upload failed');
    return res.json();
  }

  async getAthleteProgress(athleteId: string): Promise<AthleteProgress> {
    const res = await fetch(`${API_BASE}/athletes/${athleteId}/progress`, {
      headers: this.headers(),
    });
    if (!res.ok) throw new Error('Failed to load athlete progress');
    return res.json();
  }

  async generateReport(sessionId: string, language: 'en' | 'hi' = 'en'): Promise<GroundedReport> {
    const res = await fetch(`${API_BASE}/sessions/${sessionId}/report`, {
      method: 'POST',
      headers: { ...this.headers(), 'Content-Type': 'application/json' },
      body: JSON.stringify({ language }),
    });
    if (!res.ok) throw new Error('Report generation failed');
    return res.json();
  }

  async listFlags(): Promise<FlagItem[]> {
    const res = await fetch(`${API_BASE}/flags`, { headers: this.headers() });
    if (!res.ok) throw new Error('Failed to load flags');
    return res.json();
  }

  async submitFlagAction(
    flagId: string,
    action: 'accept' | 'override' | 'dismiss' | 'request_rerecord',
    note: string,
  ): Promise<CoachAction> {
    const res = await fetch(`${API_BASE}/flags/${flagId}/action`, {
      method: 'POST',
      headers: { ...this.headers(), 'Content-Type': 'application/json' },
      body: JSON.stringify({ action, note }),
    });
    if (!res.ok) throw new Error('Failed to record coach action');
    return res.json();
  }

  async getCoachProcessDashboard(): Promise<CoachProcessDashboard> {
    const res = await fetch(`${API_BASE}/dashboard/coach-process`, {
      headers: this.headers(),
    });
    if (!res.ok) throw new Error('Failed to load coach process metrics');
    return res.json();
  }
}

export const api = new ApiClient();

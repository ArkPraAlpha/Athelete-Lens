export type QualityState =
  | 'within_protocol'
  | 'review_indicated'
  | 'insufficient_evidence'
  | 'not_comparable';

export interface TokenResponse {
  access_token: string;
  token_type: string;
  role: string;
  user_id: string;
  full_name: string;
}

export interface Athlete {
  id: string;
  pseudonym_id: string;
  display_name: string;
  sport: string;
  age_category: string;
  training_age_years?: number | null;
  baseline_cmj_cm?: number | null;
  baseline_date?: string | null;
  coach_id: string;
  context_metadata: Record<string, unknown>;
}

export interface MetricItem {
  id: string;
  metric_id: string;
  value?: number | null;
  units: string;
  uncertainty?: number | null;
  quality_status: string;
  algorithm_version: string;
  evidence_frames: number[];
}

export interface CoachAction {
  id: string;
  flag_id: string;
  coach_id: string;
  action: 'accept' | 'override' | 'dismiss' | 'request_rerecord';
  note?: string | null;
  created_at: string;
}

export interface FlagItem {
  id: string;
  session_id: string;
  metric_id: string;
  rubric_id: string;
  rubric_version: string;
  result: string;
  reason_codes: string[];
  evidence_frames: number[];
  coach_cue: string;
  status: string;
  created_at: string;
  actions: CoachAction[];
}

export interface SessionRecord {
  id: string;
  athlete_id: string;
  recorded_at: string;
  movement: string;
  protocol_version: string;
  status: string;
  quality_status?: string | null;
  quality_reasons: string[];
  capture_metadata: Record<string, unknown>;
  session_log: Record<string, unknown>;
  annotated_available: boolean;
  metrics: MetricItem[];
  flags: FlagItem[];
}

export interface ProgressPoint {
  session_id: string;
  recorded_at: string;
  protocol_version: string;
  surface?: string | null;
  camera_view?: string | null;
  value?: number | null;
  units: string;
  uncertainty?: number | null;
  quality_status: string;
  comparable_to_baseline: boolean;
  comparison_state: string;
  delta_from_previous?: number | null;
  delta_from_baseline?: number | null;
  non_comparable_reasons: string[];
}

export interface AthleteProgress {
  athlete_id: string;
  pseudonym_id: string;
  metric_id: string;
  baseline_value?: number | null;
  baseline_date?: string | null;
  typical_error_cm?: number | null;
  cv_percent?: number | null;
  swc_exploratory_cm?: number | null;
  rci_latest?: number | null;
  statistical_note: string;
  series: ProgressPoint[];
}

export interface CoachProcessDashboard {
  period_days: number;
  non_ranking_notice: string;
  assessment_coverage_numerator: number;
  assessment_coverage_denominator: number;
  assessment_coverage_rate?: number | null;
  median_cadence_days?: number | null;
  non_comparable_session_count: number;
  median_flag_turnaround_hours?: number | null;
  flag_turnaround_sample_count: number;
  unresolved_flag_count: number;
  session_log_completeness_rate?: number | null;
  missing_log_fields_breakdown: Record<string, number>;
  override_action_breakdown: Record<string, number>;
}

export interface GroundedReport {
  report_id: string;
  session_id: string;
  pseudonym_id: string;
  language: string;
  provider: string;
  model_version: string;
  verification_status: 'verified' | 'template_fallback';
  verification_issues: string[];
  rendered_summary: string;
  rendered_metric_notes: Record<string, string>;
  limitations_note: string;
  coach_follow_up_prompt: string;
  bound_metrics: {
    metric_id: string;
    value?: number | null;
    units: string;
    uncertainty?: number | null;
    quality_status: string;
    direction_label: string;
    formatted_display: string;
  }[];
  created_at: string;
}

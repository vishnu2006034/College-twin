import { api, type Page } from './api'

export type RiskPolicy = { history_days: number; horizon_days: number; minimum_observations: number; minimum_coverage: number; risk_threshold: number }
export type RiskModel = { model_version: string; artifact_sha256: string; available_from: string; policy: RiskPolicy; training_edition_id: string; training_edition_hash: string }
export type RiskStudent = { id: string; synthetic_label: string }
export type RiskOffering = { id: string; code: string; required_room_kind: string; start_date: string; end_date: string }
export type RiskPrediction = {
  status: 'eligible' | 'insufficient_data'; synthetic_data_only: true;
  edition_id: string; edition_hash: string; student_id: string; offering_id: string;
  cutoff: string; horizon_end: string; model_version: string; artifact_sha256: string;
  model_available_from: string; training_edition_id: string; training_edition_hash: string;
  policy: RiskPolicy; threshold: number; risk_probability: number | null; at_risk: boolean | null;
  features: { attendance_rate: number; observed_sessions: number; consecutive_absences: number; attendance_trend: number | null; coverage: number } | null;
  history_coverage: number | null; observed_sessions: number; expected_sessions: number; notice: string;
}
export type RiskQuery = { edition_id: string; student_id: string; offering_id: string; cutoff: string }
export type RiskClient = {
  model(): Promise<RiskModel>;
  students(edition: string, offset: number): Promise<Page<RiskStudent> & { edition_id: string }>;
  offerings(edition: string, student: string): Promise<{ edition_id: string; student_id: string; items: RiskOffering[] }>;
  predict(query: RiskQuery): Promise<RiskPrediction>;
}
export const riskClient: RiskClient = {
  model: () => api('/risk/model'),
  students: (edition, offset) => api(`/risk/students?${new URLSearchParams({ edition_id: edition, offset: String(offset), limit: '50' })}`),
  offerings: (edition, student) => api(`/risk/offerings?${new URLSearchParams({ edition_id: edition, student_id: student })}`),
  predict: query => api(`/risk/prediction?${new URLSearchParams(query)}`),
}

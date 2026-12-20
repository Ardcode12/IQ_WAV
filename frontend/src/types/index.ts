// ─── Auth ────────────────────────────────────────────────────────────────────
export interface User {
  id: string;
  email: string;
  created_at: string;
}

export interface Token {
  access_token: string;
  token_type: string;
}

// ─── Projects ────────────────────────────────────────────────────────────────
export type FileType = 'wav' | 'iq' | 'unknown';
export type JobStatus = 'queued' | 'processing' | 'complete' | 'failed';
export type JobStage = 'detect' | 'demod' | 'identify' | 'deinterleave' | 'fec' | 'correlate';

export interface ProjectSummary {
  id: string;
  name: string;
  source_filename: string;
  file_type: FileType;
  file_size_bytes: number | null;
  known_center_freq: number | null;
  known_sample_rate: number | null;
  created_at: string;
  latest_job_status: JobStatus | null;
  detected_modulation: string | null;
}

export interface Project {
  id: string;
  user_id: string;
  name: string;
  source_filename: string;
  stored_filename: string;
  file_type: FileType;
  file_size_bytes: number | null;
  known_center_freq: number | null;
  known_sample_rate: number | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface ProjectCreate {
  name: string;
  known_center_freq?: number;
  known_sample_rate?: number;
  notes?: string;
}

// ─── Jobs ─────────────────────────────────────────────────────────────────────
export interface Job {
  id: string;
  project_id: string;
  stage: JobStage;
  status: JobStatus;
  progress: number;
  celery_task_id: string | null;
  error_message: string | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
}

// ─── Detected Parameters ──────────────────────────────────────────────────────
export interface ModulationCandidate {
  name: string;
  confidence: number;
}

export interface DetectedParameters {
  id: string;
  project_id: string;
  sample_rate_estimate: number | null;
  modulation_type: string | null;
  modulation_confidence: number | null;
  modulation_candidates: string | null; // JSON string
  fec_type: string | null;
  fec_confidence: number | null;
  interleaving_type: string | null;
  interleaving_confidence: number | null;
  snr_db: number | null;
  center_freq_estimate: number | null;
  signal_bandwidth: number | null;
  symbol_rate: number | null;
  updated_at: string;
}

// ─── V3 Machine-Learning Modulation Classifier ───────────────────────────────
export type ConfidenceLevel = 'high' | 'medium' | 'low';

export interface MlModelInfo {
  path: string | null;
  device: string;
  classes: string[];
  best_val_accuracy: number | null;
  loaded: boolean;
  error: string | null;
}

export interface MlPrediction {
  modulation: string;
  predicted_class: string;
  confidence: number;
  confidence_level: ConfidenceLevel;
  probabilities: Record<string, number>;
  windows_analyzed: number;
  model: MlModelInfo;
  error?: string;
}

// ─── FEC / Interleaving identification (candidate testing) ───────────────────
export interface IdentificationScore {
  interleaving: string;
  interleaving_params: Record<string, unknown>;
  fec: string;
  fec_params: Record<string, unknown>;
  score: number;
}

export interface SignalIdentification {
  found: boolean;
  reason?: string;
  fec: { type: string; confidence: number; params: Record<string, unknown>; desc?: string };
  interleaving: { type: string; confidence: number; params: Record<string, unknown> };
  payload: { found: boolean; text: string; score: number; bit_count: number };
  candidates: IdentificationScore[];
}

// ─── Analysis Results ─────────────────────────────────────────────────────────
export interface AnalysisResult {
  id: string;
  project_id: string;
  stage: string;
  result_data: Record<string, unknown> | null;
  artifact_path: string | null;
  created_at: string;
}

// ─── Spectrogram / Plot Data ──────────────────────────────────────────────────
export interface SpectrogramData {
  psd_freqs: number[];
  psd_powers: number[];
  spectrogram_times: number[];
  spectrogram_freqs: number[];
  spectrogram_matrix: number[][];
  modulation_type: string;
  modulation_confidence: number;
  snr_db: number;
  signal_bandwidth: number;
  symbol_rate: number;
}

export interface ConstellationPoint {
  i: number;
  q: number;
}

// ─── Demod / Pipeline Requests ────────────────────────────────────────────────
export interface DemodRequest {
  modulation_type: string;
  sample_rate?: number;
  symbol_rate?: number;
  carrier_freq?: number;
  deviation?: number;
}

export interface DeinterleaveRequest {
  scheme: string;
  rows?: number;
  cols?: number;
  depth?: number;
  period?: number;
  seed?: number;
  length?: number;
}

export interface FECDecodeRequest {
  scheme: string;
  constraint_length?: number;
  polynomials?: number[];
  rs_n?: number;
  rs_k?: number;
}

export interface CorrelateRequest {
  sync_word_ids?: string[];
  custom_patterns?: string[];
  threshold?: number;
}

// ─── Sync Words ───────────────────────────────────────────────────────────────
export interface SyncWord {
  id: string;
  user_id: string | null;
  name: string;
  bit_pattern: string;
  description: string | null;
  created_at: string;
}

// ─── WebSocket Messages ───────────────────────────────────────────────────────
export interface WsProgressMessage {
  type: 'progress' | 'complete' | 'error' | 'status' | 'ping';
  job_id?: string;
  progress?: number;
  stage?: string;
  status?: string;
  message?: string;
  result?: Record<string, unknown>;
}

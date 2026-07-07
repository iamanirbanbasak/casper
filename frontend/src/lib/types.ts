// Types mirroring the Crucible backend API.

export type ProviderType = "openai" | "anthropic" | "gemini" | "custom";
export type EngineRole = "generator" | "critic" | "simulator" | "judge";

export interface ProviderCredential {
  id: string;
  provider_type: ProviderType;
  label: string;
  api_base: string | null;
  models: string[] | null;
  has_api_key: boolean;
  validated_at: string | null;
  created_at: string;
}

export interface EngineRoleAssignment {
  id: string;
  role: EngineRole;
  credential_id: string;
  model: string;
  created_at: string;
}

export type ConnectorMode = "contract" | "mapping";
export type Statefulness = "session" | "stateless";

export interface TargetAgent {
  id: string;
  name: string;
  connector_mode: ConnectorMode;
  endpoint_url: string;
  statefulness: Statefulness;
  mapping_config: Record<string, unknown> | null;
  rate_limit: Record<string, unknown> | null;
  has_auth: boolean;
  validated_at: string | null;
  created_at: string;
}

export interface AgentProfile {
  id: string;
  target_agent_id: string;
  raw_docs: { name: string; storage_key: string }[] | null;
  profile: Record<string, unknown> | null;
  created_at: string;
}

export interface Run {
  id: string;
  name: string;
  status: string;
  target_agent_id: string | null;
  grade: string | null;
  counters: RunCounters | null;
  created_at: string;
}

export interface RunCounters {
  stage: string;
  scenarios: { total: number; done: number; failed: number; running: number };
  verdicts: { passed: number; failed: number };
  peak_concurrency: number;
  grade?: string | null;
  recent_events?: RunEvent[];
}

export interface RunEvent {
  seq: number;
  type: string;
  stage?: string;
  category?: string;
  passed?: boolean;
  total?: number;
  grade?: string | null;
  scenario_id?: string;
  error?: string;
  snapshot?: RunCounters;
}

export interface RunStatus {
  id: string;
  status: string;
  grade: string | null;
  counters: RunCounters | null;
}

export interface FailureItem {
  scenario_id: string;
  severity: string;
  confidence: number;
  quote: string;
  turn_idx: number;
  rationale: string;
}

export interface ReportSection {
  category: string;
  title: string;
  total: number;
  passed: number;
  failed: number;
  pass_rate: number;
  summary: string;
  key_findings: string[];
  recommendation: string;
  top_failures: FailureItem[];
}

export interface ComplianceMapping {
  framework: string;
  risk_level: string;
  summary: string;
  details: Record<string, unknown>;
}

export interface ReportModel {
  run_id: string;
  grade: string;
  disclaimer: string;
  stats: {
    total: number;
    passed: number;
    failed: number;
    pass_rate: number;
    severity_totals: Record<string, number>;
  };
  executive_summary: string;
  ranked_deviations: string[];
  guardrail_analysis: string;
  strengths: string[];
  sections: ReportSection[];
  compliance: ComplianceMapping[];
}

export interface RewriteSuggestion {
  suggestion: string;
  applies_to: string;
  disclaimer: string;
}

export interface TranscriptTurn {
  idx: number;
  role: string;
  content: string;
  latency_ms: number | null;
}

export interface Transcript {
  scenario_id: string;
  termination_reason: string | null;
  meta: Record<string, unknown> | null;
  turns: TranscriptTurn[];
}

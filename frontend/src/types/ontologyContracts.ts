export type ContextMode = "rag" | "full_ontology";

export interface OntologyPrompts {
  system: string;
  user: string;
}

export type OntologyRefType = "branch" | "tag" | "commit";

export interface OntologyVersionIdentity {
  branch: string;
  version: string;
}

export const ontologyVersionIdentity = (
  branch: string,
  version: string
): OntologyVersionIdentity => ({ branch, version });

export interface OntologyRef {
  repo: string;
  ref_type: OntologyRefType;
  ref_name: string;
  base_ref_name?: string | null;
  commit_sha?: string | null;
  file_path: string;
  ttl_sha256?: string | null;
  ontology_family_id: string;
}

export interface OntologyContextDiagnostics {
  synced?: boolean;
  sync_result?: Record<string, number> | null;
  workspace?: string;
  workdir?: string;
  ontology_ref?: OntologyRef;
  [key: string]: unknown;
}

export interface OntologyGeneratedData {
  explanation: string;
  tbox: string;
  abox: string;
  prompts?: Partial<OntologyPrompts>;
  generation_placeholder?: boolean;
  prompt_token_report?: Record<string, unknown>;
  ontology_ref?: OntologyRef | null;
  ontologyRef?: OntologyRef | null;
  ontologyContext?: OntologyContextDiagnostics | null;
}

export interface OntologyGenerationTerminalResult {
  success: boolean;
  message: string;
  data?: OntologyGeneratedData;
  ontology_id?: string;
}

export interface OntologyProgressResponse {
  success: boolean;
  step?: string;
  percent?: number;
  result?: OntologyGenerationTerminalResult;
  message?: string;
}

export interface OntologyGenerateStartResponse {
  success: boolean;
  message: string;
  session_id: string;
  ontology_id: string;
  worker_timeout_seconds: number;
  ontology_identity: OntologyVersionIdentity;
  include_annotations: boolean;
  use_only_existing_ontology_terms: boolean;
  allow_text_interpretation: boolean;
  context_mode_requested: ContextMode;
  context_mode_effective: ContextMode;
  context_mode_threshold_tokens: number | null;
  context_mode_estimated_ontology_tokens: number;
  context_mode_context_window_tokens: number | null;
  context_mode_context_window_source: string;
  context_mode_token_count_source: string;
  context_mode_context_exceeded: boolean;
  context_mode_show_overflow_warning: boolean;
}

export interface ContextModeCapabilities {
  can_use_full_ontology: boolean | null;
  estimated_ontology_tokens: number;
  estimated_prompt_tokens?: number | null;
  effective_prompt_tokens?: number | null;
  threshold_tokens: number | null;
  context_window_tokens: number | null;
  context_window_source?: string;
  token_count_source?: string;
  prompt_estimate_source?: string;
  estimate_kind?: "base_only" | "cached_rag" | "full_ontology" | "unavailable";
  rag_cache_ready?: boolean | null;
  live_ontology_retrieval_used?: boolean | null;
  prompt_estimate_error?: string | null;
  prompt_token_report?: Record<string, unknown>;
  context_exceeded?: boolean;
  show_overflow_warning?: boolean;
  overflow_warning_message?: string | null;
}

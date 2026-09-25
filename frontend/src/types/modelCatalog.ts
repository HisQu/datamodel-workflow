export interface ModelCatalogEntry {
  input_name: string;
  display_name: string;
  provider: string;
  provider_model_id: string;
  connection_id: string;
  connection_label?: string | null;
  context_window_tokens: number | null;
  max_output_tokens: number | null;
  supports_tools: boolean | null;
  capability_source: string;
  is_available: boolean | null;
}

/** A UI-only identity; request routing always uses the selected catalogue entry. */
export function modelOptionKey(model: ModelCatalogEntry): string {
  return JSON.stringify([model.connection_id, model.provider, model.provider_model_id]);
}

export interface ModelSelection { provider: string; model: string; connection_id: string }

export interface ModelCatalogResponse {
  success: boolean;
  message?: string;
  use_case?: string;
  default_model?: string | null;
  default_provider?: string | null;
  models: ModelCatalogEntry[];
  provider_status?: Record<string, { status: "available" | "not_configured" | "unavailable"; error?: string }>;
  connection_status?: Record<string, { status: "available" | "not_configured" | "unavailable"; error?: string }>;
}

export interface ModelCatalogEntry {
  input_name: string;
  display_name: string;
  provider: "openai" | "google";
  provider_model_id: string;
  context_window_tokens: number | null;
  max_output_tokens: number | null;
  supports_tools: boolean | null;
  capability_source: string;
  is_available: boolean | null;
}

export interface ModelCatalogResponse {
  success: boolean;
  message?: string;
  use_case?: string;
  default_model?: string | null;
  models: ModelCatalogEntry[];
}

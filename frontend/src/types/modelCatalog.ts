import type { components } from "../threads/api.generated";

export interface ModelCatalogEntry {
  input_name: string;
  display_name: string;
  provider: ModelSelection["provider"];
  provider_model_id: string;
  connection_id: string;
  connection_mode?: "api" | "local";
  connection_label?: string | null;
  context_window_tokens: number | null;
  max_output_tokens: number | null;
  supports_tools: boolean | null;
  capability_source: string;
  is_available: boolean | null;
}

/** A UI-only identity; mode is explicit even for legacy API catalogue rows. */
export function modelOptionKey(model: ModelCatalogEntry): string {
  return JSON.stringify([model.connection_mode ?? "api", model.connection_id,
    model.provider, model.provider_model_id]);
}

export type ModelSelection = components["schemas"]["CompletionSelection"];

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

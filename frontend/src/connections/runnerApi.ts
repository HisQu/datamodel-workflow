import { ApiClient, FetchJSON } from "../api/client";
import { apiUrl } from "../config/api";

export interface RunnerProviderObservation {
  provider: "openai" | "google" | "anthropic";
  installed: boolean;
  auth_state: "unknown" | "signed_out" | "signed_in";
  auth_mode: "unknown" | "subscription" | "api_key";
  cli_version: string | null;
  capability_state: "unverified" | "ready" | "blocked";
  reason_code: string;
  models: Array<{ id: string; label: string }>;
  ready: boolean;
}

export interface PersonalRunner {
  id: string;
  label: string;
  status: "active" | "revoked";
  online: boolean;
  ready: boolean;
  created_at: string;
  last_seen_at: string | null;
  revoked_at: string | null;
  reported_providers: RunnerProviderObservation[];
}

export interface RunnerPairing {
  code: string;
  expires_at: string;
}
export interface RunnerPage { items: PersonalRunner[]; next_cursor: string | null }
const listPath = (after?: string) => `/api/runners?${new URLSearchParams({
  ...(after ? { after } : {}), limit: "100",
})}`;

export const listRunners = (api: ApiClient, after?: string) => api.get<RunnerPage>(listPath(after));

export const createRunnerApi = (fetchJSON: FetchJSON) => ({
  list: (after?: string) => fetchJSON<RunnerPage>(apiUrl(listPath(after))),
  pair: () => fetchJSON<RunnerPairing>(apiUrl("/api/runners/pairings"), { method: "POST" }),
  revoke: (id: string) => fetchJSON<void>(apiUrl(`/api/runners/${encodeURIComponent(id)}`), { method: "DELETE" }),
});

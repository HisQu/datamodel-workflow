import { ApiClient, FetchJSON } from "../api/client";
import { apiUrl } from "../config/api";

export type ConnectionProvider = "openai" | "google" | "kisski" | "anthropic";
export interface PersonalConnection {
  id: string;
  provider: ConnectionProvider;
  label: string;
  status: "active" | "revoked";
  created_at: string;
  revoked_at: string | null;
}
export interface ConnectionTestResult {
  status: "available" | "unavailable";
  model_count: number | null;
  checked_at: string;
}
export interface ConnectionPage { items: PersonalConnection[]; next_cursor: string | null }
export interface ConnectionUsagePolicy {
  max_calls: number;
  max_estimated_tokens: number;
  max_output_tokens: number;
}
export interface ConnectionUsageSummary {
  policy: ConnectionUsagePolicy | null;
  policy_version: number;
  reserved_calls: number;
  completed_calls: number;
  pending_calls: number;
  unknown_calls: number;
  guard_tokens: number;
  reported_input_tokens: number | null;
  reported_output_tokens: number | null;
  reported_cached_input_tokens: number | null;
  reported_input_calls: number;
  reported_output_calls: number;
  reported_cached_input_calls: number;
  source: "local_provider_response";
  observed_at: string | null;
  provider_quota_remaining: null;
  provider_cost: null;
}

const segment = (id: string) => encodeURIComponent(id);
const jsonHeaders = { "Content-Type": "application/json" };
const listPath = (after?: string, status?: "active") =>
  `/api/connections?${new URLSearchParams({ ...(after ? { after } : {}),
    ...(status ? { status } : {}), limit: "100" })}`;

export const listConnections = (api: ApiClient, after?: string, status?: "active") =>
  api.get<ConnectionPage>(listPath(after, status));

export const createConnectionApi = (fetchJSON: FetchJSON) => ({
  list: (after?: string, status?: "active") => fetchJSON<ConnectionPage>(
    apiUrl(listPath(after, status))),
  create: (body: { provider: ConnectionProvider; label: string; api_key: string }) =>
    fetchJSON<PersonalConnection>(apiUrl("/api/connections"), {
      method: "POST", headers: jsonHeaders, body: JSON.stringify(body),
    }),
  test: (id: string) => fetchJSON<ConnectionTestResult>(apiUrl(`/api/connections/${segment(id)}/test`), {
    method: "POST", headers: jsonHeaders, body: "{}",
  }),
  revoke: (id: string) => fetchJSON<void>(apiUrl(`/api/connections/${segment(id)}`), { method: "DELETE" }),
  usage: (id: string) => fetchJSON<ConnectionUsageSummary>(apiUrl(`/api/connections/${segment(id)}/usage`)),
  setUsagePolicy: (id: string, body: ConnectionUsagePolicy & { expected_version: number }) =>
    fetchJSON<ConnectionUsageSummary>(apiUrl(`/api/connections/${segment(id)}/usage-policy`), {
      method: "PUT", headers: jsonHeaders, body: JSON.stringify(body),
    }),
});

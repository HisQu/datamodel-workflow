import { ApiClient, FetchJSON } from "../api/client";
import { apiUrl } from "../config/api";
import type { components } from "../threads/api.generated";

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
export type ConnectionUsagePolicy = components["schemas"]["UsagePolicy"];
export type ConnectionUsageSummary = components["schemas"]["UsageSummary"];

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

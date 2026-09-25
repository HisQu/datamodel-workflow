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
});

import type { SourceConnection } from "./sourceConnectionsApi";
import type { ThreadState } from "../../../api/threads/threadDecoders";

export type UpdateStatus = "up_to_date" | "update_available" | "pending" | "waiting_for_host" | "running" | "proposed" | "failed";

export interface UpdateThread {
  readonly state: ThreadState;
  readonly connectorOnline: boolean;
}

/** Only the request for the current upstream describes this update; older runs are history. */
export function latestUpdateRequest(connection: SourceConnection) {
  return connection.requests.find((request) => request.newCommit === connection.upstream) ?? null;
}

export function connectionStatus(connection: SourceConnection, thread: UpdateThread | null): UpdateStatus {
  const partial = connection.importedSelection != null;
  if (connection.upstream === null || (connection.upstream === connection.imported && !partial)) return "up_to_date";
  const request = latestUpdateRequest(connection);
  if (request === null) return partial || connection.policy === "on_demand" ? "update_available" : "pending";
  if (request.state === "pending") return "pending";
  if (request.state === "failed" || request.state === "proposed") return request.state;
  if (thread?.state === "closed") return "failed";
  if (thread?.state === "live") return "running";
  if (thread?.state === "saved" && !thread.connectorOnline) return "waiting_for_host";
  return "pending";
}

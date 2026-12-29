import type { SourceConnection } from "./sourceConnectionsApi";
import type { ThreadState } from "../../../api/threads/threadDecoders";
import type { ThreadDisplayStatus } from "../../threads/status/threadStatus";

export type UpdateStatus =
  | "up_to_date"
  | "update_available"
  | "pending"
  | "started"
  | "waiting_for_host"
  | "waiting_for_approval"
  | "running"
  | "waiting_for_you"
  | "proposed"
  | "failed"
  | "fetching"
  | "fetch_failed";

export interface UpdateThread {
  /** The update Thread's one status, as the Thread list shows it: a failed step or a waiting human step counts. */
  readonly status: ThreadDisplayStatus;
  /** Whether it is connected to its host's PC, which its status doesn't say. */
  readonly threadState: ThreadState;
  readonly connectorOnline: boolean;
}

/** Nothing runs in it now: running while connected, else waiting for its host's PC. */
const idle = (thread: UpdateThread): UpdateStatus =>
  thread.threadState === "live" ? "running" : thread.connectorOnline ? "pending" : "waiting_for_host";

/** Whether "Update now" asks for something: nothing requested yet, or a failed request or fetch again. */
export function mayRequestUpdate(connection: SourceConnection, status: UpdateStatus): boolean {
  return (
    status === "update_available" ||
    status === "up_to_date" ||
    status === "fetch_failed" ||
    latestUpdateRequest(connection)?.state === "failed"
  );
}

/** Only the request for the current upstream describes this update; older runs are history. */
export function latestUpdateRequest(connection: SourceConnection) {
  return connection.requests.find((request) => request.newCommit === connection.upstream) ?? null;
}

/** The server's connection state, told more exactly: who an available update waits for, and how its Run stands. */
export function connectionStatus(connection: SourceConnection, thread: UpdateThread | null): UpdateStatus {
  switch (connection.state) {
    case "up_to_date":
    case "fetching":
    case "fetch_failed":
      return connection.state;
    case "update_available": {
      // An automatic connection's new head waits for the server's sweep, not for a person.
      const waitsForPerson =
        connection.importedSelection != null ||
        connection.policy === "on_demand" ||
        connection.available === connection.upstream;
      return waitsForPerson ? "update_available" : "pending";
    }
    case "update_pending":
      return "pending";
    case "update_failed":
      return "failed";
    case "update_running": {
      const recorded = latestUpdateRequest(connection)?.state;
      if (recorded === "proposed") return "proposed";
      // Its Run says no more, such as to someone who can't open it: what was recorded stands.
      return thread === null && recorded === "started" ? "started" : runStatus(thread);
    }
  }
}

function runStatus(thread: UpdateThread | null): UpdateStatus {
  switch (thread?.status) {
    case "closed":
    case "failed":
      return "failed";
    case "input":
      return "waiting_for_you";
    case "working":
    case "waiting":
      return "running";
    case "approval":
      return "waiting_for_approval";
    case "offline":
    case "ready":
    case "done":
      return idle(thread);
    case undefined:
      return "pending";
  }
}

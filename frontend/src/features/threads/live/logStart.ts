import type { LiveConnectionState } from "./liveConnection";
import type { LiveThreadSnapshot } from "./threadLiveClient";

/** What a Run's log shows before its first entries: still loading, or the log itself. */
export type LogStart = "loading" | "noConnection" | "started";

/** Whether a Run's log has started: entries came, or the server answered its subscription. */
export function logStartOf(snapshot: LiveThreadSnapshot | undefined, _connection: LiveConnectionState): LogStart {
  if (snapshot === undefined || (snapshot.log.entries.length === 0 && snapshot.delivery === "subscribing")) return "loading";
  return "started";
}

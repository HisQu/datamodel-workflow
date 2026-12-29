import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLoad } from "../../../shared/loading/useLoad";
import { useRefreshWhileVisible } from "../../../shared/loading/useRefreshWhileVisible";
import { connectionStatus, latestUpdateRequest } from "../connections/connectionState";
import { listSourceConnections } from "../connections/sourceConnectionsApi";
import ImportRunLine from "./ImportRunLine";
import { useHandOver } from "./useHandOver";

/** How often the form looks whether the import's Thread has started. */
const POLL_MILLISECONDS = 3000;

/**
 * A Cloud import as a Workflow run (F16): waits for the Thread the source's connection starts
 * for the commit the server's first fetch brings, so the preparation turns into that Thread
 * (`useHandOver`) instead of making a second one (WA-12). An
 * upload's answer names its Run (M2-2); only one the server could not start yet is followed
 * here, by its `commit`. Without one it follows the connection's newest request. With
 * `firstFetch` it watches the server's first fetch and says how it ended:
 * `asked` when the server answered the ask, so a connection that is no longer fetching and has
 * no commit found none; `unanswered` when no answer came, so the wait ends once a read made
 * `patienceMinutes` after the start still finds no commit on the source branch.
 */
export default function ImportRunStatus({
  projectId,
  sourceId,
  connectionId,
  commit = null,
  onStarted,
  firstFetch = null,
  patienceMinutes = 0,
}: {
  projectId: string;
  sourceId: string;
  /** The connection the import's answer named: a source has one for each corpus it feeds. */
  connectionId: string;
  commit?: string | null;
  onStarted?: (threadId: string) => void;
  firstFetch?: "asked" | "unanswered" | null;
  patienceMinutes?: number;
}) {
  const { t } = useTranslation();
  // Each read keeps the time it started, so neither a value kept while the page was hidden nor a read begun before the deadline ends the wait.
  const load = useCallback(
    (signal: AbortSignal) => {
      const readAt = Date.now();
      return listSourceConnections(projectId, signal, sourceId).then((views) => ({ views, readAt }));
    },
    [projectId, sourceId],
  );
  const { state, refresh } = useLoad(load);
  const [watchedSince] = useState(() => Date.now());
  const read = state.status === "loaded" ? state.value : null;
  const view = read?.views.find((candidate) => candidate.connection.connectionId === connectionId) ?? null;
  const awaiting = firstFetch !== null && read !== null && view?.connection.upstream == null;
  const fetchState = awaiting ? (view?.connection.state ?? null) : null;
  const ended =
    fetchState === "fetch_failed"
      ? "fetchFailed"
      : fetchState === "up_to_date" && firstFetch === "asked"
        ? "empty"
        : null;
  const request =
    view === null
      ? null
      : commit === null
        ? latestUpdateRequest(view.connection)
        : (view.connection.requests.find((candidate) => candidate.newCommit === commit) ?? null);
  // A request asked again names its failed Run until a new one starts.
  const thread = request === null || request.state === "pending" ? null : request.thread;
  const overdue =
    awaiting &&
    firstFetch === "unanswered" &&
    ended === null &&
    fetchState !== "fetching" &&
    read.readAt >= watchedSince + patienceMinutes * 60_000;
  // While a fetch is watched, a failed read is tried again: the connection that lost the update's answer may be back.
  const settled =
    (state.status === "failed" && firstFetch === null) ||
    thread !== null ||
    request?.state === "failed" ||
    overdue ||
    ended !== null;
  useRefreshWhileVisible(refresh, settled ? null : POLL_MILLISECONDS);
  // Only a start hands over; a wait that ended without one hands nothing over later. The list read the newest start.
  const isStart = request?.state === "started";
  const isRead = isStart && view !== null && request === latestUpdateRequest(view.connection);
  const run = useHandOver({
    request: `${connectionId} ${commit ?? ""}`,
    threadId: thread,
    isStart,
    check: thread === null && settled ? "ended" : isRead ? view.runCheck : undefined,
    onStarted,
  });

  if (view === null || request === null || thread === null) {
    const waiting =
      state.status === "failed"
        ? "unknown"
        : request?.state === "failed"
          ? "failed"
          : (ended ?? (overdue ? "overdue" : awaiting ? "fetching" : "starting"));
    const failure = ended === "fetchFailed" ? (view?.connection.fetchFailure ?? null) : null;
    return (
      <p role="status" className="app-help-text">
        {t(`sources.import.run.${waiting}`, { minutes: patienceMinutes })}
        {failure === null ? null : <> {t(`sources.connections.fetchFailures.${failure}`)}</>}
      </p>
    );
  }
  const status =
    commit === null || request.newCommit === view.connection.upstream
      ? connectionStatus(view.connection, view.thread)
      : null;
  return (
    <ImportRunLine threadId={thread} run={run}>
      {status === null ? null : <span className="app-text-muted"> · {t(`sources.connections.states.${status}`)}</span>}
    </ImportRunLine>
  );
}

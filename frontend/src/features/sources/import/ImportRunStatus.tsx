import { WorkspaceLink } from "../../../shell/workspace";
import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLoad } from "../../../shared/loading/useLoad";
import { useRefreshWhileVisible } from "../../../shared/loading/useRefreshWhileVisible";
import { appPaths } from "../../../shared/routing/appPaths";
import { connectionStatus, latestUpdateRequest } from "../connections/connectionState";
import { listSourceConnections } from "../connections/sourceConnectionsApi";

/** How often the form looks whether the import's Thread has started. */
const POLL_MILLISECONDS = 3000;

/**
 * The import as a Workflow run (F16): waits for the Thread the source's connection starts
 * for the new commit, and hands it to `onStarted` as soon as it exists, so the preparation
 * turns into that Thread instead of making a second one (WA-12). Without `onStarted` it only
 * shows the Run and links to it. `commit` `null` follows the connection's newest request, as
 * after a Cloud repository's first fetch or an upload of files the source held already. With
 * `patienceMinutes` it watches a fetch whose answer never arrived: the wait ends once a read
 * made that long after the start still finds no commit on the source branch.
 */
export default function ImportRunStatus({ projectId, sourceId, commit, onStarted, patienceMinutes = null }: { projectId: string; sourceId: string; commit: string | null; onStarted?: (threadId: string) => void; patienceMinutes?: number | null }) {
  const { t } = useTranslation();
  // Each read keeps the time it started, so neither a value kept while the page was hidden nor a read begun before the deadline ends the wait.
  const load = useCallback((signal: AbortSignal) => {
    const readAt = Date.now();
    return listSourceConnections(projectId, signal).then((views) => ({ views, readAt }));
  }, [projectId]);
  const { state, refresh } = useLoad(load);
  const [watchedSince] = useState(() => Date.now());
  const read = state.status === "loaded" ? state.value : null;
  const view = read?.views.find((candidate) => candidate.connection.sourceId === sourceId) ?? null;
  const fetching = patienceMinutes !== null && read !== null && view?.connection.upstream == null;
  const request = view === null ? null : commit === null ? latestUpdateRequest(view.connection) : view.connection.requests.find((candidate) => candidate.newCommit === commit) ?? null;
  // A request asked again names its failed Run until a new one starts.
  const thread = request === null || request.state === "pending" ? null : request.thread;
  const overdue = fetching && read.readAt >= watchedSince + patienceMinutes * 60_000;
  // While a fetch is watched, a failed read is tried again: the connection that lost the update's answer may be back.
  const settled = (state.status === "failed" && patienceMinutes === null) || thread !== null || request?.state === "failed" || overdue;
  useRefreshWhileVisible(refresh, settled ? null : POLL_MILLISECONDS);
  // Once per Thread: the caller may pass a new handler with each render.
  const handedOver = useRef<string | null>(null);
  useEffect(() => {
    if (onStarted !== undefined && thread !== null && handedOver.current !== thread) {
      handedOver.current = thread;
      onStarted(thread);
    }
  }, [thread, onStarted]);

  if (view === null || request === null || thread === null) {
    const waiting = state.status === "failed" ? "unknown" : request?.state === "failed" ? "failed" : overdue ? "overdue" : fetching ? "fetching" : "starting";
    return <p role="status" className="app-help-text">{t(`sources.import.run.${waiting}`, { minutes: patienceMinutes })}</p>;
  }
  const status = commit === null || request.newCommit === view.connection.upstream ? connectionStatus(view.connection, view.thread) : null;
  return (
    <p role="status">
      {t("sources.import.run.started")}{" "}
      <WorkspaceLink className="app-link font-medium underline" route={appPaths.thread(thread)}>{t("sources.import.run.open")}</WorkspaceLink>
      {status === null ? null : <span className="app-text-muted"> · {t(`sources.connections.states.${status}`)}</span>}
    </p>
  );
}

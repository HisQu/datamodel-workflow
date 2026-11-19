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
 * `patienceMinutes`, a source branch still without a commit after that long ends the wait.
 */
export default function ImportRunStatus({ projectId, sourceId, commit, onStarted, patienceMinutes = null }: { projectId: string; sourceId: string; commit: string | null; onStarted?: (threadId: string) => void; patienceMinutes?: number | null }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listSourceConnections(projectId, signal), [projectId]);
  const { state, refresh } = useLoad(load);
  const [patienceOver, setPatienceOver] = useState(false);
  useEffect(() => {
    if (patienceMinutes === null) return undefined;
    const timer = window.setTimeout(() => { setPatienceOver(true); }, patienceMinutes * 60_000);
    return () => { window.clearTimeout(timer); };
  }, [patienceMinutes]);
  const view = state.status === "loaded" ? state.value.find((candidate) => candidate.connection.sourceId === sourceId) ?? null : null;
  const fetching = view !== null && view.connection.upstream === null;
  const request = view === null ? null : commit === null ? latestUpdateRequest(view.connection) : view.connection.requests.find((candidate) => candidate.newCommit === commit) ?? null;
  // A request asked again names its failed Run until a new one starts.
  const thread = request === null || request.state === "pending" ? null : request.thread;
  const overdue = patienceOver && (view === null || fetching);
  const settled = state.status === "failed" || thread !== null || request?.state === "failed" || overdue;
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

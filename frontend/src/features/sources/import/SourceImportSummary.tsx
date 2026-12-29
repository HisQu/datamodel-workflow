import { useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import type { ImportedSource, SourceUpload } from "../../../api/content/hostingApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import type { UiError } from "../../../errors/uiError";
import { shortReference } from "../../../shared/references/shortReferences";
import { appPaths } from "../../../shared/routing/appPaths";
import { WorkspaceLink } from "../../../shell/workspace";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import ImportRunStatus from "./ImportRunStatus";

/** What the update request answered: the fetch is `asked`; `pending` when no answer arrived, so it may be asked all the same. */
export type FirstFetch = { readonly kind: "asked" | "pending" } | { readonly kind: "failed"; readonly error: UiError };

/** What an import through a source did: the commit that arrived, and the Thread that runs its import Workflow. */
export type SourceImportOutcome =
  | { readonly kind: "upload"; readonly corpusName: string; readonly upload: SourceUpload }
  | {
      readonly kind: "cloud";
      readonly corpusName: string;
      readonly source: ImportedSource;
      readonly firstFetch: FirstFetch;
    };

/** How long the form waits for a first fetch it hears nothing of; about 240 MB of Git data took 5 minutes on a server. */
const FETCH_PATIENCE_MINUTES = 15;

/** Whether the repository's connection refused (it names a `rule`), not a project permission, which the general text would blame. */
function refusedByConnection(error: UiError): boolean {
  return (
    error.kind === "problem" &&
    error.problem.code === "permission_denied" &&
    typeof error.problem.details["rule"] === "string"
  );
}

export default function SourceImportSummary({
  projectId,
  outcome,
  onStarted,
}: {
  projectId: string;
  outcome: SourceImportOutcome;
  onStarted: (threadId: string) => void;
}) {
  const { t } = useTranslation();
  if (outcome.kind === "upload") {
    const { upload } = outcome;
    // Files the source held already: "nothing new" only once the corpus holds them (#224). A Run
    // this upload didn't start is shown here, not turned into: the line says why nothing new
    // arrived, and "Open the Run" goes to its tab.
    const startsRun = upload.commit !== null || upload.importState === "update_pending";
    return (
      <StatusMessage tone="success" title={t("sources.import.result.uploadTitle")}>
        {upload.commit === null && upload.importState === "up_to_date" ? (
          <p>{t("sources.import.result.uploadUnchanged", { source: upload.sourceName })}</p>
        ) : (
          <>
            <p>
              {upload.commit === null
                ? t("sources.import.result.uploadNotImported", { corpus: outcome.corpusName })
                : t("sources.import.result.uploaded", {
                    count: upload.fileCount,
                    commit: shortReference("gitObject", upload.commit),
                    source: upload.sourceName,
                    corpus: outcome.corpusName,
                  })}
            </p>
            <UploadRun projectId={projectId} upload={upload} onStarted={startsRun ? onStarted : undefined} />
          </>
        )}
      </StatusMessage>
    );
  }
  const { firstFetch } = outcome;
  return (
    <StatusMessage
      tone={firstFetch.kind === "failed" ? "warning" : "success"}
      title={t("sources.import.result.connectedTitle")}
    >
      <p>{t("sources.import.result.connected", { source: outcome.source.sourceName, corpus: outcome.corpusName })}</p>
      <p>{t(`sources.import.result.firstFetch.${firstFetch.kind}`)}</p>
      {firstFetch.kind === "failed" ? (
        <ErrorNotice
          error={firstFetch.error}
          {...(refusedByConnection(firstFetch.error)
            ? { message: t("sources.connections.fetchFailures.access_withdrawn") }
            : {})}
          compact
        />
      ) : null}
      {firstFetch.kind === "asked" || firstFetch.kind === "pending" ? (
        <ImportRunStatus
          projectId={projectId}
          sourceId={outcome.source.sourceId}
          onStarted={onStarted}
          firstFetch={firstFetch.kind === "asked" ? "asked" : "unanswered"}
          patienceMinutes={FETCH_PATIENCE_MINUTES}
        />
      ) : null}
    </StatusMessage>
  );
}

/**
 * The upload's import Run, as the upload's answer names it (M2-2): handed to `onStarted` once, so the preparation turns
 * into it (WA-12); without `onStarted` only linked. No Run: why it can never start by itself, or, while the server
 * starts it at a next round, the Run of the upload's commit followed until it does.
 */
function UploadRun({
  projectId,
  upload,
  onStarted,
}: {
  projectId: string;
  upload: SourceUpload;
  onStarted?: (threadId: string) => void;
}) {
  const { t } = useTranslation();
  const { threadId, runFailure } = upload;
  // Once per Run: the caller may pass a new handler with each render.
  const handedOver = useRef<string | null>(null);
  useEffect(() => {
    if (onStarted !== undefined && threadId !== null && handedOver.current !== threadId) {
      handedOver.current = threadId;
      onStarted(threadId);
    }
  }, [threadId, onStarted]);
  if (threadId === null && runFailure === null) {
    return (
      <ImportRunStatus
        projectId={projectId}
        sourceId={upload.sourceId}
        commit={upload.importCommit}
        onStarted={onStarted}
      />
    );
  }
  if (threadId === null) {
    return (
      <p role="status" className="app-help-text">
        {t("sources.import.run.failed")} {t(`sources.connections.failures.${runFailure}`)}
      </p>
    );
  }
  return (
    <p role="status">
      {t("sources.import.run.started")}{" "}
      <WorkspaceLink className="app-link font-medium underline" route={appPaths.thread(threadId)}>
        {t("sources.import.run.open")}
      </WorkspaceLink>
    </p>
  );
}

import { useTranslation } from "react-i18next";
import type { ImportedSource, SourceUpload } from "../../../api/content/hostingApi";
import { shortReference } from "../../../shared/references/shortReferences";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import ImportRunStatus from "./ImportRunStatus";

/** What an import through a source did: the commit that arrived, and the Thread that runs its import Workflow. */
export type SourceImportOutcome =
  | { readonly kind: "upload"; readonly corpusName: string; readonly upload: SourceUpload }
  | { readonly kind: "cloud"; readonly corpusName: string; readonly source: ImportedSource; readonly firstFetch: "fetched" | "unchanged" | "failed" };

export default function SourceImportSummary({ projectId, outcome, onStarted }: { projectId: string; outcome: SourceImportOutcome; onStarted: (threadId: string) => void }) {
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
            <p>{upload.commit === null
              ? t("sources.import.result.uploadNotImported", { source: upload.sourceName, corpus: outcome.corpusName })
              : t("sources.import.result.uploaded", { count: upload.fileCount, commit: shortReference("gitObject", upload.commit), source: upload.sourceName, corpus: outcome.corpusName })}</p>
            <ImportRunStatus projectId={projectId} sourceId={upload.sourceId} commit={upload.commit} onStarted={startsRun ? onStarted : undefined} />
          </>
        )}
      </StatusMessage>
    );
  }
  return (
    <StatusMessage tone={outcome.firstFetch === "failed" ? "warning" : "success"} title={t("sources.import.result.connectedTitle")}>
      <p>{t("sources.import.result.connected", { source: outcome.source.sourceName, corpus: outcome.corpusName })}</p>
      <p>{t(`sources.import.result.firstFetch.${outcome.firstFetch}`)}</p>
      {outcome.firstFetch === "fetched" ? <ImportRunStatus projectId={projectId} sourceId={outcome.source.sourceId} commit={null} onStarted={onStarted} /> : null}
    </StatusMessage>
  );
}

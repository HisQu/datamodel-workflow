import { useTranslation } from "react-i18next";
import type { ImportedSource, SourceUpload } from "../../../api/content/hostingApi";
import { shortReference } from "../../../shared/references/shortReferences";
import StatusMessage from "../../../ui/feedback/StatusMessage";

/** What an import through a source did: the commit that arrived, and where its update Thread shows. */
export type SourceImportOutcome =
  | { readonly kind: "upload"; readonly corpusName: string; readonly upload: SourceUpload }
  | { readonly kind: "cloud"; readonly corpusName: string; readonly source: ImportedSource; readonly firstFetch: "fetched" | "unchanged" | "failed" };

export default function SourceImportSummary({ outcome }: { outcome: SourceImportOutcome }) {
  const { t } = useTranslation();
  if (outcome.kind === "upload") {
    const { upload } = outcome;
    return (
      <StatusMessage tone="success" title={t("sources.import.result.uploadTitle")}>
        <p>
          {upload.commit === null
            ? t("sources.import.result.uploadUnchanged", { source: upload.sourceName })
            : t("sources.import.result.uploaded", { count: upload.fileCount, commit: shortReference("gitObject", upload.commit), source: upload.sourceName, corpus: outcome.corpusName })}
        </p>
      </StatusMessage>
    );
  }
  return (
    <StatusMessage tone={outcome.firstFetch === "failed" ? "warning" : "success"} title={t("sources.import.result.connectedTitle")}>
      <p>{t("sources.import.result.connected", { source: outcome.source.sourceName, corpus: outcome.corpusName })}</p>
      <p>{t(`sources.import.result.firstFetch.${outcome.firstFetch}`)}</p>
    </StatusMessage>
  );
}

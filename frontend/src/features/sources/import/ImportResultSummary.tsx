import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { CorpusImportResult } from "../../../api/content/corporaApi";
import { appPaths } from "../../../app/appPaths";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import { formatVersionForDisplay } from "../document/documentVersions";
import type { CorpusImportOutcome } from "./corpusImport";

/** What an import changed: the new corpus version, and how many documents it touched. */
export default function ImportResultSummary({ outcome }: { outcome: CorpusImportOutcome }) {
  const { t } = useTranslation();
  const { documentsResult, segmentationResult } = outcome;

  return (
    <StatusMessage tone="success" title={t("sources.import.result.title")}>
      {segmentationResult === null ? null : <VersionLine result={segmentationResult} step="segmentation" />}
      <VersionLine result={documentsResult} step="documents" />
      <p className="mt-2">
        {t("sources.import.result.counts", {
          added: documentsResult.addedCount,
          modified: documentsResult.modifiedCount,
          removed: documentsResult.removedCount,
          unchanged: documentsResult.unchangedCount,
        })}
      </p>
      <Link to={appPaths.sources()} className="app-link mt-2 inline-block underline">
        {t("sources.import.result.open")}
      </Link>
    </StatusMessage>
  );
}

function VersionLine({ result, step }: { result: CorpusImportResult; step: "segmentation" | "documents" }) {
  const { t } = useTranslation();
  const version = formatVersionForDisplay(result.version.commit);
  return (
    <p>
      {result.createdVersion
        ? t(`sources.import.result.${step}Version`, { version })
        : t("sources.import.result.unchanged", { version })}
    </p>
  );
}

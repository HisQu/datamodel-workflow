import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { readSourceDocument } from "../../../api/content/sourcesApi";
import type { InstanceStatement } from "../../../api/knowledgeData/knowledgeDataDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import EvidenceText from "./EvidenceText";
import { evidenceRanges } from "./aboxViewModel";

export default function ABoxSource({ reference, statements, selected }: {
  reference: string;
  statements: readonly InstanceStatement[];
  selected: number | null;
}) {
  const { t } = useTranslation();
  const load = useCallback(async (signal: AbortSignal) => {
    const version = parseDocumentVersionRef(reference);
    return version === null ? null : readSourceDocument(version, signal);
  }, [reference]);
  const { state, reload } = useLoad(load);
  if (state.status === "loading") return <LoadingIndicator label={t("common.loading")} />;
  if (state.status === "failed") return <ErrorNotice error={state.error} onRetry={reload} />;
  if (state.value === null) return <p>{t("data.abox.sourceUnavailable")}</p>;
  const ranges = evidenceRanges(reference, statements);
  return <EvidenceText text={state.value.fullText} ranges={ranges} selected={selected} />;
}

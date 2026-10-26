import { useTranslation } from "react-i18next";
import type { InstanceStatement } from "../../../api/knowledgeData/knowledgeDataDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import { useSourceDocument } from "../../sources/document/useSourceDocument";
import EvidenceText from "./EvidenceText";
import { evidenceRanges } from "./aboxViewModel";

export default function ABoxSource({ reference, statements, selected }: {
  reference: string;
  statements: readonly InstanceStatement[];
  selected: number | null;
}) {
  const { t } = useTranslation();
  const { state, reload } = useSourceDocument(parseDocumentVersionRef(reference));
  if (state.status === "loading") return <LoadingIndicator label={t("common.loading")} />;
  if (state.status === "failed") return <ErrorNotice error={state.error} onRetry={reload} />;
  if (state.value === null) return <p>{t("data.abox.sourceUnavailable")}</p>;
  const ranges = evidenceRanges(reference, statements);
  return <EvidenceText text={state.value.fullText} ranges={ranges} selected={selected} />;
}

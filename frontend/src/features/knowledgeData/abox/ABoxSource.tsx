import { useTranslation } from "react-i18next";
import type { InstanceStatement } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import LoadStatus from "../../../ui/feedback/LoadStatus";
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
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  if (state.value === null) return <p>{t("data.abox.sourceUnavailable")}</p>;
  const ranges = evidenceRanges(reference, statements);
  return <EvidenceText text={state.value.fullText} ranges={ranges} selected={selected} />;
}

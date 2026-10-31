import { useTranslation } from "react-i18next";
import Chip from "../../../ui/feedback/Chip";
import { itemKindText } from "../../../features/workflows/inputCards/typeWords";
import type { CurationSummary } from "./curationSummary";

/** What a person or a group curates, in one table cell. */
export default function CurationCell({ summary }: { summary: CurationSummary }) {
  const { t } = useTranslation();
  const { kindWide: kinds, everyKind, singleItems } = summary;
  if (kinds.length === 0 && singleItems === 0) {
    return <span className="app-text-muted text-xs">{t("projects.settings.curation.nothing")}</span>;
  }
  return (
    <div className="flex flex-wrap gap-1">
      {everyKind ? <Chip tone="info">{t("projects.settings.curation.everyKind")}</Chip> : kinds.map((kind) => <Chip key={kind}>{itemKindText(kind, t)}</Chip>)}
      {singleItems > 0 ? <Chip>{t("projects.settings.curation.singleItems", { count: singleItems })}</Chip> : null}
    </div>
  );
}

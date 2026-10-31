import { useTranslation } from "react-i18next";
import Chip from "../../../ui/feedback/Chip";
import { itemKindText } from "../../../features/workflows/inputCards/typeWords";
import type { CurationSummary } from "./curationSummary";

/** What a group lets a person curate, by the group's name. */
export interface GroupCuration {
  readonly groupId: string;
  readonly name: string;
  readonly kinds: readonly string[];
}

/** What a person or a group curates, in one table cell: their own, then each group's, named. */
export default function CurationCell({ summary, throughGroups = [] }: { summary: CurationSummary; throughGroups?: readonly GroupCuration[] }) {
  const { t } = useTranslation();
  const { kindWide: kinds, everyKind, singleItems } = summary;
  if (kinds.length === 0 && singleItems === 0 && throughGroups.length === 0) {
    return <span className="app-text-muted text-xs">{t("projects.settings.curation.nothing")}</span>;
  }
  return (
    <div className="space-y-1">
      {kinds.length > 0 || singleItems > 0 ? (
        <div className="flex flex-wrap gap-1">
          {everyKind ? <Chip tone="info">{t("projects.settings.curation.everyKind")}</Chip> : kinds.map((kind) => <Chip key={kind}>{itemKindText(kind, t)}</Chip>)}
          {singleItems > 0 ? <Chip>{t("projects.settings.curation.singleItems", { count: singleItems })}</Chip> : null}
        </div>
      ) : null}
      {throughGroups.map((group) => (
        <div key={group.groupId} className="flex flex-wrap items-center gap-1">
          {group.kinds.map((kind) => <Chip key={kind}>{itemKindText(kind, t)}</Chip>)}
          <span className="app-text-muted text-xs">{t("projects.settings.members.throughGroup", { group: group.name })}</span>
        </div>
      ))}
    </div>
  );
}

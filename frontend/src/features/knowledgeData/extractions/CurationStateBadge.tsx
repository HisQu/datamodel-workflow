import { useTranslation } from "react-i18next";
import type { CurationState } from "../../../api/knowledgeData/knowledgeDataDecoders";

const STATE_CLASS: Readonly<Record<CurationState, string>> = {
  withdrawn: "app-chip-info",
  superseded: "app-chip-info",
  proposed: "app-chip-info",
  accepted: "app-chip-success",
  rejected: "app-chip-danger",
};

export default function CurationStateBadge({ state }: { state: CurationState }) {
  const { t } = useTranslation();
  return <span className={`app-chip ${STATE_CLASS[state]} px-1.5 py-0.5 text-xs`}>{t(`data.states.${state}`)}</span>;
}

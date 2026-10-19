import { useTranslation } from "react-i18next";
import type { ChangeSetState } from "../../../api/content/reviewDecoders";

const STATE_CLASS: Readonly<Record<ChangeSetState, string>> = {
  open: "app-chip-info",
  sent_back: "app-chip-warning",
  merged: "app-chip-success",
  scrapped: "app-chip-danger",
};

export default function ReviewStateBadge({ state }: { state: ChangeSetState }) {
  const { t } = useTranslation();
  return <span className={`app-chip ${STATE_CLASS[state]} px-1.5 py-0.5 text-xs`}>{t(`reviews.states.${state}`)}</span>;
}

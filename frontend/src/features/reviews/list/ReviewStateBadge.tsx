import { useTranslation } from "react-i18next";
import type { ChangeSetState } from "../../../api/content/reviewDecoders";
import Chip from "../../../ui/feedback/Chip";
import type { ChipTone } from "../../../ui/styles/chipStyles";

const STATE_TONE: Readonly<Record<ChangeSetState, ChipTone>> = {
  open: "info",
  sent_back: "warning",
  merged: "success",
  scrapped: "danger",
};

/**
 * A change set's state. An open one the viewer may merge now (`mergeable`, module B's served merge) says so instead of
 * waiting: its author may merge it alone, and "Waiting for review" read as if someone else had to act (14 Dec).
 */
export default function ReviewStateBadge({ state, mergeable = false }: { state: ChangeSetState; mergeable?: boolean }) {
  const { t } = useTranslation();
  if (state === "open" && mergeable) return <Chip tone="success">{t("reviews.states.readyToMerge")}</Chip>;
  return <Chip tone={STATE_TONE[state]}>{t(`reviews.states.${state}`)}</Chip>;
}

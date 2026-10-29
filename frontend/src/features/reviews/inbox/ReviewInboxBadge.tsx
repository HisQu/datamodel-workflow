import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { useProjects } from "../../../projects/projectContext";
import Chip from "../../../ui/feedback/Chip";
import { useReviewInbox } from "./useReviewInbox";

/** How often the badge asks again; the inbox is a few reads per open change set. */
const REFRESH_MILLISECONDS = 120_000;

/**
 * The number of change sets waiting for the user's decision, on the Threads tab, the inbox
 * (CU-10, ADR-0031 D4): those to approve and those someone asked them to look at.
 */
export default function ReviewInboxBadge() {
  const projectId = useProjects().selectedProjectId;
  return projectId === null ? null : <WaitingCount projectId={projectId} />;
}

function WaitingCount({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const { state, refresh } = useReviewInbox(projectId);
  useEffect(() => {
    // A hidden tab skips the refresh.
    const timer = window.setInterval(() => {
      if (!document.hidden) {
        refresh();
      }
    }, REFRESH_MILLISECONDS);
    return () => {
      window.clearInterval(timer);
    };
  }, [refresh]);
  const count = state.status === "loaded" ? state.value.waitingForMe.length : 0;
  if (count === 0) {
    return null;
  }
  return (
    <Chip tone="info" size="compact" title={t("reviews.collaboration.inbox.badge", { count })} className="ml-1.5 font-semibold">
      {count}
      <span className="sr-only">{t("reviews.collaboration.inbox.badge", { count })}</span>
    </Chip>
  );
}

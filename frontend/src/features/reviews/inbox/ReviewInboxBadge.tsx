import { useCallback, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { getInbox } from "../../../api/content/reviewCollaborationApi";
import { useProjects } from "../../../projects/projectContext";
import { useLoad } from "../../../shared/loading/useLoad";
import Chip from "../../../ui/feedback/Chip";

/** How often the badge asks again; the inbox is a few reads per open change set. */
const REFRESH_MILLISECONDS = 120_000;

/**
 * The number of change sets waiting for the user's decision, on the Threads tab, the inbox
 * (CU-10, ADR-0031 D4): those to approve and those someone asked them to look at.
 */
export default function ReviewInboxBadge() {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;
  const load = useCallback((signal: AbortSignal) => (projectId === null ? Promise.resolve(0) : getInbox(projectId, signal).then((inbox) => inbox.waitingForMe.length)), [projectId]);
  const { state, refresh } = useLoad(load);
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
  const count = state.status === "loaded" ? state.value : 0;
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

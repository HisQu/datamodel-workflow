import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { getInbox } from "../../../api/content/reviewCollaborationApi";
import { appPaths } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useProjects } from "../../../projects/projectContext";
import { useLoad } from "../../../shared/loading/useLoad";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import { WaitingForMe } from "../inbox/InboxView";

/**
 * The Reviews section's sidebar: the change sets waiting for the user's decision, to
 * approve or because someone asked them to look (curation-ui.md CU-10).
 */
export default function ReviewsSidebar() {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;
  if (projectId === null) {
    return <p className="app-text-muted px-4 py-3 text-xs">{t("threads.list.chooseProject")}</p>;
  }
  return (
    <div>
      <p className="app-text-muted px-4 pt-3 text-xs font-semibold">{t("reviews.collaboration.inbox.sections.waitingForMe.title")}</p>
      <SidebarInbox projectId={projectId} />
    </div>
  );
}

function SidebarInbox({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => getInbox(projectId, signal), [projectId]);
  const { state, reload } = useLoad(load);
  if (state.status === "loading") {
    return <LoadingIndicator label={t("common.loading")} />;
  }
  if (state.status === "failed") {
    return <ErrorNotice error={state.error} onRetry={reload} compact={true} />;
  }
  return (
    <WaitingForMe
      projectId={projectId}
      entries={state.value.waitingForMe}
      empty={
        <>
          {t("reviews.collaboration.inbox.sections.waitingForMe.empty")}{" "}
          <Link to={appPaths.reviews()} className="app-link underline">
            {t("reviews.collaboration.inbox.seeAll")}
          </Link>
        </>
      }
    />
  );
}

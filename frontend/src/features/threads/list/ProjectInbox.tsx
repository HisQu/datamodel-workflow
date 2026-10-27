import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { getInbox } from "../../../api/content/reviewCollaborationApi";
import { useLoad } from "../../../shared/loading/useLoad";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import ImportProposalList from "../../importProposals/ImportProposalList";
import InboxView, { WaitingForMe } from "../../reviews/inbox/InboxView";

/**
 * The project's inbox on the Threads page (ADR-0031 D4): what waits for you first, the
 * review and acceptance steps from module B's and D's coverage (CU-10's sections), then the
 * open imports. Each row opens the Thread step that decides it.
 */
export default function ProjectInbox({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => getInbox(projectId, signal), [projectId]);
  const { state, reload } = useLoad(load);
  return (
    <>
      {state.status === "loaded" ? <InboxView projectId={projectId} inbox={state.value} /> : <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />}
      <ImportProposalList projectId={projectId} state="open" />
    </>
  );
}

/** "Waiting for you", compact, at the top of the Threads sidebar. */
export function SidebarWaitingForYou({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => getInbox(projectId, signal), [projectId]);
  const { state, reload } = useLoad(load);
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact />;
  if (state.value.waitingForMe.length === 0) return null;
  return (
    <section aria-labelledby="threads-waiting-for-you">
      <h3 id="threads-waiting-for-you" className="app-text-muted px-2 text-xs font-semibold">{t("reviews.collaboration.inbox.sections.waitingForMe.title")}</h3>
      <WaitingForMe projectId={projectId} entries={state.value.waitingForMe} empty={null} />
    </section>
  );
}

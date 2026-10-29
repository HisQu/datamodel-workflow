import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { appPaths } from "../../../shared/routing/appPaths";
import { useProjects } from "../../../projects/projectContext";
import ProjectNeeded from "../../../projects/ProjectNeeded";
import ProjectBatches from "../../batches/ProjectBatches";
import { useMemberNames } from "../data/useMemberNames";
import { useProjectThreads } from "../data/useProjectThreads";
import { useThreadRowFacts } from "../data/useThreadRowFacts";
import ThreadStatusBadge from "../status/ThreadStatusBadge";
import ProjectInbox from "./ProjectInbox";
import ThreadFiledUnder from "./ThreadFiledUnder";
import ThreadRowMeta from "./ThreadRowMeta";
import { threadsNeedingAttention, type AttentionGroup } from "./threadsNeedingAttention";
import { threadSections } from "./threadSections";
import { useThreadPlacements } from "../data/useThreadPlacements";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import ButtonLink from "../../../ui/buttons/ButtonLink";
import AppButton from "../../../ui/buttons/AppButton";
import { useNewThread } from "../prepare";
import NewThreadBlocked from "./NewThreadBlocked";

/**
 * `/threads`: the inbox (ADR-0031 D4): the review and acceptance steps waiting for you, then
 * what needs you (design review item 6): the Threads waiting for a person, the failed ones
 * and those at work, each with its status (FR-UI-3). The sidebar lists every Thread and
 * starts new ones, so this page doesn't repeat either.
 */
export default function ThreadsIndexPage() {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;

  return (
    <div className="mx-auto max-w-5xl space-y-4 py-4">
      <h2 className="app-title text-xl font-bold">{t("sections.threads")}</h2>
      {projectId === null ? (
        <ProjectNeeded />
      ) : (
        <>
          <ProjectInbox projectId={projectId} />
          <ProjectBatches projectId={projectId} />
          <WhatNeedsYou projectId={projectId} />
        </>
      )}
    </div>
  );
}

function WhatNeedsYou({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const people = useMemberNames(projectId);
  const { state, reload } = useProjectThreads(projectId);
  const placements = useThreadPlacements(projectId);
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  if (state.value.length === 0) {
    return <NoThreadsYet projectId={projectId} />;
  }
  const groups = threadsNeedingAttention(threadSections(state.value, placements.byThread, placements.now));
  if (groups.length === 0) {
    return <p className="app-text-muted text-sm">{t("threads.index.nothingNeedsYou")}</p>;
  }
  const hostName = (summary: ThreadSummary) => (summary.host === people.currentUserId ? null : people.nameOf(summary.host));
  return (
    <>
      {groups.map((group) => (
        <AttentionSection key={group.status} group={group} hostName={hostName} />
      ))}
    </>
  );
}

function AttentionSection({ group, hostName }: { group: AttentionGroup; hostName: (summary: ThreadSummary) => string | null }) {
  const { t } = useTranslation();
  return (
    <section className="space-y-2" aria-labelledby={`threads-${group.status}`}>
      <h3 id={`threads-${group.status}`} className="app-title text-sm font-semibold">
        {t(`threads.status.${group.status}.label`)} ({group.threads.length})
      </h3>
      <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {group.threads.map((summary) => (
          <ThreadCard key={summary.threadId} summary={summary} hostName={hostName(summary)} />
        ))}
      </ul>
    </section>
  );
}

/**
 * An empty project: where Threads come from, as the next thing to do. Choosing a Workflow
 * opens the Thread view's chooser, as New Thread does (F110); where nothing can start, it says
 * why instead of inviting (F107).
 */
function NoThreadsYet({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const newThread = useNewThread(projectId);
  if (newThread.status === "checking") return null;
  if (newThread.status !== "may") {
    return (
      <div className="app-card p-4">
        <NewThreadBlocked status={newThread.status} />
      </div>
    );
  }
  return (
    <div className="app-card space-y-3 p-4">
      <p className="text-sm">{t("threads.index.empty")}</p>
      <div className="flex flex-wrap gap-2">
        <ButtonLink to={appPaths.sources()} variant="primary">{t("threads.index.pickDocument")}</ButtonLink>
        <AppButton onClick={newThread.start}>{t("threads.index.pickWorkflow")}</AppButton>
      </div>
    </div>
  );
}

function ThreadCard({ summary, hostName }: { summary: ThreadSummary; hostName: string | null }) {
  const { t } = useTranslation();
  const facts = useThreadRowFacts(summary);
  return (
    <li>
      <Link to={appPaths.thread(summary.threadId)} className="app-card block h-full space-y-2 p-3 hover:shadow">
        <span className="flex items-start gap-2">
          <span className="app-title min-w-0 flex-1 text-sm font-semibold">
            {facts.unread ? <span className="sr-only">{t("threads.list.unread")}</span> : null}
            {summary.title}
          </span>
          <ThreadStatusBadge status={facts.status} />
        </span>
        <ThreadFiledUnder summary={summary} />
        <ThreadRowMeta hostName={hostName} lastActivityAt={facts.lastActivityAt} fork={summary.parent !== null} />
      </Link>
    </li>
  );
}

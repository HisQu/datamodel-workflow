import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { appPaths } from "../../../shared/routing/appPaths";
import { useProjects } from "../../../projects/projectContext";
import ProjectBatches from "../../batches/ProjectBatches";
import { useMemberNames } from "../data/useMemberNames";
import { useProjectThreads } from "../data/useProjectThreads";
import { useThreadRowFacts } from "../data/useThreadRowFacts";
import ThreadSubjectLink from "../page/ThreadSubjectLink";
import ThreadStatusBadge from "../status/ThreadStatusBadge";
import ProjectInbox from "./ProjectInbox";
import ThreadRowMeta from "./ThreadRowMeta";
import { threadsNeedingAttention, type AttentionGroup } from "./threadsNeedingAttention";
import { threadSections } from "./threadSections";
import { useThreadPlacements } from "../data/useThreadPlacements";
import LoadStatus from "../../../ui/feedback/LoadStatus";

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
        <Link to={appPaths.projects()} className="app-link text-sm underline">{t("threads.list.chooseProject")}</Link>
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
    return <NoThreadsYet />;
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

/** An empty project: where Threads come from, as the next thing to do. */
function NoThreadsYet() {
  const { t } = useTranslation();
  return (
    <div className="app-card space-y-3 p-4">
      <p className="text-sm">{t("threads.index.empty")}</p>
      <div className="flex flex-wrap gap-2">
        <Link to={appPaths.sources()} className="app-button app-button-primary app-button-sm inline-flex items-center">{t("threads.index.pickDocument")}</Link>
        <Link to={appPaths.workflows()} className="app-button app-button-secondary app-button-sm inline-flex items-center">{t("threads.index.pickWorkflow")}</Link>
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
        {summary.subject == null ? null : <ThreadSubjectLink subject={summary.subject} link={false} />}
        <ThreadRowMeta hostName={hostName} lastActivityAt={facts.lastActivityAt} fork={summary.parent !== null} />
      </Link>
    </li>
  );
}

import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { listThreads } from "../../../api/threads/threadsApi";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { appPaths } from "../../../app/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import { useMemberNames } from "../data/useMemberNames";
import { useThreadRowFacts } from "../data/useThreadRowFacts";
import StartThreadDialog from "../start/StartThreadDialog";
import ThreadStatusBadge from "../status/ThreadStatusBadge";

/** Threads followed live on this page; the sidebar follows the same ones on the same socket. */
const FOLLOWED_CARDS = 30;

/**
 * `/threads`: the project's Threads at a glance, each with its status (FR-UI-3: "several
 * Threads are visible with their status at once"), and starting one.
 */
export default function ThreadsIndexPage() {
  const { t } = useTranslation();
  const projects = useProjects();
  const [starting, setStarting] = useState(false);
  const projectId = projects.selectedProjectId;

  return (
    <div className="mx-auto max-w-5xl space-y-4 py-4">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="app-title flex-1 text-xl font-bold">{t("sections.threads")}</h2>
        {chosenProjectPermits(projects, "propose_change") ? (
          <AppButton variant="primary" size="sm" onClick={() => { setStarting(true); }}>{t("threads.start.open")}</AppButton>
        ) : null}
      </div>
      <p className="app-text-muted max-w-2xl text-sm">{t("threads.index.intro")}</p>
      {projectId === null ? (
        <Link to={appPaths.projects()} className="app-link text-sm underline">{t("threads.list.chooseProject")}</Link>
      ) : (
        <ThreadCards projectId={projectId} />
      )}
      {starting ? <StartThreadDialog subject={null} onClose={() => { setStarting(false); }} /> : null}
    </div>
  );
}

function ThreadCards({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const people = useMemberNames(projectId);
  const load = useCallback((signal: AbortSignal) => listThreads(projectId, signal), [projectId]);
  const { state, reload } = useLoad(load);
  if (state.status === "loading") {
    return <LoadingIndicator label={t("common.loading")} />;
  }
  if (state.status === "failed") {
    return <ErrorNotice error={state.error} onRetry={reload} />;
  }
  if (state.value.length === 0) {
    return <p className="app-text-muted text-sm">{t("threads.list.empty.all")}</p>;
  }
  return (
    <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {state.value.map((summary, index) => (
        <ThreadCard key={summary.threadId} summary={summary} hostName={people.nameOf(summary.host)} follow={index < FOLLOWED_CARDS} />
      ))}
    </ul>
  );
}

function ThreadCard({ summary, hostName, follow }: { summary: ThreadSummary; hostName: string; follow: boolean }) {
  const { t, i18n } = useTranslation();
  const facts = useThreadRowFacts(summary, follow);
  return (
    <li>
      <Link to={appPaths.thread(summary.threadId)} className="app-card block h-full space-y-2 p-3 hover:shadow">
        <span className="flex items-start gap-2">
          <span className="app-title min-w-0 flex-1 text-sm font-semibold">{summary.title}</span>
          <ThreadStatusBadge status={facts.status} />
        </span>
        <span className="app-text-muted block text-xs">
          {t("threads.header.host", { host: hostName })} · {formatTimeAgo(facts.lastActivityAt, i18n.resolvedLanguage)}
          {facts.unread ? ` · ${t("threads.list.unread")}` : ""}
          {summary.parent === null ? "" : ` · ${t("threads.list.fork")}`}
        </span>
      </Link>
    </li>
  );
}

import { MagnifyingGlassIcon, PlusIcon } from "@heroicons/react/24/outline";
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useMatch } from "react-router";
import { listThreads } from "../../../api/threads/threadsApi";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { appPaths, ROUTE_PATTERNS } from "../../../app/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import { useLoad } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import { classNames } from "../../../ui/styles/classNames";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { onThreadListChanged } from "../data/threadListEvents";
import { useMemberNames } from "../data/useMemberNames";
import StartThreadDialog from "../start/StartThreadDialog";
import ThreadListRow from "./ThreadListRow";
import ThreadSearchResults from "./ThreadSearchResults";

type ThreadFilter = "all" | "mine" | "shared";
const THREAD_FILTERS: readonly ThreadFilter[] = ["all", "mine", "shared"];

/** Rows followed live for status and unread; the live socket allows 50 Threads in all. */
const FOLLOWED_ROWS = 30;
const SEARCH_DELAY_MILLISECONDS = 300;
const MINIMUM_QUERY_LENGTH = 2;

/** The Threads section's sidebar: start, search, filter, and the project's Threads. */
export default function ThreadsSidebar() {
  const { t } = useTranslation();
  const projects = useProjects();
  const projectId = projects.selectedProjectId;
  const people = useMemberNames(projectId);
  const [filter, setFilter] = useState<ThreadFilter>("all");
  const [queryText, setQueryText] = useState("");
  const [query, setQuery] = useState("");
  const [starting, setStarting] = useState(false);
  const mayStart = chosenProjectPermits(projects, "propose_change");

  useEffect(() => {
    const timer = setTimeout(() => {
      setQuery(queryText.trim());
    }, SEARCH_DELAY_MILLISECONDS);
    return () => {
      clearTimeout(timer);
    };
  }, [queryText]);

  if (projectId === null) {
    return (
      <p className="app-text-muted px-4 py-4 text-xs">
        <Link to={appPaths.projects()} className="app-link underline">{t("threads.list.chooseProject")}</Link>
      </p>
    );
  }

  const searching = query.length >= MINIMUM_QUERY_LENGTH;
  return (
    <div className="space-y-3 px-3 py-4">
      {mayStart ? (
        <AppButton variant="primary" size="sm" fullWidth={true} onClick={() => { setStarting(true); }}>
          <PlusIcon className="h-4 w-4" aria-hidden="true" />
          {t("threads.start.open")}
        </AppButton>
      ) : null}
      <label className="relative block">
        <span className="sr-only">{t("threads.search.label")}</span>
        <MagnifyingGlassIcon className="app-icon-subtle pointer-events-none absolute left-2 top-1/2 h-4 w-4 -translate-y-1/2" aria-hidden="true" />
        <input
          type="search"
          value={queryText}
          onChange={(event) => { setQueryText(event.target.value); }}
          placeholder={t("threads.search.placeholder")}
          className={`${FORM_COMPACT_CONTROL_CLASS} pl-7`}
        />
      </label>
      {searching ? (
        <ThreadSearchResults query={query} nameOf={people.nameOf} />
      ) : (
        <>
          <div className="app-page-switcher flex" role="group" aria-label={t("threads.list.filterLabel")}>
            {THREAD_FILTERS.map((option) => (
              <button
                key={option}
                type="button"
                className={classNames("app-page-switcher-button flex-1 px-2 py-1 text-xs", filter === option && "app-topbar-nav-button-active")}
                aria-pressed={filter === option}
                onClick={() => { setFilter(option); }}
              >
                {t(`threads.list.filters.${option}`)}
              </button>
            ))}
          </div>
          <ProjectThreads projectId={projectId} filter={filter} currentUserId={people.currentUserId} nameOf={people.nameOf} />
        </>
      )}
      {starting ? <StartThreadDialog subject={null} onClose={() => { setStarting(false); }} /> : null}
    </div>
  );
}

interface ProjectThreadsProps {
  projectId: string;
  filter: ThreadFilter;
  currentUserId: string | null;
  nameOf: (userId: string) => string;
}

function ProjectThreads({ projectId, filter, currentUserId, nameOf }: ProjectThreadsProps) {
  const { t } = useTranslation();
  const threadMatch = useMatch(ROUTE_PATTERNS.thread);
  const offerMatch = useMatch(ROUTE_PATTERNS.threadHostOffer);
  const selectedThreadId = threadMatch?.params.threadId ?? offerMatch?.params.threadId ?? null;
  const load = useCallback((signal: AbortSignal) => listThreads(projectId, signal), [projectId]);
  const { state, reload, refresh } = useLoad(load);

  useEffect(() => {
    const unsubscribe = onThreadListChanged(refresh);
    window.addEventListener("focus", refresh);
    return () => {
      unsubscribe();
      window.removeEventListener("focus", refresh);
    };
  }, [refresh]);

  if (state.status === "loading") {
    return <LoadingIndicator label={t("common.loading")} />;
  }
  if (state.status === "failed") {
    return <ErrorNotice error={state.error} onRetry={reload} compact={true} />;
  }
  const shown = state.value.filter((summary) => matchesFilter(summary, filter, currentUserId));
  if (shown.length === 0) {
    return <p className="app-text-muted px-2 py-3 text-xs">{t(`threads.list.empty.${filter}`)}</p>;
  }
  return (
    <nav aria-label={t("threads.list.title")}>
      <ul className="space-y-0.5">
        {shown.map((summary, index) => (
          <ThreadListRow
            key={summary.threadId}
            summary={summary}
            hostName={nameOf(summary.host)}
            selected={summary.threadId === selectedThreadId}
            follow={index < FOLLOWED_ROWS}
          />
        ))}
      </ul>
    </nav>
  );
}

function matchesFilter(summary: ThreadSummary, filter: ThreadFilter, currentUserId: string | null): boolean {
  switch (filter) {
    case "all":
      return true;
    case "mine":
      return summary.host === currentUserId;
    case "shared":
      return summary.host !== currentUserId;
  }
}

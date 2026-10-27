import { MagnifyingGlassIcon, PlusIcon } from "@heroicons/react/24/outline";
import { useEffect, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link, useMatch } from "react-router";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { appPaths, ROUTE_PATTERNS } from "../../../shared/routing/appPaths";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import AppButton from "../../../ui/buttons/AppButton";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { useMemberNames } from "../data/useMemberNames";
import { useProjectThreads } from "../data/useProjectThreads";
import { useThreadPlacements } from "../data/useThreadPlacements";
import HostOfferInbox from "../hosting/HostOfferInbox";
import { useThreadPreparation } from "../prepare";
import { SidebarWaitingForYou } from "./ProjectInbox";
import ThreadListRow from "./ThreadListRow";
import ThreadSearchResults from "./ThreadSearchResults";
import Field from "../../../ui/forms/Field";
import SegmentedControl from "../../../ui/navigation/SegmentedControl";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import ErrorNotice from "../../../errors/ErrorNotice";
import { inboxPlace, type InboxPlace } from "./inboxPlacement";

type ThreadFilter = "all" | "mine" | "shared";
const THREAD_FILTERS: readonly ThreadFilter[] = ["all", "mine", "shared"];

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
  const preparation = useThreadPreparation();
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
        <AppButton variant="primary" size="sm" fullWidth={true} onClick={() => { preparation.prepare({ kind: "run", projectId, returnTo: null, workflow: null, entries: [] }); }}>
          <PlusIcon className="h-4 w-4" aria-hidden="true" />
          {t("threads.prepare.run.newThread")}
        </AppButton>
      ) : null}
      <Field labelHidden label={t("threads.search.label")}>
        {(control) => (
          <div className="relative">
            <MagnifyingGlassIcon className="app-icon-subtle pointer-events-none absolute left-2 top-1/2 h-4 w-4 -translate-y-1/2" aria-hidden="true" />
            <input
              {...control}
              type="search"
              value={queryText}
              onChange={(event) => { setQueryText(event.target.value); }}
              placeholder={t("threads.search.placeholder")}
              className={`${FORM_COMPACT_CONTROL_CLASS} pl-7`}
            />
          </div>
        )}
      </Field>
      <HostOfferInbox />
      <SidebarWaitingForYou projectId={projectId} />
      {searching ? (
        <ThreadSearchResults query={query} nameOf={people.nameOf} />
      ) : (
        <>
          <SegmentedControl
            label={t("threads.list.filterLabel")}
            options={THREAD_FILTERS.map((option) => ({ key: option, label: t(`threads.list.filters.${option}`) }))}
            selected={filter}
            onSelect={setFilter}
            fill
          />
          <ProjectThreads projectId={projectId} filter={filter} currentUserId={people.currentUserId} nameOf={people.nameOf} />
        </>
      )}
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
  const { state, reload } = useProjectThreads(projectId);
  const placements = useThreadPlacements(projectId);

  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact />;
  const shown = state.value.filter((summary) => matchesFilter(summary, filter, currentUserId));
  if (shown.length === 0) {
    return <p className="app-text-muted px-2 py-3 text-xs">{t(`threads.list.empty.${filter}`)}</p>;
  }
  const placed = shown.map((summary) => ({ summary, place: inboxPlace(placements.byThread.get(summary.threadId), placements.now) }));
  const rowsIn = (...places: readonly InboxPlace[]) => (
    <ul className="space-y-0.5">
      {placed
        .filter((row) => places.includes(row.place))
        .map(({ summary, place }) => (
          <ThreadListRow
            key={summary.threadId}
            summary={summary}
            hostName={summary.host === currentUserId ? null : nameOf(summary.host)}
            selected={summary.threadId === selectedThreadId}
            place={place}
            snoozedUntil={placements.byThread.get(summary.threadId)?.snoozedUntil ?? null}
            onPlace={(event, until) => { placements.place(summary.threadId, event, until); }}
          />
        ))}
    </ul>
  );
  const count = (place: InboxPlace) => placed.filter((row) => row.place === place).length;
  return (
    <nav aria-label={t("threads.list.title")} className="space-y-2">
      {placements.error === null ? null : <ErrorNotice error={placements.error} compact={true} />}
      {rowsIn("woke", "active")}
      <PlacedSection label={t("threads.list.placement.snoozed", { count: count("snoozed") })} count={count("snoozed")}>{rowsIn("snoozed")}</PlacedSection>
      <PlacedSection label={t("threads.list.placement.settled", { count: count("settled") })} count={count("settled")}>{rowsIn("settled")}</PlacedSection>
    </nav>
  );
}

/** Snoozed or settled Threads, out of the active list until opened here (F44). */
function PlacedSection({ label, count, children }: { label: string; count: number; children: ReactNode }) {
  if (count === 0) return null;
  return (
    <details className="group/placed">
      <summary className="app-text-muted cursor-pointer select-none px-2 py-1 text-xs font-semibold">{label}</summary>
      {children}
    </details>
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

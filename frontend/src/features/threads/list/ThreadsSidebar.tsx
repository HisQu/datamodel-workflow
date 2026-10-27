import { ChevronDownIcon, ChevronRightIcon, MagnifyingGlassIcon, PlusIcon } from "@heroicons/react/24/outline";
import { useEffect, useState, type DragEvent, type ReactNode } from "react";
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
import { threadSections, type PlacedThread, type ThreadSection } from "./threadSections";
import { planPinMove, planThreadDrop, type DropSection, type DropTarget } from "./threadDrops";
import { useStoredOpen } from "../../../ui/layout/useStoredOpen";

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
  const [dragged, setDragged] = useState<string | null>(null);

  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact />;
  const shown = state.value.filter((summary) => matchesFilter(summary, filter, currentUserId));
  if (shown.length === 0) {
    return <p className="app-text-muted px-2 py-3 text-xs">{t(`threads.list.empty.${filter}`)}</p>;
  }
  const sections = threadSections(shown, placements.byThread, placements.now);
  // Drops are planned on all the person's Threads, so the pins the filter hides keep their places.
  const allSections = threadSections(state.value, placements.byThread, placements.now);
  const shownPins = sections.pinned.map((pin) => pin.summary.threadId);
  const dropOn = (target: DropTarget) => {
    if (dragged !== null) placements.drop(planThreadDrop(allSections, dragged, target));
    setDragged(null);
  };
  const dropZone = (section: DropSection) => ({
    onDragOver: (event: DragEvent) => { if (dragged !== null) event.preventDefault(); },
    onDrop: (event: DragEvent) => { event.preventDefault(); dropOn({ section, beforeThreadId: null }); },
  });
  const rows = (threads: readonly PlacedThread[], section: ThreadSection) => (
    <ul className="space-y-0.5">
      {threads.map(({ summary, place, placement }, index) => (
        <ThreadListRow
          key={summary.threadId}
          summary={summary}
          hostName={summary.host === currentUserId ? null : nameOf(summary.host)}
          selected={summary.threadId === selectedThreadId}
          place={place}
          snoozedUntil={placement?.snoozedUntil ?? null}
          pinned={placement?.pinnedAt != null}
          onPlace={(event, until) => { placements.place(summary.threadId, event, until); }}
          drag={
            section === "working"
              ? undefined
              : {
                  onStart: () => { setDragged(summary.threadId); },
                  onEnd: () => { setDragged(null); },
                  ...(section === "pinned"
                    ? {
                        onDropOnRow: (before: boolean) => {
                          dropOn({ section: "pinned", beforeThreadId: before ? summary.threadId : (threads[index + 1]?.summary.threadId ?? null) });
                        },
                        onMove: (direction: "up" | "down") => { placements.drop(planPinMove(allSections, shownPins, summary.threadId, direction)); },
                      }
                    : {}),
                }
          }
        />
      ))}
    </ul>
  );
  return (
    <nav aria-label={t("threads.list.title")} className="space-y-2">
      {placements.error === null ? null : <ErrorNotice error={placements.error} compact={true} />}
      {sections.pinned.length === 0 ? (
        dragged === null ? null : (
          <p {...dropZone("pinned")} className="app-text-muted rounded border border-dashed px-2 py-2 text-xs">
            {t("threads.list.placement.dropToPin")}
          </p>
        )
      ) : (
        <section {...dropZone("pinned")} aria-label={t("threads.list.placement.pinned")} className="app-divider-bottom border-b pb-1">
          {rows(sections.pinned, "pinned")}
        </section>
      )}
      <div {...dropZone("active")} className={dragged === null ? undefined : "min-h-6 rounded outline-dashed outline-1"}>
        {rows(sections.active, "active")}
      </div>
      {SHELVES.map((shelf) => (
        <Shelf
          key={shelf}
          shelf={shelf}
          threads={sections[shelf]}
          selectedThreadId={selectedThreadId}
          dropZone={shelf === "settled" && dragged !== null ? dropZone("settled") : undefined}
        >
          {(threads) => rows(threads, shelf)}
        </Shelf>
      ))}
    </nav>
  );
}

/** T3 Code's shelves under the active list, each collapsed until opened. */
const SHELVES = ["working", "snoozed", "settled"] as const satisfies readonly ThreadSection[];

interface ShelfProps {
  shelf: (typeof SHELVES)[number];
  threads: readonly PlacedThread[];
  selectedThreadId: string | null;
  /** While a Thread is dragged: Settled takes it (T3 Code settles a Thread dropped there). */
  dropZone?: { onDragOver: (event: DragEvent) => void; onDrop: (event: DragEvent) => void } | undefined;
  children: (threads: readonly PlacedThread[]) => ReactNode;
}

/**
 * Working, Snoozed or Settled Threads, as T3 Code's shelves: collapsed by default, kept open
 * or closed in this browser, and while collapsed still showing the Thread that is open.
 */
function Shelf({ shelf, threads, selectedThreadId, dropZone, children }: ShelfProps) {
  const { t } = useTranslation();
  const [open, setOpen] = useStoredOpen(`dmw.threads.shelf.${shelf}`, false);
  if (threads.length === 0 && dropZone === undefined) return null;
  const shown = open ? threads : threads.filter((thread) => thread.summary.threadId === selectedThreadId);
  return (
    <section {...dropZone} className={dropZone === undefined ? undefined : "rounded outline-dashed outline-1"}>
      <button
        type="button"
        aria-expanded={open}
        onClick={() => { setOpen(!open); }}
        className="app-text-muted flex w-full items-center gap-1 rounded px-2 py-1 text-left text-xs font-semibold hover:underline"
      >
        {open ? <ChevronDownIcon className="h-3 w-3" aria-hidden="true" /> : <ChevronRightIcon className="h-3 w-3" aria-hidden="true" />}
        {t(`threads.list.placement.${shelf}`, { count: threads.length })}
      </button>
      {shown.length === 0 ? null : children(shown)}
    </section>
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

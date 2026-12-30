import { NONE_WAITING } from "../../../api/threads/statusForViewer";
import { XMarkIcon } from "@heroicons/react/20/solid";
import { MagnifyingGlassIcon } from "@heroicons/react/24/outline";
import { useEffect, useState, type DragEvent, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { useMatch, useSearchParams } from "react-router";
import { ROUTE_PATTERNS, RUNS_OF_WORKFLOW_PARAMETER } from "../../../shared/routing/appPaths";
import IconButton from "../../../ui/buttons/IconButton";
import { chipClassName } from "../../../ui/styles/chipStyles";
import { ItemReferenceName } from "../../items";
import { useProjects } from "../../../projects/projectContext";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { useMemberNames } from "../../../projects/members/useMemberNames";
import { useProjectThreads } from "../data/useProjectThreads";
import { useThreadPlacements } from "../data/useThreadPlacements";
import HostOfferInbox from "../hosting/HostOfferInbox";
import NewThreadButton from "./NewThreadButton";
import { revalidateReviewInbox, useReviewInbox } from "../../reviews";
import { runlessProposals, runlessWaiting } from "./runlessWaiting";
import WaitingItemRow from "./WaitingItemRow";
import SidebarShelf from "../../../ui/layout/SidebarShelf";
import ThreadListRow from "./ThreadListRow";
import ThreadSearchResults from "./ThreadSearchResults";
import Field from "../../../ui/forms/Field";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import ErrorNotice from "../../../errors/ErrorNotice";
import SettleWaitingRuns from "./SettleWaitingRuns";
import RoundFromRuns from "./RoundFromRuns";
import OptionLabel from "../../../ui/forms/OptionLabel";
import {
  THREAD_SECTIONS,
  threadSections,
  waitingForInput,
  type PlacedThread,
  type ThreadSection,
} from "./threadSections";
import { pinRowTarget, planPinMove, planThreadDrop, type DropSection, type DropTarget } from "./threadDrops";
import type { RunsOrder } from "../../../api/userPreferencesApi";
import { useUserPreferences } from "../../profile";

const SEARCH_DELAY_MILLISECONDS = 300;
const MINIMUM_QUERY_LENGTH = 2;

/**
 * The Threads section's sidebar, as T3 Code's: start, search, the inbox (what waits for you;
 * F108, "The sidebar IS the Inbox") and the project's Threads by section, Shared among them
 * (F109). An address that names a Workflow (`appPaths.runOfWorkflow`) lists only its Runs, by
 * section, until the person removes that filter (#192; IM-THREADS: filtering lives here). `toDecide` is what other
 * modules say waits for the person to decide, shown beside the host offers made to them (PRV-180); `batches` is the
 * project's batches, shown above the active Runs while the list is neither searched nor filtered.
 */
export default function ThreadsSidebar({ toDecide, batches }: { toDecide: ReactNode; batches?: BatchesSlot }) {
  const { t } = useTranslation();
  const projects = useProjects();
  const projectId = projects.selectedProjectId;
  const people = useMemberNames(projectId);
  const order = useUserPreferences().preferences.runsOrder;
  const [queryText, setQueryText] = useState("");
  const [query, setQuery] = useState("");
  // The filter stays while the person opens one of its Runs, whose address no longer names it;
  // removing it also removes it from the address, so a reload doesn't bring it back (Sol P2-6).
  const [searchParams, setSearchParams] = useSearchParams();
  const named = searchParams.get(RUNS_OF_WORKFLOW_PARAMETER);
  const [workflow, setWorkflow] = useState<string | null>(named);
  const [seen, setSeen] = useState(named);
  if (named !== seen) {
    setSeen(named);
    if (named !== null) setWorkflow(named);
  }

  useEffect(() => {
    const timer = setTimeout(() => {
      setQuery(queryText.trim());
    }, SEARCH_DELAY_MILLISECONDS);
    return () => {
      clearTimeout(timer);
    };
  }, [queryText]);

  // Without a project the page itself says what to do; the sidebar doesn't repeat it (TR-A2-02).
  if (projectId === null) return null;

  const searching = query.length >= MINIMUM_QUERY_LENGTH;
  return (
    <div className="space-y-3 px-3 py-4">
      <NewThreadButton projectId={projectId} fullWidth={true} />
      <Field labelHidden label={t("threads.search.label")}>
        {(control) => (
          <div className="relative">
            <MagnifyingGlassIcon
              className="app-icon-subtle pointer-events-none absolute left-2 top-1/2 h-4 w-4 -translate-y-1/2"
              aria-hidden="true"
            />
            <input
              {...control}
              type="search"
              value={queryText}
              onChange={(event) => {
                setQueryText(event.target.value);
              }}
              placeholder={t("threads.search.placeholder")}
              className={`${FORM_COMPACT_CONTROL_CLASS} pl-7`}
            />
          </div>
        )}
      </Field>
      <HostOfferInbox />
      {toDecide}
      {workflow === null || searching ? null : (
        <p className={chipClassName("neutral", "regular")}>
          <span className="truncate">
            {t("threads.list.ofWorkflow")} <ItemReferenceName reference={workflow} link={false} showVersion={false} />
          </span>
          <IconButton
            label={t("threads.list.allRuns")}
            className="h-4 w-4 shrink-0"
            onClick={() => {
              setWorkflow(null);
              if (named !== null)
                setSearchParams(
                  (current) => {
                    current.delete(RUNS_OF_WORKFLOW_PARAMETER);
                    return current;
                  },
                  { replace: true },
                );
            }}
          >
            <XMarkIcon className="h-3.5 w-3.5" aria-hidden="true" />
          </IconButton>
        </p>
      )}
      {searching ? (
        <ThreadSearchResults query={query} nameOf={people.nameOf} />
      ) : (
        <ProjectThreads
          projectId={projectId}
          currentUserId={people.currentUserId}
          nameOf={people.nameOf}
          workflow={workflow}
          order={order}
          batches={
            workflow === null
              ? batches?.({ projectId, currentUserId: people.currentUserId, nameOf: people.nameOf })
              : null
          }
        />
      )}
    </div>
  );
}

interface ProjectOfList {
  projectId: string;
  currentUserId: string | null;
  nameOf: (userId: string) => string;
}

type BatchesSlot = (shown: ProjectOfList) => ReactNode;

interface ProjectThreadsProps extends ProjectOfList {
  /** Only the Runs of this Workflow, by one of its versions; `null` for all. */
  workflow: string | null;
  /** The person's order, which also says which time each row shows. */
  order: RunsOrder;
  batches: ReactNode;
}

function ProjectThreads({ projectId, currentUserId, nameOf, workflow, order, batches }: ProjectThreadsProps) {
  const { t } = useTranslation();
  const threadMatch = useMatch(ROUTE_PATTERNS.thread);
  const offerMatch = useMatch(ROUTE_PATTERNS.threadHostOffer);
  const selectedThreadId = threadMatch?.params.threadId ?? offerMatch?.params.threadId ?? null;
  const { state, reload } = useProjectThreads(projectId, workflow);
  const placements = useThreadPlacements(projectId);
  const endsWaiting = useUserPreferences().preferences.settleWaiting === "end";
  // One Run is one row (Johannes, 4 Nov 23:04); what waits for the person and belongs to no listed Run is a row too.
  const inbox = useReviewInbox(projectId);
  useEffect(() => {
    revalidateReviewInbox(projectId);
  }, [projectId]);
  const [dragged, setDragged] = useState<string | null>(null);
  // While Runs are ticked for a reading round, each row is a tick (RoundFromRuns).
  const [ticked, setTicked] = useState<ReadonlySet<string> | null>(null);

  const runs = state.status === "loaded" ? state.value : [];
  const read = state.status === "loaded" && inbox?.status === "loaded" ? inbox.value : null;
  // What waits for the person is read apart from the Runs: a failed read says so, never "No Runs yet" (P-B).
  const inboxFailed =
    state.status === "loaded" && inbox?.status === "failed" ? (
      <ErrorNotice
        error={inbox.error}
        compact={true}
        onRetry={() => {
          revalidateReviewInbox(projectId);
        }}
      />
    ) : null;
  // The Runs module C says wait for the person, served with their inbox.
  const waitingRuns = read?.runsWaitingForYou ?? NONE_WAITING;
  const sections = threadSections(runs, placements.byThread, placements.now, currentUserId, order, waitingRuns);
  // Where a row's Settle says it ends the Run: the person's own Runs waiting for their input, as they chose (15 Dec).
  // Module C's Settle decides again, and ends only what the person was told it may end (`settleRuns`' `mayEnd`).
  const ending = new Set(
    endsWaiting
      ? waitingForInput(
          THREAD_SECTIONS.flatMap((section) => sections[section]),
          waitingRuns,
        ).map(({ summary }) => summary.threadId)
      : [],
  );
  // Shared Runs cover their work even inside collapsed host groups (Johannes, 5 Nov 15:35); module C says what a
  // settled one sets aside (1 Dec 13:15).
  const inView = [...sections.pinned, ...sections.active, ...sections.shared].map(({ summary }) => summary.threadId);
  // Filtered by a Workflow, the list holds its Runs only: what belongs to no Run waits in the unfiltered list.
  const runless = read === null || workflow !== null ? [] : runlessWaiting(read, new Set(inView));
  const waiting =
    runless.length === 0 ? null : (
      <ul className="space-y-0.5">
        {runless.map((item) => (
          <WaitingItemRow key={item.key} item={item} />
        ))}
      </ul>
    );
  const proposals =
    read === null || workflow !== null ? [] : runlessProposals(read, new Set(runs.map((run) => run.threadId)));
  const mine =
    proposals.length === 0 ? null : (
      <SidebarShelf
        storageKey="dmw.threads.shelf.myOpenProposals"
        title={t("reviews.collaboration.inbox.sections.myOpenProposals.shelf", { count: proposals.length })}
      >
        {(open) =>
          open ? (
            <ul className="space-y-0.5">
              {proposals.map((item) => (
                <WaitingItemRow key={item.key} item={item} />
              ))}
            </ul>
          ) : null
        }
      </SidebarShelf>
    );
  const nothing = runs.length === 0 && waiting === null && mine === null && inboxFailed === null;
  const pins = sections.pinned.map((pin) => pin.summary.threadId);
  // A Settle that settled a Run but couldn't end it names that Run (15 Dec: the end is never silently dropped).
  const settledNotEndedTitle = (threadId: string | null) => {
    const run = threadId === null ? undefined : runs.find((summary) => summary.threadId === threadId);
    return run === undefined ? undefined : t("threads.list.placement.settleNotEnded", { title: run.title });
  };
  const dropOn = (target: DropTarget) => {
    if (dragged !== null) placements.drop(planThreadDrop(sections, dragged, target), ending);
    setDragged(null);
  };
  const dropZone = (section: DropSection) => ({
    onDragOver: (event: DragEvent) => {
      if (dragged !== null) event.preventDefault();
    },
    onDrop: (event: DragEvent) => {
      event.preventDefault();
      dropOn({ section, beforeThreadId: null });
    },
  });
  const rows = (threads: readonly PlacedThread[], section: ThreadSection) =>
    ticked !== null ? (
      <ul className="space-y-0.5">
        {threads.map(({ summary }) => (
          <li key={summary.threadId}>
            <OptionLabel className="px-2 py-1 text-sm">
              <input
                type="checkbox"
                checked={ticked.has(summary.threadId)}
                onChange={(event) => {
                  const next = new Set(ticked);
                  if (event.target.checked) next.add(summary.threadId);
                  else next.delete(summary.threadId);
                  setTicked(next);
                }}
              />
              <span className="min-w-0 truncate">{summary.title}</span>
            </OptionLabel>
          </li>
        ))}
      </ul>
    ) : (
      <ul className="space-y-0.5">
        {threads.map(({ summary, place, placement, canSettle, canHide, shown }) => (
          <ThreadListRow
            key={summary.threadId}
            summary={summary}
            runsWaitingForYou={waitingRuns}
            ofWorkflow={workflow}
            hostName={summary.host === currentUserId ? null : nameOf(summary.host)}
            selected={summary.threadId === selectedThreadId}
            place={place}
            snoozedUntil={placement?.snoozedUntil ?? null}
            pinned={placement?.pinnedAt != null}
            canSettle={canSettle}
            canHide={canHide}
            endsOnSettle={ending.has(summary.threadId)}
            shown={shown}
            onPlace={(event, until) => {
              placements.place(summary.threadId, event, until, ending.has(summary.threadId));
            }}
            drag={
              // A filtered list moves nothing: a pin's place is among all pins (Sol on 1c37973bb, P2-1).
              section === "working" || workflow !== null
                ? undefined
                : {
                    onStart: () => {
                      setDragged(summary.threadId);
                    },
                    onEnd: () => {
                      setDragged(null);
                    },
                    ...(section === "pinned"
                      ? {
                          onDropOnRow: (upperHalf: boolean) => {
                            dropOn(pinRowTarget(sections, summary.threadId, upperHalf));
                          },
                          onMove: (direction: "up" | "down") => {
                            placements.drop(planPinMove(sections, pins, summary.threadId, direction), ending);
                          },
                        }
                      : {}),
                  }
            }
          />
        ))}
      </ul>
    );
  // One tree through every state of the Runs' read, so `batches` keeps its place and is never mounted anew.
  return (
    <nav aria-label={t("threads.list.title")} className="space-y-2">
      {state.status !== "loaded" ? (
        <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact />
      ) : nothing ? (
        <p className="app-text-muted px-2 py-3 text-xs">{t("threads.list.empty")}</p>
      ) : null}
      {placements.error === null || runs.length === 0 ? null : (
        <ErrorNotice
          error={placements.error.error}
          compact={true}
          title={settledNotEndedTitle(placements.error.settledNotEnded)}
        />
      )}
      {inboxFailed}
      {sections.pinned.length === 0 ? (
        dragged === null ? null : (
          <p {...dropZone("pinned")} className="app-text-muted rounded border border-dashed px-2 py-2 text-xs">
            {t("threads.list.placement.dropToPin")}
          </p>
        )
      ) : (
        <section
          {...dropZone("pinned")}
          aria-label={t("threads.list.placement.pinned")}
          className="app-divider-bottom border-b pb-1"
        >
          {rows(sections.pinned, "pinned")}
        </section>
      )}
      <div
        {...dropZone("active")}
        className={dragged === null ? undefined : "min-h-6 rounded outline-dashed outline-1"}
      >
        {runs.length === 0 ? null : (
          <>
            <SettleWaitingRuns
              runs={waitingForInput(sections.active, waitingRuns)}
              ends={endsWaiting}
              settleAll={(threadIds) => placements.settleAll(threadIds, endsWaiting)}
            />
            <RoundFromRuns projectId={projectId} ticked={ticked} onTicking={setTicked} />
          </>
        )}
        {waiting}
        {batches}
        {rows(sections.active, "active")}
      </div>
      {mine}
      {SHELVES.map((shelf) => (
        <Shelf
          key={shelf}
          shelf={shelf}
          threads={sections[shelf]}
          selectedThreadId={selectedThreadId}
          dropZone={shelf === "settled" && dragged !== null ? dropZone("settled") : undefined}
        >
          {(threads) =>
            shelf === "shared"
              ? [...new Set(threads.map(({ summary }) => summary.host))].map((hostId) => (
                  <SidebarShelf
                    key={hostId}
                    storageKey={`dmw.threads.shelf.shared.${projectId}.${hostId}`}
                    title={nameOf(hostId)}
                  >
                    {(open) =>
                      rows(
                        threads.filter(
                          ({ summary }) => summary.host === hostId && (open || summary.threadId === selectedThreadId),
                        ),
                        shelf,
                      )
                    }
                  </SidebarShelf>
                ))
              : rows(threads, shelf)
          }
        </Shelf>
      ))}
    </nav>
  );
}

/** T3 Code's shelves under the active list, each collapsed until opened; Shared is one (F109). */
const SHELVES = ["working", "shared", "snoozed", "settled", "hidden"] as const satisfies readonly ThreadSection[];

interface ShelfProps {
  shelf: (typeof SHELVES)[number];
  threads: readonly PlacedThread[];
  selectedThreadId: string | null;
  /** While a Thread is dragged: Settled takes it (T3 Code settles a Thread dropped there). */
  dropZone?: { onDragOver: (event: DragEvent) => void; onDrop: (event: DragEvent) => void } | undefined;
  children: (threads: readonly PlacedThread[]) => ReactNode;
}

/**
 * Working, Shared, Snoozed, Settled or Hidden Threads, as T3 Code's shelves: collapsed by default, kept open
 * or closed in this browser, and while collapsed still showing the Thread that is open.
 */
function Shelf({ shelf, threads, selectedThreadId, dropZone, children }: ShelfProps) {
  const { t } = useTranslation();
  if (threads.length === 0 && dropZone === undefined) return null;
  return (
    <SidebarShelf
      storageKey={`dmw.threads.shelf.${shelf}`}
      title={t(`threads.list.placement.${shelf}`, { count: threads.length })}
      dropZone={dropZone}
    >
      {(open) => {
        const shown = open ? threads : threads.filter((thread) => thread.summary.threadId === selectedThreadId);
        return shown.length === 0 ? null : children(shown);
      }}
    </SidebarShelf>
  );
}

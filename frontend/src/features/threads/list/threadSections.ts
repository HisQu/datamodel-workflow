import type { ThreadPlacement } from "../../../api/threads/placementsApi";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import type { RunsOrder } from "../../../api/userPreferencesApi";
import { statusForViewer } from "../../../api/threads/statusForViewer";
import { inboxPlace, type InboxPlace } from "./inboxPlacement";

/**
 * The person's Thread list in sections, as T3 Code's sidebar has them (F44; Johannes, 27 Oct:
 * "sorted and being pinnable in the sidebar like in t3 code ... by category"): Pinned, Active,
 * Working, Shared, Snoozed, Settled, Hidden, in that order. The one owner of which section a Thread is
 * in and of each section's order. Pure.
 *
 * A Thread is in the first that fits: snoozed, settled, pinned, shared (someone else hosts it;
 * F109, "Just because a thread was shared to us does not mean we can't do that through showing
 * it in a category on the left. Just like settled is one."), working, else active (Woke Threads
 * among them). Done, Ready and Closed are statuses, not sections: they show as the row's badge
 * in whichever section it is. One Run is one row, its review too (Johannes, 4 Nov 23:04).
 */
export type ThreadSection = "pinned" | "active" | "working" | "shared" | "snoozed" | "settled" | "hidden";

export const THREAD_SECTIONS: readonly ThreadSection[] = [
  "pinned",
  "active",
  "working",
  "shared",
  "snoozed",
  "settled",
  "hidden",
];

/** Which time a row shows: the one its section orders it by. */
type RowClock = RunsOrder | "settled" | "hidden";

export interface RowTime {
  readonly clock: RowClock;
  /** ISO 8601. */
  readonly at: string;
}

export interface PlacedThread {
  readonly summary: ThreadSummary;
  readonly placement: ThreadPlacement | undefined;
  readonly place: InboxPlace;
  /** The person may settle it: module C says so for what it does (`summary.canSettle`), and it is their own Run, as
   * module C requires (Johannes, 30 Nov 13:40: other people's Runs are hidden, not settled). */
  readonly canSettle: boolean;
  /** Someone else's Run: the person hides it, whatever it does, and unhides it (PRV-191). */
  readonly canHide: boolean;
  /** The time its row shows, which its section orders it by (`rowTime`). */
  readonly shown: RowTime;
}

export type ThreadSections = Readonly<Record<ThreadSection, readonly PlacedThread[]>>;

function sectionOf(thread: Omit<PlacedThread, "shown">): ThreadSection {
  if (thread.place === "settled") return thread.canHide ? "hidden" : "settled";
  if (thread.place === "snoozed") return "snoozed";
  if (thread.placement?.pinnedAt != null) return "pinned";
  if (thread.canHide) return "shared";
  // A turn waiting for a free slot on the host's PC starts by itself, as work does (X-2).
  const status = thread.summary.projection.display_status;
  return status === "working" || status === "waiting" ? "working" : "active";
}

const time = (iso: string | null | undefined): number => {
  const parsed = iso == null ? Number.NaN : Date.parse(iso);
  return Number.isNaN(parsed) ? 0 : parsed;
};

/** Newest first by `key`; ties by Thread ID, so the order is stable. */
function newestFirst(key: (thread: PlacedThread) => number) {
  return (left: PlacedThread, right: PlacedThread) =>
    key(right) - key(left) || left.summary.threadId.localeCompare(right.summary.threadId);
}

const latest = (...times: readonly (string | null | undefined)[]): string =>
  times.reduce<string>(
    (found, candidate) => (candidate != null && time(candidate) > time(found) ? candidate : found),
    "",
  );

/**
 * A Run's last activity, by module C's activity times (Sol S3), which move only with a turn or
 * what a person wrote, never with a notice nobody made, such as a connector going offline:
 * Working by the later of start and what a person last wrote; the others by the latest of start,
 * return, turn requested, turn finished and wake.
 */
function lastActivity(
  summary: ThreadSummary,
  placement: ThreadPlacement | undefined,
  section: ThreadSection,
  now: number,
): string {
  if (section === "working") return latest(summary.createdAt, summary.latestPersonWrittenAt);
  const woke =
    placement?.state === "woke"
      ? placement.wokeAt
      : placement?.state === "snoozed" && time(placement.snoozedUntil) <= now
        ? placement.snoozedUntil
        : null;
  return latest(
    summary.createdAt,
    placement?.returnedAt,
    summary.latestTurnRequestedAt,
    summary.latestTurnFinishedAt,
    woke,
  );
}

/**
 * The time a row shows: in Settled and Hidden since when, as T3 Code's settled rows; elsewhere the
 * person's order's (Johannes, 30 Nov 13:33: "by default sorted by when a Run's first message was
 * sent, not resorted by the last comment; last activity is a sorting option and a personal preference").
 */
function rowTime(
  summary: ThreadSummary,
  placement: ThreadPlacement | undefined,
  section: ThreadSection,
  order: RunsOrder,
  now: number,
): RowTime {
  if ((section === "settled" || section === "hidden") && placement?.settledAt != null)
    return { clock: section, at: placement.settledAt };
  return { clock: order, at: order === "started" ? summary.createdAt : lastActivity(summary, placement, section, now) };
}

const byShown = newestFirst((thread) => time(thread.shown.at));

/**
 * T3 Code's orders (its `Sidebar.logic` and `threadSort`): Active, Working and Shared by the time
 * each row shows (`rowTime`); Pinned by drag order, then newest Thread; Snoozed by wake time;
 * Settled and Hidden by since when.
 */
const ORDER: Readonly<Record<ThreadSection, (left: PlacedThread, right: PlacedThread) => number>> = {
  pinned: (left, right) => {
    // T3 Code's `threadSort`: dragged pins by their place, then the others newest Thread first.
    const leftRank = left.placement?.pinRank ?? Number.POSITIVE_INFINITY;
    const rightRank = right.placement?.pinRank ?? Number.POSITIVE_INFINITY;
    if (leftRank !== rightRank) return leftRank - rightRank;
    return newestFirst((thread) => time(thread.summary.createdAt))(left, right);
  },
  active: byShown,
  working: byShown,
  shared: byShown,
  snoozed: (left, right) =>
    time(left.placement?.snoozedUntil) - time(right.placement?.snoozedUntil) ||
    left.summary.threadId.localeCompare(right.summary.threadId),
  settled: newestFirst((thread) => time(thread.placement?.settledAt)),
  hidden: newestFirst((thread) => time(thread.placement?.settledAt)),
};

/**
 * `currentUserId`: whose list it is, so a Thread someone else hosts is Shared; `null` before the session is known.
 * `order`: the person's (`runsOrder`). `runsWaitingForYou`: the Runs module C says wait for the person (their inbox's).
 */
export function threadSections(
  threads: readonly ThreadSummary[],
  placements: ReadonlyMap<string, ThreadPlacement>,
  now: number,
  currentUserId: string | null,
  order: RunsOrder,
  runsWaitingForYou: ReadonlySet<string> = new Set(),
): ThreadSections {
  const sections: Record<ThreadSection, PlacedThread[]> = {
    pinned: [],
    active: [],
    working: [],
    shared: [],
    snoozed: [],
    settled: [],
    hidden: [],
  };
  for (const summary of threads) {
    const placement = placements.get(summary.threadId);
    const canSettle = summary.canSettle && currentUserId !== null && summary.host === currentUserId;
    const canHide = currentUserId !== null && summary.host !== currentUserId;
    const placed = { summary, placement, place: inboxPlace(placement, now), canSettle, canHide };
    const found = sectionOf(placed);
    // Shared waiting work stays with its host (Johannes, 5 Nov 15:35); a pin keeps its place, and a Run the person
    // settled or hid stays so while it waits (1 Dec 13:15; PRV-191); other waiting Runs retain their wake-to-Active
    // policy.
    const wakes = found === "active" || found === "working" || found === "snoozed";
    const section = wakes && runsWaitingForYou.has(summary.threadId) ? "active" : found;
    sections[section].push({ ...placed, shown: rowTime(summary, placement, section, order, now) });
  }
  for (const section of THREAD_SECTIONS) sections[section].sort(ORDER[section]);
  return sections;
}

/** The Runs whose row says Input, by the status module C serves the person (`statusForViewer`), and that they may
 * settle: what Settle all offers (Johannes, 1 Dec 13:07 with seven waiting Runs, and 13:15). Whether a settle also
 * ends one is module C's to decide (`settleRuns`). */
export function waitingForInput(
  placed: readonly PlacedThread[],
  runsWaitingForYou: ReadonlySet<string>,
): readonly PlacedThread[] {
  return placed.filter(
    ({ summary, canSettle }) => canSettle && statusForViewer(summary, runsWaitingForYou) === "input",
  );
}

/** The confirmed Runs split by whether they wait for input still: one answered while the dialog was open isn't settled. */
export function confirmedNow(confirmed: readonly PlacedThread[], waitingNow: readonly PlacedThread[]) {
  const waiting = new Set(waitingNow.map(({ summary }) => summary.threadId));
  return {
    stillWaiting: confirmed.filter(({ summary }) => waiting.has(summary.threadId)),
    noLongerWaiting: confirmed.filter(({ summary }) => !waiting.has(summary.threadId)),
  };
}

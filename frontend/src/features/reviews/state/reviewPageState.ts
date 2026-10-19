import type { ConflictLevel, Review } from "../../../api/content/reviewDecoders";

/**
 * What the curator does on a review page before deciding (UX-25, after v1's merge-review
 * cards: an open-decisions counter, "next unresolved", blocking findings): which items
 * they have looked at, which card is open, and whether they acknowledge what is open.
 *
 * Everything is tied to one head. When the change set gets a new head, marks and the
 * acknowledgement are cleared, because they were about content that changed (R-1).
 */
export interface ReviewPageState {
  readonly head: string | null;
  readonly seenItemIds: ReadonlySet<string>;
  readonly expandedItemId: string | null;
  readonly acknowledged: boolean;
}

export type ReviewPageEvent =
  | { readonly type: "headLoaded"; readonly head: string }
  | { readonly type: "itemToggled"; readonly itemId: string }
  | { readonly type: "itemSeen"; readonly itemId: string; readonly seen: boolean }
  | { readonly type: "acknowledgementChanged"; readonly acknowledged: boolean };

export const INITIAL_REVIEW_PAGE_STATE: ReviewPageState = {
  head: null,
  seenItemIds: new Set(),
  expandedItemId: null,
  acknowledged: false,
};

export function reviewPageReducer(state: ReviewPageState, event: ReviewPageEvent): ReviewPageState {
  switch (event.type) {
    case "headLoaded":
      return event.head === state.head
        ? state
        : { head: event.head, seenItemIds: new Set(), expandedItemId: state.expandedItemId, acknowledged: false };
    case "itemToggled":
      return { ...state, expandedItemId: state.expandedItemId === event.itemId ? null : event.itemId };
    case "itemSeen": {
      const seen = new Set(state.seenItemIds);
      if (event.seen) {
        seen.add(event.itemId);
      } else {
        seen.delete(event.itemId);
      }
      return { ...state, seenItemIds: seen };
    }
    case "acknowledgementChanged":
      return { ...state, acknowledged: event.acknowledged };
  }
}

/** The element ID of an item's card, so "next open item" can scroll to it. */
export const itemCardElementId = (itemId: string): string => `review-item-${itemId}`;

const SEVERITY: Readonly<Record<ConflictLevel, number>> = { conflict: 2, check: 1, info: 0 };

/** The most severe conflict level of the findings about one item, or `null`. */
export function itemLevel(review: Review, itemId: string): ConflictLevel | null {
  let level: ConflictLevel | null = null;
  for (const finding of review.conflictCheck?.findings ?? []) {
    if (finding.item?.itemId === itemId && (level === null || SEVERITY[finding.level] > SEVERITY[level])) {
      level = finding.level;
    }
  }
  return level;
}

/**
 * Items that need a look: changed items of the change set, and connected items with a
 * `conflict` or `check` finding, not yet marked as seen, most severe first.
 */
export function openItemIds(review: Review, state: ReviewPageState): readonly string[] {
  const ids = new Map<string, number>();
  for (const item of review.items) {
    ids.set(item.itemId, Math.max(ids.get(item.itemId) ?? 0, SEVERITY[itemLevel(review, item.itemId) ?? "info"]));
  }
  for (const finding of review.conflictCheck?.findings ?? []) {
    if (finding.item !== null && finding.level !== "info") {
      ids.set(finding.item.itemId, Math.max(ids.get(finding.item.itemId) ?? 0, SEVERITY[finding.level]));
    }
  }
  return [...ids.entries()]
    .filter(([itemId]) => !state.seenItemIds.has(itemId))
    .sort(([, left], [, right]) => right - left)
    .map(([itemId]) => itemId);
}

/** The open item after `current` in `openItemIds` order, wrapping round; `null` if none. */
export function nextOpenItemId(review: Review, state: ReviewPageState, current: string | null): string | null {
  const open = openItemIds(review, state);
  if (open.length === 0) {
    return null;
  }
  const index = current === null ? -1 : open.indexOf(current);
  return open[(index + 1) % open.length] ?? null;
}

/** Findings that stand in the way of a silent merge: conflicts, failing or missing checks. */
export function blockingCount(review: Review): number {
  const open = review.openFindings;
  return (
    open.conflictFindingCount +
    open.failingCheckIds.length +
    open.notRunnableCheckIds.length +
    (open.checkRunMissing ? 1 : 0) +
    (open.conflictCheckMissing ? 1 : 0)
  );
}

/** Whether the merge button may be pressed: the caller can merge, and acknowledged if needed. */
export function mergeReady(review: Review, state: ReviewPageState): boolean {
  return (
    review.changeSet.state === "open" &&
    review.summary.callerCanMerge &&
    state.head === review.head &&
    (!review.openFindings.needsAcknowledgement || state.acknowledged)
  );
}

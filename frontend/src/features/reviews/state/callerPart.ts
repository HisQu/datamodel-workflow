import type { Review } from "../../../api/content/reviewDecoders";

/**
 * How the caller stands to one changed item, from module B's own answers, never worked out again here: they curate it,
 * it is their own change they decide by merging (the merge route's own-work answer, ADR-0028 amendment of 14 Dec), or
 * others decide it.
 */
export type CallerPart = "curates" | "own_change" | "others";

export function callerPart(review: Review, itemId: string): CallerPart {
  if (review.summary.callerCurates.some((item) => item.itemId === itemId)) return "curates";
  return review.summary.callerOwnWork.some((item) => item.itemId === itemId) ? "own_change" : "others";
}

/**
 * Why a section's bar offers the caller no marks, for the items it shows: `null` on a change set already decided, where
 * nobody marks, `own_change` where each item is the caller's own change, else `not_curator`.
 */
export function unmarkedBecause(review: Review, itemIds: readonly string[]): "own_change" | "not_curator" | null {
  const { state } = review.changeSet;
  if (state !== "open" && state !== "sent_back") return null;
  const own = itemIds.length > 0 && itemIds.every((itemId) => callerPart(review, itemId) === "own_change");
  return own ? "own_change" : "not_curator";
}

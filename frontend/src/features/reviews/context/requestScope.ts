import type { ReviewUnit } from "../../../api/content/curationApi";
import type { ReviewRequest } from "../../../api/content/reviewCollaborationApi";
import type { CuratorAssignment } from "../../../api/curatorsApi";

/**
 * Review requests on the review page (curation-ui.md CU-10), pure: which requests concern
 * the unit in focus, and who curates which of its items, so the person asking sees whom a
 * request can hand the unit to. A request itself grants nothing.
 */

/** The conversation shows every request; a unit those for it or for the whole change set. */
export function requestsForUnit(requests: readonly ReviewRequest[], unit: ReviewUnit): readonly ReviewRequest[] {
  if (unit.kind === "conversation") {
    return requests;
  }
  return requests.filter((request) => request.unitKeys.length === 0 || request.unitKeys.includes(unit.key));
}

/** The IDs of the unit's items `userId` curates: by kind, or one item. */
export function curatedItemIds(assignments: readonly CuratorAssignment[], userId: string, items: ReviewUnit["items"]): readonly string[] {
  const mine = assignments.filter((assignment) => assignment.userId === userId);
  return items
    .filter((item) => mine.some((assignment) => assignment.itemKind === item.kind && (assignment.itemId === null || assignment.itemId === item.itemId)))
    .map((item) => item.itemId);
}

/** Open requests first, newest first within each state. */
export function orderedRequests(requests: readonly ReviewRequest[]): readonly ReviewRequest[] {
  return [...requests].sort((left, right) => Number(right.state === "open") - Number(left.state === "open") || right.at.localeCompare(left.at));
}

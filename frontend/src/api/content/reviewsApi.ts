import { jsonBody, requestJson, withQuery } from "../http/httpClient";
import { readReview, readReviewSubject, type Review, type ReviewSubject } from "./reviewDecoders";
import { readObject, readString } from "../http/jsonDecoding";
import type { VersionBump } from "./versionDecoders";

/**
 * Reviews of change sets (`docs/components/reviews.md`): read one, decide on exactly the
 * head the curator saw, and merge with an acknowledgement of what is open. Lists come with
 * the inbox (`reviewCollaborationApi`).
 * Every write names the head, so a decision on a head that moved is refused as stale.
 */

export type DecisionRequestKind = "approve" | "request_changes" | "scrap";

export interface MergeAcknowledgement {
  readonly checkRunId: string | null;
  readonly conflictCheckId: string | null;
  readonly note: string;
}

const changeSetPath = (changeSetId: string): `/${string}` => `/content/change-sets/${encodeURIComponent(changeSetId)}`;

export function getReview(changeSetId: string, signal?: AbortSignal): Promise<Review> {
  return requestJson({
    method: "GET",
    path: `${changeSetPath(changeSetId)}/review`,
    signal,
    decodeResponse: readReview,
  });
}

/** The Thread step that decides the change set while it is open, without working out what blocks its merge. */
export function getDecidingStep(changeSetId: string, signal?: AbortSignal): Promise<ReviewSubject | null> {
  return requestJson({
    method: "GET",
    path: withQuery(`${changeSetPath(changeSetId)}/review`, { merge_blocks: "false" }),
    signal,
    decodeResponse: (body) => {
      const review = readObject(body, "review");
      const view = readObject(review["review"], "change set view");
      const state = readString(readObject(view["change_set"], "change set"), "state");
      return state === "open" ? readReviewSubject(review["review_subject"]) : null;
    },
  });
}

export function decideOnReview(
  changeSetId: string,
  decision: { readonly kind: DecisionRequestKind; readonly reviewedHead: string; readonly comment: string },
): Promise<Review> {
  return requestJson({
    method: "POST",
    path: `${changeSetPath(changeSetId)}/decisions`,
    body: jsonBody({ kind: decision.kind, reviewed_head: decision.reviewedHead, comment: decision.comment }),
    decodeResponse: readReview,
  });
}

export function mergeReview(
  changeSetId: string,
  merge: {
    readonly reviewedHead: string;
    readonly reason: string;
    readonly acknowledgement: MergeAcknowledgement | null;
    /** The change line the new version labels show. */
    readonly changeLine: string;
    /** For the project content as a whole; `null` leaves DMW's proposal. */
    readonly versionBump: VersionBump | null;
    /** For each modified item; an item left out keeps DMW's proposal. */
    readonly itemBumps: Readonly<Record<string, VersionBump>>;
  },
): Promise<Review> {
  return requestJson({
    method: "POST",
    path: `${changeSetPath(changeSetId)}/merge`,
    body: jsonBody({
      reviewed_head: merge.reviewedHead,
      reason: merge.reason,
      acknowledgement:
        merge.acknowledgement === null
          ? null
          : {
              check_run_id: merge.acknowledgement.checkRunId,
              conflict_check_id: merge.acknowledgement.conflictCheckId,
              note: merge.acknowledgement.note,
            },
      release_note: merge.changeLine,
      version_bump: merge.versionBump,
      item_bumps: merge.itemBumps,
    }),
    decodeResponse: readReview,
  });
}

/**
 * Check the head again: its checks, then its conflict check (D-13). A head no check ran on merges only after this (R-3).
 * `once`: the review page's own start on an unchecked head, which the server runs at most once per head.
 */
export function checkAgain(changeSetId: string, { once = false }: { readonly once?: boolean } = {}): Promise<void> {
  return requestJson({
    method: "POST",
    path: withQuery(`${changeSetPath(changeSetId)}/checks`, { once: once ? "true" : null }),
    decodeResponse: () => undefined,
  });
}

/** Resubmit a change set that was sent back; it is checked again. */
export function resubmitChangeSet(changeSetId: string, reason: string): Promise<void> {
  return requestJson({
    method: "POST",
    path: `${changeSetPath(changeSetId)}/resubmit`,
    body: jsonBody({ reason }),
    decodeResponse: () => undefined,
  });
}

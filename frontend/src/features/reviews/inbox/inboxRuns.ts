import type { InboxEntry, KnowledgeInboxEntry } from "../../../api/content/reviewCollaborationApi";

/** The Run whose step decides a review waiting for the person; `null` when no Run's step decides it. */
export function decidingRunOfReview({ review }: InboxEntry): string | null {
  return review.reviewSubject?.threadId ?? null;
}

/** The Run that made a knowledge data result, the one whose step decides it. */
export function decidingRunOfResult({ source }: KnowledgeInboxEntry): string {
  return runOfEntry(source);
}

/** The Run of a Thread entry reference, `<thread>#<entry>`. */
export function runOfEntry(entry: string): string {
  return entry.split("#")[0] ?? entry;
}

import type { InboxEntry, KnowledgeInboxEntry } from "../../../api/content/reviewCollaborationApi";
import { parseResultKey } from "../../../shared/references/threadReferences";

/** The Run whose step decides a review waiting for the person; `null` when no Run's step decides it. */
export function decidingRunOfReview({ review }: InboxEntry): string | null {
  return review.reviewSubject?.threadId ?? null;
}

/** The Run that made a knowledge data result, the one whose step decides it. */
export function decidingRunOfResult({ source }: KnowledgeInboxEntry): string {
  return runOfEntry(source);
}

/** The Run of a Thread entry reference, `<thread>#<entry>`, or of a result key (`<thread>#<entry>/r<n>`); the text itself when it is neither. */
export function runOfEntry(entry: string): string {
  return parseResultKey(entry)?.entry.threadId ?? entry;
}

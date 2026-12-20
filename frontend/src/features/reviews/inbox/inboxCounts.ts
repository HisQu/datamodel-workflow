import type { Inbox } from "../../../api/content/reviewCollaborationApi";

/**
 * What waits for the person to answer (ADR-0031 D4): to decide, sent back to them, knowledge data to review, leaving
 * out what module C says they set aside by settling the Run that decides it (`setAside`).
 */
export function waitingCount(inbox: Inbox): number {
  const counted = [...inbox.waitingForMe, ...inbox.sentBackToMe, ...inbox.knowledgeData.waitingForMe];
  return counted.filter(({ setAside }) => !setAside).length;
}

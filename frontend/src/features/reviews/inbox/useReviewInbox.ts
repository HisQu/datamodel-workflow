import { useCallback, useEffect } from "react";
import { getInbox, type Inbox } from "../../../api/content/reviewCollaborationApi";
import { useLoad, type LoadHandle } from "../../../shared/loading/useLoad";
import { onChangeSetsChanged } from "../../changeSets/changeSetEvents";

/**
 * The project's review inbox (CU-10's sections), read again whenever a change set changes
 * here or in the other pane, so "My open proposals" shows a proposal as soon as it is saved
 * (TR-B3-04). The one reader of the inbox for every view that shows it.
 */
export function useReviewInbox(projectId: string): LoadHandle<Inbox> {
  const load = useCallback((signal: AbortSignal) => getInbox(projectId, signal), [projectId]);
  const handle = useLoad(load);
  const { refresh } = handle;
  useEffect(() => onChangeSetsChanged(refresh), [refresh]);
  return handle;
}

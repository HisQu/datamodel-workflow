import { useCallback } from "react";
import { listProjectItems, type ListedProjectItem } from "../../../api/content/authoring/processAuthoringApi";
import { listChangeSets, readChangeSetHead } from "../../../api/content/changeSetsApi";
import type { ChangeSetSummary } from "../../../api/content/reviewDecoders";
import { useSession } from "../../../session/sessionContext";
import { useLoad, type LoadState } from "../../../shared/loading/useLoad";

/**
 * The process library (authoring-ui.md AU-7): the project's items at `main`, and the items
 * the user's open change sets add or change, marked "proposed" with the change set. A
 * proposed version can be placed in a draft before it is merged; its review shows it.
 */
export interface LibraryItem extends ListedProjectItem {
  /** The user's open change set that proposes this version; `null` at `main`. */
  readonly proposedIn: Pick<ChangeSetSummary, "changeSetId" | "title"> | null;
}

export async function loadLibraryItems(projectId: string, userId: string | null, signal: AbortSignal): Promise<readonly LibraryItem[]> {
  const [main, open, sentBack] = await Promise.all([
    listProjectItems(projectId, null, signal),
    listChangeSets(projectId, "open", signal),
    listChangeSets(projectId, "sent_back", signal),
  ]);
  const atMain = new Set(main.items.map((item) => item.reference));
  const own = [...open, ...sentBack].filter((changeSet) => changeSet.openedBy === userId);
  const proposed = await Promise.all(
    own.map(async (changeSet) => {
      const head = await readChangeSetHead(changeSet.changeSetId, signal);
      const listing = await listProjectItems(projectId, head, signal);
      return listing.items.filter((item) => !atMain.has(item.reference)).map((item) => ({ ...item, proposedIn: { changeSetId: changeSet.changeSetId, title: changeSet.title } }));
    }),
  );
  return [...main.items.map((item) => ({ ...item, proposedIn: null })), ...proposed.flat()];
}

export function useLibraryItems(projectId: string): { readonly state: LoadState<readonly LibraryItem[]>; readonly reload: () => void } {
  const { session } = useSession();
  const userId = session.status === "signedIn" ? session.session.account.userId : null;
  const load = useCallback((signal: AbortSignal) => loadLibraryItems(projectId, userId, signal), [projectId, userId]);
  const { state, reload } = useLoad(load);
  return { state, reload };
}

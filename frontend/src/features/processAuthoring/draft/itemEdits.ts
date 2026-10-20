import type { ApiSchema } from "../../../api/apiSchema";
import { itemReferenceAt, readChangeSetHead, type ItemEdit } from "../../../api/content/changeSetsApi";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";

/**
 * Which item a draft saves (AU-3): a new item with the ID the form chose, or the next
 * version of an existing one, made on the version the user started from.
 */
export interface ItemTarget {
  readonly itemId: string;
  /** The `VersionRef` the draft started from; `null` for a new item. */
  readonly base: string | null;
}

/**
 * The edit that saves `content` as `target`, for a commit on `head` (`null`: the first
 * commit of a new change set, made on `main`). An existing item is replaced on the version
 * it has at that head, so earlier edits of the same change set stay; if the change set
 * removed it, the version the user started from is named and the server says why.
 */
export async function itemEditAt(projectId: string, head: string | null, target: ItemTarget, content: ApiSchema<"ItemContent">): Promise<ItemEdit> {
  const atHead = head === null ? null : await itemReferenceAt(projectId, head, target.itemId);
  if (target.base === null && atHead === null) {
    return { operation: "create", item_id: target.itemId, content };
  }
  const shown = target.base === null ? null : parseDocumentVersionRef(target.base)?.version ?? null;
  const basedOn = (atHead === null ? null : parseDocumentVersionRef(atHead)?.version) ?? shown;
  return { operation: "replace", item_id: target.itemId, content, based_on: basedOn };
}

/** The version an item has at a change set's head now, such as the step a form just saved. */
export async function referenceInChangeSet(projectId: string, changeSetId: string, itemId: string): Promise<string | null> {
  const head = await readChangeSetHead(changeSetId);
  return itemReferenceAt(projectId, head, itemId);
}

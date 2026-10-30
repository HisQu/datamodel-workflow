import { createContext, useContext } from "react";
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
  /** For a version this project doesn't hold, such as a library's: how it is derived instead. */
  readonly derivation?: Derivation;
}

/**
 * A draft of a version this project doesn't hold becomes this project's copy (ADR-0037 D7):
 * the server makes it under `itemId` and moves each Workflow on the way to `within` to it.
 */
export interface Derivation {
  readonly itemId: string;
  /** The Workflow version whose uses change; `null` makes only the copy. */
  readonly within: string | null;
}

/**
 * The Workflow version an edit changes things in: the one the Run runs, or the one an editor
 * opened. `null` outside such an edit, and inside an editor's own drawer, whose Workflow save
 * makes the Workflow's copy itself.
 */
export const DerivationRootContext = createContext<string | null>(null);

export function useDerivationRoot(): string | null {
  return useContext(DerivationRootContext);
}

/**
 * The edit that saves `content` as `target`, for a commit on `head` (`null`: the first
 * commit of a new change set, made on `main`). An existing item is replaced on the version
 * it has at that head, so earlier edits of the same change set stay; if the change set
 * removed it, the version the user started from is named and the server says why. A version
 * the project holds nowhere, neither at that head nor on `main`, is derived when the target
 * says how.
 */
export async function itemEditAt(projectId: string, head: string | null, target: ItemTarget, content: ApiSchema<"ItemContent">): Promise<ItemEdit> {
  const atHead = head === null ? null : await itemReferenceAt(projectId, head, target.itemId);
  if (target.base === null && atHead === null) {
    return { operation: "create", item_id: target.itemId, content };
  }
  if (target.base !== null && atHead === null && target.derivation !== undefined && (await itemReferenceAt(projectId, null, target.itemId)) === null) {
    return { operation: "derive", source: target.base, content, within: target.derivation.within, item_id: target.derivation.itemId };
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

/** The version a target's draft has in the change set: the item's own, or its copy's. */
export async function savedReference(projectId: string, changeSetId: string, target: ItemTarget): Promise<string | null> {
  const own = await referenceInChangeSet(projectId, changeSetId, target.itemId);
  if (own !== null || target.derivation === undefined) return own;
  return referenceInChangeSet(projectId, changeSetId, target.derivation.itemId);
}

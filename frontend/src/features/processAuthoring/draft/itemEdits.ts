import { createContext, useContext } from "react";
import type { ApiSchema } from "../../../api/apiSchema";
import { readAuthoredItem } from "../../../api/content/authoring/processAuthoringApi";
import { itemReferenceAt, readChangeSetHead, type ItemEdit } from "../../../api/content/changeSetsApi";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import { newItemId } from "../../../shared/references/itemIds";

/**
 * Which item a draft saves (AU-3): a new item with the ID the form chose, or the next
 * version of an existing one, made on the version the user started from.
 */
export interface ItemTarget {
  readonly itemId: string;
  /** The `VersionRef` the draft started from; `null` for a new item. */
  readonly base: string | null;
  /** How the draft becomes this project's copy instead, where it is one (ADR-0037 D7). */
  readonly derivation?: Derivation;
}

/**
 * A draft of a version this project doesn't hold, such as a library's, or one the person chose
 * to derive (F33), becomes this project's copy: the server makes it under `itemId` and moves
 * each Workflow on the way to `within` to it.
 */
export interface Derivation {
  readonly itemId: string;
  /** The Workflow version whose uses change; `null` makes only the copy. */
  readonly within: string | null;
  /** The person chose Derive: a copy even where the project holds the item. */
  readonly chosen: boolean;
}

/**
 * The Workflow version the person chose to derive within (F33): the Run's, carried by the
 * "Edit an item" step that the Run's Derive opened. `null` for any other edit.
 */
export const DerivationRootContext = createContext<string | null>(null);

export function useDerivationRoot(): string | null {
  return useContext(DerivationRootContext);
}

/** The derivation a form's draft of an existing item saves as, where it is one. */
export function derivationOf(chosenWithin: string | null, otherwiseWithin: string | null): Derivation {
  return chosenWithin === null ? { itemId: newItemId(), within: otherwiseWithin, chosen: false } : { itemId: newItemId(), within: chosenWithin, chosen: true };
}

/**
 * The edit that saves `content` as `target`, for a commit on `head` (`null`: the first
 * commit of a new change set, made on `main`). An existing item is replaced on the version
 * it has at that head, so earlier edits of the same change set stay; if the change set
 * removed it, the version the user started from is named and the server says why. A draft
 * the target derives is derived: where the person chose it, or where the project holds the
 * item neither at that head nor on `main`. Once the change set holds the copy, as after a save
 * whose answer failed, the copy is saved again, keeping the lineage the server recorded.
 */
export async function itemEditAt(projectId: string, head: string | null, target: ItemTarget, content: ApiSchema<"ItemContent">): Promise<ItemEdit> {
  const atHead = head === null ? null : await itemReferenceAt(projectId, head, target.itemId);
  if (target.base === null && atHead === null) {
    return { operation: "create", item_id: target.itemId, content };
  }
  const derivation = target.derivation;
  if (target.base !== null && derivation !== undefined) {
    const copy = head === null ? null : await itemReferenceAt(projectId, head, derivation.itemId);
    if (copy !== null) {
      return { operation: "replace", item_id: derivation.itemId, content: await withLineageOf(copy, content), based_on: parseDocumentVersionRef(copy)?.version ?? null };
    }
    if (derivation.chosen || (atHead === null && (await itemReferenceAt(projectId, null, target.itemId)) === null)) {
      return { operation: "derive", source: target.base, content, within: derivation.within, item_id: derivation.itemId };
    }
  }
  const shown = target.base === null ? null : parseDocumentVersionRef(target.base)?.version ?? null;
  const basedOn = (atHead === null ? null : parseDocumentVersionRef(atHead)?.version) ?? shown;
  return { operation: "replace", item_id: target.itemId, content, based_on: basedOn };
}

/** `content` with the `derived_from` the stored copy has, which the draft started without. */
async function withLineageOf(copy: string, content: ApiSchema<"ItemContent">): Promise<ApiSchema<"ItemContent">> {
  const stored = (await readAuthoredItem(copy)).content;
  if (content.kind === "workflow" && stored?.kind === "workflow") return { ...content, derived_from: stored.definition.derived_from };
  if (content.kind === "step" && stored?.kind === "step") return { ...content, definition: { ...content.definition, derived_from: stored.definition.derived_from ?? null } };
  return content;
}

/** The version an item has at a change set's head now, such as the step a form just saved. */
export async function referenceInChangeSet(projectId: string, changeSetId: string, itemId: string): Promise<string | null> {
  const head = await readChangeSetHead(changeSetId);
  return itemReferenceAt(projectId, head, itemId);
}

/** The version a target's draft has in the change set: the copy's where it was derived, else the item's own. */
export async function savedReference(projectId: string, changeSetId: string, target: ItemTarget): Promise<string | null> {
  const copy = target.derivation === undefined ? null : await referenceInChangeSet(projectId, changeSetId, target.derivation.itemId);
  return copy ?? referenceInChangeSet(projectId, changeSetId, target.itemId);
}

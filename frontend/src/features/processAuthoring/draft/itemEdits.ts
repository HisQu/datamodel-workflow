import { createContext, useContext } from "react";
import type { ApiSchema } from "../../../api/apiSchema";
import { itemReferenceAt, readChangeSetHead, type ItemEdit } from "../../../api/content/changeSetsApi";
import { readItemShowing } from "../../../api/content/itemsApi";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import { newItemId } from "../../../shared/references/itemIds";

/**
 * Which item a draft saves (AU-3): a new item with the ID the form chose, or the next
 * version of an existing one, made on the version the user started from. Where the project
 * doesn't hold it, such as a library's, the draft becomes this project's copy (ADR-0037 D7;
 * IM-PROJECTS, 24 Nov: DMW items are taken as the start of new ones): a step or Workflow by
 * its `derivation`, which module B records and continues; another kind as a plain new item
 * under `copyAs`, the source left as it is.
 */
export type ItemTarget =
  | { readonly itemId: string; readonly base: null }
  | {
      readonly itemId: string;
      /** The `VersionRef` the draft started from. */
      readonly base: string;
      readonly derivation: Derivation | null;
      /** Without a derivation: the ID of the copy a draft of an item the project doesn't hold is saved as. */
      readonly copyAs?: string;
    };

type ExistingItem = { readonly itemId: string; readonly reference: string } | null;

/**
 * A step's or Workflow's target, made once per form so a save tried again derives under the
 * same copy ID: a new item, or `base` changed as the Run's chosen Workflow version runs it,
 * if any. Module B continues only these kinds' copies: they record their source.
 */
export function derivingTargetOf(base: ExistingItem, chosenWithin: string | null): ItemTarget {
  return base === null
    ? { itemId: newItemId(), base: null }
    : { itemId: base.itemId, base: base.reference, derivation: derivationOf(chosenWithin, null) };
}

/** Another kind's target: a new item, the next version of `base`, or, where the project doesn't hold `base`, a copy made once per form. */
export function replacingTargetOf(base: ExistingItem): ItemTarget {
  return base === null
    ? { itemId: newItemId(), base: null }
    : { itemId: base.itemId, base: base.reference, derivation: null, copyAs: newItemId() };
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
  return chosenWithin === null
    ? { itemId: newItemId(), within: otherwiseWithin, chosen: false }
    : { itemId: newItemId(), within: chosenWithin, chosen: true };
}

/**
 * The edit that saves `content` as `target`, for a commit on `head` (`null`: the first
 * commit of a new change set, made on `main`). An existing item is replaced on the version
 * the user started from (content.md D-17): where the change set or `main` holds another, the
 * server refuses it, so no edit the user did not see is undone, and says why where the change
 * set removed the item. A form's own earlier save is no such edit (`OwnSaves`). A draft
 * the target derives is derived: where the person chose it, or where the project holds the
 * item neither at that head nor on `main`. Saved again, as after a save whose answer failed,
 * it is derived again under the same copy ID, which the server continues (ADR-0037 D7).
 * Another kind's draft of a library's item, which the project can't replace, is created as
 * the project's copy under `copyAs`; a later save changes that copy. A form's new item or copy
 * is saved as new: Content refuses a Workflow under a name one of the project's own holds, in
 * the change set or on `main`, with `workflow_name_held`, instead of continuing that one (the
 * orchestrator's decision of 25 Nov on E3).
 */
export async function itemEditAt(
  projectId: string,
  head: string | null,
  target: ItemTarget,
  content: ApiSchema<"ItemContent">,
): Promise<ItemEdit> {
  // Of a new change set, only the form's own new item is looked for on `main`: an earlier save of it may be merged.
  const atHead = head === null && target.base !== null ? null : await itemReferenceAt(projectId, head, target.itemId);
  if (target.base === null && atHead === null) {
    return { operation: "create", item_id: target.itemId, intent: "new", content };
  }
  const heldNowhere = async () => atHead === null && (await itemReferenceAt(projectId, null, target.itemId)) === null;
  if (target.base !== null && target.derivation !== null && (target.derivation.chosen || (await heldNowhere()))) {
    // Saved again where its copy is held, the derivation continues that copy, and says so (review of E3 round 3).
    const copySaved = (await itemReferenceAt(projectId, head, target.derivation.itemId)) !== null;
    return {
      operation: "derive",
      source: target.base,
      content,
      within: target.derivation.within,
      item_id: target.derivation.itemId,
      intent: copySaved ? "continue" : "new",
    };
  }
  if (
    target.base !== null &&
    target.derivation === null &&
    target.copyAs !== undefined &&
    atHead === null &&
    !(await isOwnItem(projectId, target.base))
  ) {
    // Saved again, the copy is the change set's or, once merged, main's: its next version.
    const copy =
      (await itemReferenceAt(projectId, head, target.copyAs)) ??
      (await itemReferenceAt(projectId, null, target.copyAs));
    if (copy !== null)
      return {
        operation: "replace",
        item_id: target.copyAs,
        content: copiedFrom(content, target.base),
        // The form has read no version of its own copy: `OwnSaves` names the one it wrote.
        based_on: null,
      };
    return { operation: "create", item_id: target.copyAs, intent: "new", content: copiedFrom(content, target.base) };
  }
  const read = target.base === null ? null : (parseDocumentVersionRef(target.base)?.version ?? null);
  return { operation: "replace", item_id: target.itemId, content, based_on: read };
}

/**
 * Whether `reference` is this project's own item, merged or still in a change set, rather than
 * one of a library it pins: Content names an item's own project first among those that show it
 * (`GET /content/items/{reference}/projects`, Q-37).
 */
export async function isOwnItem(projectId: string, reference: string, signal?: AbortSignal): Promise<boolean> {
  return (await readItemShowing(reference, signal)).ownProjectId === projectId;
}

/** A copy's content: an artifact lists the exact version it was made from in `derived_from` (processes.md, the artifact item kind). */
function copiedFrom(content: ApiSchema<"ItemContent">, source: string): ApiSchema<"ItemContent"> {
  if (content.kind !== "artifact") return content;
  const sources = content.derived_from;
  return sources.includes(source) ? content : { ...content, derived_from: [...sources, source] };
}

/** The version an item has at a change set's head now, such as the step a form just saved. */
export async function referenceInChangeSet(
  projectId: string,
  changeSetId: string,
  itemId: string,
): Promise<string | null> {
  const head = await readChangeSetHead(changeSetId);
  return itemReferenceAt(projectId, head, itemId);
}

/** The version a target's draft has in the change set: the copy's where it was derived, else the item's own. */
export async function savedReference(
  projectId: string,
  changeSetId: string,
  target: ItemTarget,
): Promise<string | null> {
  const copyId = target.base === null ? null : (target.derivation?.itemId ?? target.copyAs ?? null);
  const copy = copyId === null ? null : await referenceInChangeSet(projectId, changeSetId, copyId);
  return copy ?? referenceInChangeSet(projectId, changeSetId, target.itemId);
}

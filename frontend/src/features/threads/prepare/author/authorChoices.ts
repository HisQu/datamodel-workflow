import type { TFunction } from "i18next";
import type { ItemKind } from "../../../../api/content/reviewDecoders";
import { readableJsonText } from "../../../../shared/formatting/readableJson";
import { appPaths } from "../../../../shared/routing/appPaths";
import type { AppPath } from "../../../../shell/workspace";
import type { AuthorIntent, EditIntent, EditWay } from "../threadIntent";
import type { EditedItem } from "./editedItem";

/** Making or changing one item (F37, SB-10 to SB-12, SB-16): the same view for both. */
export type ItemIntent = AuthorIntent | EditIntent;

/** One stored item at its exact version, as an Edit or Ask action names it. */
export interface ItemAtVersion {
  readonly itemKind: ItemKind;
  readonly name: string;
  /** The item's `VersionRef`, `<item id>@<version>`. */
  readonly reference: string;
}

/** The way the caller asks for (F116), else the person chooses it; by hand, with what to add to a Workflow's draft; the Workflow version the item is changed in; the open change set it saves into. */
export interface EditRequest {
  readonly way?: EditWay;
  readonly carry?: string;
  readonly within?: string;
  readonly into?: string;
}

/** Work on `item`: Open, Edit and Ask lead to this one intent (SB-16); `request` names the way, else the person chooses it. */
export function editIntent(
  projectId: string,
  item: ItemAtVersion,
  returnTo: AppPath | null,
  request: EditRequest | null = null,
): EditIntent {
  const intent: EditIntent = {
    kind: "edit",
    projectId,
    returnTo,
    itemKind: item.itemKind,
    item: item.reference,
    name: item.name,
  };
  if (request === null) return intent;
  return {
    ...intent,
    ...(request.way === undefined ? {} : { way: request.way }),
    ...(request.carry === undefined ? {} : { carry: request.carry }),
    ...(request.within === undefined ? {} : { within: request.within }),
    ...(request.into === undefined ? {} : { into: request.into }),
  };
}

/**
 * "Ask the agent" from an item's form (F37, AU-2): a new item's draft, or a stored item's
 * pinned version with the form's content beside it, unsaved edits included. The agent's way
 * is the one asked for: nothing the person changed is left behind for a way by hand. The save
 * target goes along as the form shows it (`copyIn`, Content's rule, E3), so the agent proposes
 * the same change the form would save.
 */
export function askFromForm(
  projectId: string,
  returnTo: AppPath,
  itemKind: ItemKind,
  name: string,
  base: string | null,
  draft: unknown,
  copyIn: string | null,
): ItemIntent {
  if (base === null) return { kind: "author", projectId, returnTo, itemKind, draft, name };
  return {
    ...editIntent(projectId, { itemKind, name, reference: base }, returnTo, { way: "with_the_agent" }),
    draft,
    saveAs: copyIn === null ? "change" : "copy",
  };
}

/** The item an edit intent edits, with the Workflow version it is changed in. */
export function editedItemOfIntent(intent: EditIntent): EditedItem {
  return intent.within === undefined
    ? { kind: "item", reference: intent.item }
    : { kind: "item", reference: intent.item, within: intent.within };
}

const NEW_ITEM_FORMS: Partial<Readonly<Record<ItemKind, () => AppPath>>> = {
  workflow: appPaths.newWorkflow,
  step: appPaths.newStep,
  tool: appPaths.newTool,
  artifact: appPaths.newArtifact,
  skill: appPaths.newSkill,
  label_list: appPaths.newLabelList,
  capability_overrides: () => appPaths.newCapabilityOverrides(null),
};

/**
 * Where a new item is made by hand, if it has a form (F37: "a manual Workflow can make the same
 * item"; ADR-0031 D3's Workflow for it is not built yet): a Workflow in the graph editor, a tool
 * as its file. A form's own draft goes back to that form. An edit by hand needs no address: the
 * preparation shows the "Edit an item" step's view.
 */
export function newItemFormPath(intent: AuthorIntent): AppPath | null {
  if (intent.draft !== null) return intent.returnTo;
  return NEW_ITEM_FORMS[intent.itemKind]?.() ?? null;
}

/**
 * The prepared first message, ready to finish (AU-2): it names the item at its exact version,
 * so the agent reads exactly that version with `read_process_item`, and carries the form's draft.
 */
export function preparedMessage(intent: ItemIntent, t: TFunction): string {
  const kind = t(`authoring.ask.kinds.${intent.itemKind}`);
  if (intent.kind === "edit") {
    if (intent.draft !== undefined) {
      const target =
        intent.saveAs === undefined
          ? ""
          : t(intent.saveAs === "copy" ? "authoring.ask.saveAsCopy" : "authoring.ask.saveAsChange");
      return t("authoring.ask.aboutItemDraft", {
        kind,
        name: intent.name,
        reference: intent.item,
        target,
        draft: readableJsonText(intent.draft),
      });
    }
    if (intent.within !== undefined)
      return t("authoring.ask.aboutItemWithin", {
        kind,
        name: intent.name,
        reference: intent.item,
        within: intent.within,
      });
    return t("authoring.ask.aboutItem", { kind, name: intent.name, reference: intent.item });
  }
  if (intent.draft === null) {
    return t("authoring.ask.newItem", { kind });
  }
  return t("authoring.ask.aboutDraft", {
    kind,
    name: intent.name.trim() || "—",
    draft: readableJsonText(intent.draft),
  });
}

/** The generated title (F31). */
export function authoringTitle(intent: ItemIntent, t: TFunction): string {
  const name = intent.name.trim() || t(`authoring.ask.kinds.${intent.itemKind}`);
  return t(intent.kind === "edit" ? "threads.prepare.author.editTitle" : "threads.prepare.author.newTitle", { name });
}

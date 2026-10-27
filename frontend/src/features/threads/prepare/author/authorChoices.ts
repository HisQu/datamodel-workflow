import type { TFunction } from "i18next";
import type { ItemKind } from "../../../../api/content/reviewDecoders";
import { readableJsonText } from "../../../../shared/formatting/readableJson";
import { appPaths } from "../../../../shared/routing/appPaths";
import type { AppPath } from "../../../../shell/workspace";
import type { AuthorIntent, EditIntent } from "../threadIntent";

/** Making or changing one item (F37, SB-10 to SB-12, SB-16): the same view for both. */
export type ItemIntent = AuthorIntent | EditIntent;

/** One stored item at its exact version, as an Edit or Ask action names it. */
export interface ItemAtVersion {
  readonly itemKind: ItemKind;
  readonly name: string;
  /** The item's `VersionRef`, `<item id>@<version>`. */
  readonly reference: string;
}

/** Work on `item`: Open, Edit and Ask lead to this one intent (SB-16). */
export function editIntent(projectId: string, item: ItemAtVersion, returnTo: AppPath | null): EditIntent {
  return { kind: "edit", projectId, returnTo, itemKind: item.itemKind, item: item.reference, name: item.name };
}

/** Kinds with a form for their next version (AU-4, AU-5). */
const EDIT_FORM_KINDS: ReadonlySet<ItemKind> = new Set<ItemKind>(["step", "artifact", "label_list"]);

const NEW_ITEM_FORMS: Partial<Readonly<Record<ItemKind, () => AppPath>>> = {
  step: appPaths.newStep,
  artifact: appPaths.newArtifact,
  skill: appPaths.newSkill,
  label_list: appPaths.newLabelList,
  capability_overrides: () => appPaths.newCapabilityOverrides(null),
};

/**
 * Where the item is made by hand, if it has a form (F37: "a manual Workflow can make the same
 * item"): until P3 turns the forms into step views, by hand means the item's form. A form's
 * own draft goes back to that form.
 */
export function byHandPath(intent: ItemIntent): AppPath | null {
  if (intent.kind === "edit") {
    if (EDIT_FORM_KINDS.has(intent.itemKind)) return appPaths.itemEdit(intent.item);
    return intent.itemKind === "workflow" ? appPaths.workflowEdit(intent.item) : null;
  }
  if (intent.draft !== null) return intent.returnTo;
  return NEW_ITEM_FORMS[intent.itemKind]?.() ?? null;
}

/**
 * The prepared first message, ready to finish (AU-2): it names the item at its exact version,
 * so the agent reads exactly that version with `read_process_item`, or carries the form's draft.
 */
export function preparedMessage(intent: ItemIntent, t: TFunction): string {
  const kind = t(`authoring.ask.kinds.${intent.itemKind}`);
  if (intent.kind === "edit") {
    return t("authoring.ask.aboutItem", { kind, name: intent.name, reference: intent.item });
  }
  if (intent.draft === null) {
    return t("authoring.ask.newItem", { kind });
  }
  return t("authoring.ask.aboutDraft", { kind, name: intent.name.trim() || "—", draft: readableJsonText(intent.draft) });
}

/** The generated title (F31). */
export function authoringTitle(intent: ItemIntent, t: TFunction): string {
  const name = intent.name.trim() || t(`authoring.ask.kinds.${intent.itemKind}`);
  return t(intent.kind === "edit" ? "threads.prepare.author.editTitle" : "threads.prepare.author.newTitle", { name }).slice(0, 200);
}

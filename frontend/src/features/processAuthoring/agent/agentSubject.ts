import type { TFunction } from "i18next";
import type { ItemKind } from "../../../api/content/reviewDecoders";
import { readableJsonText } from "../../../shared/formatting/readableJson";

/**
 * What "Ask the agent" is about (AU-2): a stored item at its exact version, or a form's
 * draft that the agent should write instead ("Write it with the agent instead").
 */
export type AgentSubject =
  | { readonly kind: "item"; readonly itemKind: ItemKind; readonly name: string; readonly reference: string }
  | { readonly kind: "draft"; readonly itemKind: ItemKind; readonly name: string; readonly draft: unknown }
  /** A new item written with the agent: tools, skills, prompts and Workflows (AU-7). */
  | { readonly kind: "new"; readonly itemKind: ItemKind; readonly name: string };

/**
 * The first message, ready to finish: "About the step *Annotate the chapter* @ <ref>: ".
 * The full reference lets the agent read exactly that version with `read_process_item`.
 */
export function firstMessageOf(subject: AgentSubject, t: TFunction): string {
  const kind = t(`authoring.ask.kinds.${subject.itemKind}`);
  if (subject.kind === "new") {
    return t("authoring.ask.newItem", { kind });
  }
  if (subject.kind === "item") {
    return t("authoring.ask.aboutItem", { kind, name: subject.name, reference: subject.reference });
  }
  return t("authoring.ask.aboutDraft", { kind, name: subject.name.trim() || "—", draft: readableJsonText(subject.draft) });
}

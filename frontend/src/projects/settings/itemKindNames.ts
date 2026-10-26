import type { TFunction } from "i18next";
import { ITEM_KINDS } from "../../api/content/reviewDecoders";

/** Every kind a curator assignment can name: the project item kinds (from the API schema,
 * so a new kind appears here by itself), corpora (module B) and knowledge data (module D). */
export const CURATABLE_ITEM_KINDS: readonly string[] = [...ITEM_KINDS, "corpus", "knowledge_data"];

/** The translated name of an item kind; never its internal key (accounts.md PS-3). */
export function itemKindName(t: TFunction, itemKind: string): string {
  return t(`reviews.kinds.${itemKind}`, { defaultValue: t("projects.settings.otherKind") });
}

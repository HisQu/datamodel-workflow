import type { ApiSchema } from "../../apiSchema";
import type { LabelTexts } from "./processAuthoringApi";
import type { LabelListContent } from "./processContentDecoders";

/** A text a label has in more than one language; its key, examples and terms have none (processes.md P-21). */
export type LabelTextField = keyof LabelTexts;
type Translation = ApiSchema<"LabelListTranslation">;

/** Where a list's translation keeps each label text, by the label's key. */
const MEMBER_OF = {
  name: "label_names",
  description: "label_descriptions",
  guidelines: "label_guidelines",
} as const satisfies Readonly<Record<LabelTextField, keyof Translation>>;
export const LABEL_TEXT_FIELDS = Object.keys(MEMBER_OF) as readonly LabelTextField[];

/** A label's text in the list's translation into `language`; `undefined` where readers get the label's own. */
export function translatedLabelText(
  list: LabelListContent,
  language: string,
  key: string,
  field: LabelTextField,
): string | undefined {
  return list.translations?.[language]?.[MEMBER_OF[field]]?.[key];
}

/** The members of a translation that hold `texts`, each label's by its key; a member with none is left out. */
export function labelTextMembers(
  texts: readonly { readonly key: string; readonly texts: Partial<LabelTexts> }[],
): Partial<Translation> {
  return Object.fromEntries(
    LABEL_TEXT_FIELDS.flatMap((field) => {
      const written = texts.flatMap((label) => {
        const text = label.texts[field];
        return text === undefined ? [] : [[label.key, text] as const];
      });
      return written.length === 0 ? [] : [[MEMBER_OF[field], Object.fromEntries(written)] as const];
    }),
  );
}

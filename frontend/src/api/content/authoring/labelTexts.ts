import type { ApiSchema } from "../../apiSchema";
import { readObject, readString } from "../../http/jsonDecoding";
import type { LabelListContent } from "./processContentDecoders";

/** A label's name, description and guidelines as a person reads them. */
export type LabelTexts = ApiSchema<"LabelTextBody">;
/** Each label's texts by its key, in the person's language where the list has one (P-21), as the server gives them. */
export type ServedLabelTexts = ReadonlyMap<string, LabelTexts>;

/** A text a label has in more than one language; its key, examples and terms have none (processes.md P-21). */
export type LabelTextField = keyof LabelTexts;
type Translation = ApiSchema<"LabelListTranslation">;

/** Where a list's translation keeps each label text, by the label's key. */
export const LABEL_TEXT_MEMBERS = {
  name: "label_names",
  description: "label_descriptions",
  guidelines: "label_guidelines",
} as const satisfies Readonly<Record<LabelTextField, keyof Translation>>;
export const LABEL_TEXT_FIELDS = Object.keys(LABEL_TEXT_MEMBERS) as readonly LabelTextField[];

/** A label's text in the list's translation into `language`; `undefined` where readers get the label's own. */
export function translatedLabelText(
  list: LabelListContent,
  language: string,
  key: string,
  field: LabelTextField,
): string | undefined {
  return list.translations?.[language]?.[LABEL_TEXT_MEMBERS[field]]?.[key];
}

/** The members of a translation that hold `texts`, each label's by its key; a member with none is left out, unless
 * `stored` holds it empty. */
export function labelTextMembers(
  texts: readonly { readonly key: string; readonly texts: Partial<LabelTexts> }[],
  stored: Translation | undefined,
): Partial<Translation> {
  return Object.fromEntries(
    LABEL_TEXT_FIELDS.flatMap((field) => {
      const written = texts.flatMap((label) => {
        const text = label.texts[field];
        return text === undefined ? [] : [[label.key, text] as const];
      });
      const member = LABEL_TEXT_MEMBERS[field];
      if (written.length > 0) return [[member, Object.fromEntries(written)] as const];
      const kept = stored?.[member];
      return kept !== undefined && Object.keys(kept ?? {}).length === 0 ? [[member, kept] as const] : [];
    }),
  );
}

/** A label's texts as the person reads them: the server's, else the label's own words. */
export function labelAsRead(label: LabelListContent["labels"][number], served: ServedLabelTexts | null): LabelTexts {
  return served?.get(label.key) ?? label;
}

export function decodeLabelTexts(value: unknown): ServedLabelTexts | null {
  if (value === null || value === undefined) {
    return null;
  }
  return new Map(
    Object.entries(readObject(value, "label texts")).map(([key, texts]) => {
      const label = readObject(texts, "label texts");
      return [
        key,
        {
          name: readString(label, "name"),
          description: readString(label, "description"),
          guidelines: readString(label, "guidelines"),
        },
      ];
    }),
  );
}

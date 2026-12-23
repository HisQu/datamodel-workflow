import {
  LABEL_TEXT_FIELDS,
  labelTextMembers,
  translatedLabelText,
  type LabelTextField,
  type LabelTexts,
} from "../../../api/content/authoring/labelTexts";
import type { LabelListContent } from "../../../api/content/authoring/processContentDecoders";
import { newItemId } from "../../../shared/references/itemIds";
import type { FormLanguage } from "../draft/bilingualTexts";

export type Label = LabelListContent["labels"][number];
type Translation = NonNullable<LabelListContent["translations"]>[string];

/**
 * A label as its form edits it: with its texts in the other languages beside it, not under its key as the list stores
 * them. So they stay with a label whose key changes and go with one that is removed; left behind, they would name a
 * label the list has not, which the server refuses (P-21).
 */
export interface LabelRow {
  /** Stays with the row's editor when labels move or their keys change. */
  readonly id: string;
  readonly label: Label;
  readonly translated: Readonly<Record<string, Partial<LabelTexts>>>;
}

export interface LabelListDraft {
  /** The list as it was opened, whatever is typed since: what it held empty stays so. */
  readonly stored: LabelListContent;
  readonly list: LabelListContent;
  readonly rows: readonly LabelRow[];
}

const NEW_LABEL: Label = { key: "", name: "", description: "", guidelines: "", examples: [], ontology_terms: [] };

export function newLabelRow(label: Label = NEW_LABEL): LabelRow {
  return { id: newItemId(), label, translated: {} };
}

export function labelListDraft(list: LabelListContent): LabelListDraft {
  const languages = Object.keys(list.translations ?? {});
  const textsOf = (language: string, key: string): Partial<LabelTexts> =>
    Object.fromEntries(
      LABEL_TEXT_FIELDS.flatMap((field) => {
        const text = translatedLabelText(list, language, key, field);
        return text === undefined ? [] : [[field, text]];
      }),
    );
  return {
    stored: list,
    list,
    rows: list.labels.map((label) => ({
      ...newLabelRow(label),
      translated: Object.fromEntries(languages.map((language) => [language, textsOf(language, label.key)])),
    })),
  };
}

/** The list the draft saves. A language with a label's text but no name or description of the list keeps those empty,
 * which the form says to write (`incompleteLanguages`); one with no text left goes. */
export function labelListOf({ stored, list, rows }: LabelListDraft): LabelListContent {
  const { translations, ...own } = list;
  const languages = new Set([translations ?? {}, ...rows.map((row) => row.translated)].flatMap(Object.keys));
  const entries = [...languages].flatMap((language): [string, Translation][] => {
    const { name = "", description = "" } = translations?.[language] ?? {};
    const texts = rows.map((row) => ({ key: row.label.key, texts: row.translated[language] ?? {} }));
    const says = name !== "" || description !== "" || texts.some((label) => Object.keys(label.texts).length > 0);
    return says ? [[language, { name, description, ...labelTextMembers(texts, stored.translations?.[language]) }]] : [];
  });
  const labels = rows.map((row) => row.label);
  if (entries.length > 0) return { ...own, labels, translations: Object.fromEntries(entries) };
  // None left; a list that had none keeps saying so its way.
  if (stored.translations === undefined) return { ...own, labels };
  const hadNone = Object.keys(stored.translations ?? {}).length === 0;
  return { ...own, labels, translations: hadNone ? stored.translations : null };
}

/** What a language's column shows of a label's text: its translation, else in English the label's own. */
export function labelColumn(row: LabelRow, language: FormLanguage, field: LabelTextField): string {
  return row.translated[language]?.[field] ?? (language === "en" ? row.label[field] : "");
}

/** The row after `language`'s column wrote `value`: English is the label's own text, with any English translation of
 * it; another language's text goes once it is empty, and its readers get the label's own. */
export function withLabelColumn(row: LabelRow, language: FormLanguage, field: LabelTextField, value: string): LabelRow {
  const { [field]: before, ...others } = row.translated[language] ?? {};
  const label = language === "en" ? { ...row.label, [field]: value } : row.label;
  const texts = value === "" || (language === "en" && before === undefined) ? others : { ...others, [field]: value };
  return { ...row, label, translated: { ...row.translated, [language]: texts } };
}

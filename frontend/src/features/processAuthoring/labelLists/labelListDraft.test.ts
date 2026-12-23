// Spec: processes.md P-21 (a list's and its labels' texts in more languages, each falling back to its own) and WD-1+3
// D-9 (both languages side by side; an older English entry never shadows the edit). Fictional labels.
import { expect, it } from "vitest";
import type { LabelListContent } from "../../../api/content/authoring/processContentDecoders";
import { withItemText } from "../draft/bilingualTexts";
import { labelColumn, labelListDraft, labelListOf, withLabelColumn, type LabelRow } from "./labelListDraft";

const LIST: LabelListContent = {
  kind: "label_list",
  name: "Fictional labels",
  description: "Of an invented register.",
  labels: ["person", "place"].map((key) => ({
    key,
    name: key,
    description: `A ${key}.`,
    guidelines: "",
    examples: [],
    ontology_terms: [],
  })),
  translations: {
    de: { name: "Erfunden", description: "Erfunden.", label_names: { person: "Mensch" } },
    en: { name: "Fictional", description: "Fictional.", label_names: { person: "Human" } },
    fr: { name: "Fictif", description: "Fictif.", label_descriptions: { place: "Un lieu." } },
  },
  lifecycle: { state: "active" },
};

/** The list saved after the first label's row became `edit` of it. */
function savedAfter(edit: (row: LabelRow) => LabelRow, list = LIST): LabelListContent {
  const draft = labelListDraft(list);
  return labelListOf({ ...draft, rows: draft.rows.map((row, index) => (index === 0 ? edit(row) : row)) });
}

it("saves every member and language of an unedited list as it was", () => {
  expect(savedAfter((row) => row)).toEqual(LIST);
  const { translations: _none, ...plain } = LIST;
  expect(savedAfter((row) => row, plain)).toEqual(plain);
});

it("shows a language's own text, and nothing where its readers get the label's", () => {
  const [person, place] = labelListDraft(LIST).rows;
  if (person === undefined || place === undefined) throw new Error("two labels");
  expect([labelColumn(person, "de", "name"), labelColumn(person, "en", "name")]).toEqual(["Mensch", "Human"]);
  expect([labelColumn(place, "de", "name"), labelColumn(place, "en", "name")]).toEqual(["", "place"]);
});

it("writes English into the label and its English entry, and drops a German text that was cleared", () => {
  const english = savedAfter((row) => withLabelColumn(row, "en", "name", "Someone"));
  expect(english.labels[0]?.name).toBe("Someone");
  expect(english.translations?.["en"]?.label_names).toEqual({ person: "Someone" });
  const cleared = savedAfter((row) => withLabelColumn(row, "de", "name", ""));
  expect(cleared.translations?.["de"]).toEqual({ name: "Erfunden", description: "Erfunden." });
});

it("starts a language with a label's first text, its list's name still to write", () => {
  const { translations: _none, ...plain } = LIST;
  const started = savedAfter((row) => withLabelColumn(row, "de", "description", "Ein Mensch."), plain);
  expect(started.translations).toEqual({
    de: { name: "", description: "", label_descriptions: { person: "Ein Mensch." } },
  });
});

it("drops a language whose first text was cleared again, also after the list's own texts changed", () => {
  const { translations: _none, ...plain } = LIST;
  const opened = labelListDraft(plain);
  const row = opened.rows[0];
  if (row === undefined) throw new Error("a label");
  const german = { ...opened, rows: [withLabelColumn(row, "de", "name", "Mensch"), ...opened.rows.slice(1)] };
  const described = { ...german, list: withItemText(labelListOf(german), "en", "description", "Reworded.") };
  const cleared = described.rows.map((entry) => withLabelColumn(entry, "de", "name", ""));
  expect(labelListOf({ ...described, rows: cleared })).toEqual({ ...plain, description: "Reworded." });
});

it("keeps what another language holds, empty or not, when a German text changes", () => {
  const french = { name: "Fictif", description: "", label_names: {} };
  const stored = { ...LIST, translations: { ...LIST.translations, fr: french } };
  const saved = savedAfter((row) => withLabelColumn(row, "de", "guidelines", "Nur Namen."), stored);
  expect(saved.translations?.["fr"]).toEqual(french);
  expect(savedAfter((row) => withLabelColumn(row, "en", "name", "Someone"), { ...LIST, translations: {} })).toEqual(
    expect.objectContaining({ translations: {} }),
  );
});

it("keeps both labels' texts apart while one key is typed through the other's", () => {
  const draft = labelListDraft(LIST);
  const typed = (key: string) => (row: LabelRow, index: number) =>
    index === 0 ? { ...row, label: { ...row.label, key } } : row;
  const through = draft.rows.map(typed("place")).map(typed("placeholder"));
  expect(labelListOf({ ...draft, rows: through }).translations).toMatchObject({
    de: { label_names: { placeholder: "Mensch" } },
    fr: { label_descriptions: { place: "Un lieu." } },
  });
});

import fs from "node:fs";
import { expect, it } from "vitest";
import { formatEditedItem, parseEditedItem, type EditedItem } from "./editedItem";

interface GoldenCase {
  readonly text: string;
  readonly parsed: { readonly item: string; readonly within: string | null; readonly term: string | null } | null;
}

const goldenFile = new URL("../../../../../../schema/edited-items/golden.json", import.meta.url);
const golden = JSON.parse(fs.readFileSync(goldenFile, "utf8")) as { readonly cases: readonly GoldenCase[] };

/** The edited item in the golden file's shape, which the server's test reads too. */
function goldenShape(edited: EditedItem | null): GoldenCase["parsed"] {
  if (edited === null) return null;
  return edited.kind === "term"
    ? { item: edited.module, within: null, term: edited.iri }
    : { item: edited.reference, within: edited.within ?? null, term: null };
}

// Spec: Sol R3-5: the web app reads every golden case as the server does (schema/edited-items/golden.json).
it.each(golden.cases.map((testCase) => [testCase.text.slice(-24), testCase] as const))(
  "reads the golden edited item …%s as the server does",
  (_name, testCase) => {
    expect(goldenShape(parseEditedItem(testCase.text))).toEqual(testCase.parsed);
  },
);

// Spec: what an edit names is written back exactly as it was read, so the Thread's input stays the text it was given.
it.each(
  golden.cases
    .filter((testCase) => testCase.parsed !== null)
    .map((testCase) => [testCase.text.slice(-24), testCase.text] as const),
)("writes the golden edited item …%s back as it reads it", (_name, text) => {
  const edited = parseEditedItem(text);
  expect(edited === null ? null : formatEditedItem(edited)).toBe(text);
});

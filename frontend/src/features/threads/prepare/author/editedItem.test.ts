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
  return edited.kind === "term" ? { item: edited.module, within: null, term: edited.iri } : { item: edited.reference, within: edited.within ?? null, term: null };
}

// Spec: Sol R3-5: the web app reads every golden case as the server does (schema/edited-items/golden.json).
it.each(golden.cases.map((testCase) => [testCase.text.slice(-24), testCase] as const))("reads the golden edited item …%s as the server does", (_name, testCase) => {
  expect(goldenShape(parseEditedItem(testCase.text))).toEqual(testCase.parsed);
});

const TERM = "https://example.invalid/fictional#Letter";

it("names an item at its version, or a term in the module version its edits go into, and reads both back", () => {
  expect(formatEditedItem({ kind: "item", reference: "step-1@a" })).toBe("step-1@a");
  expect(formatEditedItem({ kind: "term", module: "module-1@b", iri: TERM })).toBe(`module-1@b#${TERM}`);
  expect(parseEditedItem("step-1@a")).toEqual({ kind: "item", reference: "step-1@a" });
  expect(parseEditedItem(`module-1@b#${TERM}`)).toEqual({ kind: "term", module: "module-1@b", iri: TERM });
});

it("names nothing without an exact version or with a fragment that is no IRI", () => {
  expect(parseEditedItem("step-1")).toBeNull();
  expect(parseEditedItem("module-1@b#body/1")).toBeNull();
});

it("names an item changed as a Workflow version runs it, which a library item is derived within (ADR-0037 D7)", () => {
  const edited = { kind: "item", reference: "step-1@a", within: "root-1@b" } as const;
  expect(formatEditedItem(edited)).toBe("step-1@a within root-1@b");
  expect(parseEditedItem("step-1@a within root-1@b")).toEqual(edited);
  expect(parseEditedItem("step-1@a within root-1")).toBeNull();
  expect(parseEditedItem("step-1@a within root-1@b within root-2@c")).toBeNull();
});

// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ItemChange } from "../../../api/content/reviewDecoders";
import TextFieldDiffs from "./TextFieldDiffs";

/**
 * Spec: an annotation set reads in the review as it reads everywhere else, its text with the spans and their labels,
 * never as its stored JSON (#239); a changed set shows the version before and after, so a removed span or a changed
 * label is seen (Sol r1). Fictional data.
 */

const annotations = (label: string) => ({
  kind: "artifact",
  name: "Annotations of V12/0001",
  media_type: "application/json",
  schema: "dmw-annotation-set/1",
  content: { spans: [{ start: 0, end: 5, label }] },
});
const pair = vi.hoisted(() => ({ before: {}, after: {} }));

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../../api/content/itemsApi", async (original) => ({ ...await original<object>(), getItemVersionPair: () => Promise.resolve(pair) }));
vi.mock("../../items", async (original) => ({
  ...await original<object>(),
  ArtifactContentView: ({ artifact }: { artifact: { content: unknown } }) => `spans ${JSON.stringify(artifact.content)}`,
}));

const item: ItemChange = { kind: "artifact", itemId: "a", change: "modified", name: "Annotations of V12/0001", oldReference: "a@1", newReference: "a@2", triples: null, changedFields: ["content"], librarySource: null };

let container: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  root = createRoot(container);
});
afterEach(() => {
  act(() => { root.unmount(); });
  vi.unstubAllGlobals();
});

it("shows a changed annotation set before and after, as spans and not as JSON lines", async () => {
  pair.before = { definition: annotations("Monk") };
  pair.after = { definition: annotations("Abbot") };
  await act(async () => { root.render(createElement(TextFieldDiffs, { item, fields: ["content"] })); await Promise.resolve(); });

  const text = container.textContent;
  expect(text.indexOf("reviews.curation.before")).toBeLessThan(text.indexOf("Monk"));
  expect(text.indexOf("reviews.curation.after")).toBeLessThan(text.indexOf("Abbot"));
  expect(text.indexOf("Monk")).toBeLessThan(text.indexOf("Abbot"));
  expect(text).not.toContain("reviews.item.textFields");
});

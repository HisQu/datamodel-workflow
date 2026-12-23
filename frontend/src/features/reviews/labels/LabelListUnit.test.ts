// @vitest-environment happy-dom
// Spec: curation-ui.md CU-4 (the labels a review shows as changed are the effective ones, not the file) and P-21: a
// German text that changed is what German readers get, so the review shows it; it said "No label changed". Fictional.
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import { getItemVersionPair, type ItemVersion } from "../../../api/content/itemsApi";
import type { ItemChange } from "../../../api/content/reviewDecoders";
import i18n from "../../../i18n";
import { fictionalReview } from "../state/reviewFixtures";
import LabelListUnit from "./LabelListUnit";

vi.mock("../../../api/content/itemsApi", async (original) => ({ ...(await original()), getItemVersionPair: vi.fn() }));
vi.mock("../conflicts/conflictTermNames", () => ({ useReviewTermNames: () => ({}) }));

const list = (listName: string, labelName: string) =>
  ({
    definition: {
      kind: "label_list",
      name: "Fictional labels",
      description: "",
      labels: [{ key: "person", name: "Person", description: "", guidelines: "", examples: [], ontology_terms: [] }],
      translations: { de: { name: listName, description: "Erfunden.", label_names: { person: labelName } } },
    },
  }) as unknown as ItemVersion;
const ITEM: ItemChange = {
  kind: "label_list",
  itemId: "labels",
  change: "modified",
  name: "Fictional labels",
  oldReference: "labels@a",
  newReference: "labels@b",
  triples: null,
  changedFields: ["translations"],
  librarySource: null,
};

it("shows a reworded German text of a label and of the list, with its language", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  vi.mocked(getItemVersionPair).mockResolvedValue({
    before: list("Erfundene Labels", "Mensch"),
    after: list("Erfundene Etiketten", "Person (Mensch)"),
  });
  const host = document.createElement("div");
  const root = createRoot(host);
  await act(async () => {
    const props = { item: ITEM, review: fictionalReview(), canEdit: false, onChanged: () => undefined };
    root.render(createElement(LabelListUnit, props));
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  const rows = [...host.querySelectorAll("dl > div")].map((row) => row.textContent);
  expect(rows).toEqual(["Name · DeutschErfundene Labels Erfundene Etiketten", "Name · DeutschMensch Person (Mensch)"]);
  expect(host.textContent).not.toContain(i18n.t("reviews.collaboration.labels.noLabelChange"));
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  vi.unstubAllGlobals();
});

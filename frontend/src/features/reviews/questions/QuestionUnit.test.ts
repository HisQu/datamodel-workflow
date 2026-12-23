// @vitest-environment happy-dom
// Spec: curation-ui.md CU-3 and IM-THREAD ("what changes in readable terms"): a change set's question is read where it
// is reviewed, on the review page and on its Run's result card, without opening its stored file. Fictional data.
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import { getItemVersionById, getItemVersionPair, type ItemVersion } from "../../../api/content/itemsApi";
import type { QuestionContent } from "../../../api/content/questionContent";
import { BARE_QUESTION } from "../../../api/content/questionFixtures";
import type { ItemChange } from "../../../api/content/reviewDecoders";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { ItemNameContext, type ItemNameCache } from "../../items";
import ItemUnit from "../focus/ItemUnit";
import { fictionalReview } from "../state/reviewFixtures";

vi.mock("../../../api/content/itemsApi", async (original) => ({
  ...(await original()),
  getItemVersionPair: vi.fn(),
  getItemVersionById: vi.fn(),
}));
vi.mock("../conflicts/conflictTermNames", () => ({ useReviewTermNames: () => ({}) }));

const REFERENCE = "0192f0c6-0000-7000-8000-0000000000e1@1111111111111111111111111111111111111111";
const ITEM: ItemChange = {
  kind: "competency_question",
  itemId: "0192f0c6-0000-7000-8000-0000000000e1",
  change: "added",
  name: "Which places lack a name?",
  oldReference: null,
  newReference: REFERENCE,
  triples: null,
  changedFields: ["example_answer", "question", "sparql", "test_data"],
  librarySource: null,
};
const QUESTION: QuestionContent = {
  ...BARE_QUESTION,
  example_answer: "The fictional abbey of Sonstwo.",
  sparql: "ASK { ?place a <urn:Place> }",
  test_data: "0192f0c6-0000-7000-8000-0000000000e2",
};

it.each([
  ["on the review page", { canEdit: false, onChanged: () => undefined }],
  ["on its Run's result card", null],
])("reads a proposed question %s", async (_where, edits) => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  vi.mocked(getItemVersionPair).mockResolvedValue({
    before: null,
    after: { question: QUESTION } as unknown as ItemVersion,
  });
  vi.mocked(getItemVersionById).mockResolvedValue({
    name: "A place without a name",
    reference: "0192f0c6-0000-7000-8000-0000000000e2@2222222222222222222222222222222222222222",
  } as unknown as ItemVersion);
  const host = document.createElement("div");
  const root = createRoot(host);
  try {
    await act(async () => {
      root.render(
        withWorkspace(
          createElement(
            MemoryRouter,
            null,
            createElement(
              ItemNameContext.Provider,
              { value: { nameOf: () => Promise.resolve(null) } as unknown as ItemNameCache },
              createElement(ItemUnit, { item: ITEM, review: fictionalReview(), edits }),
            ),
          ),
        ),
      );
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    // What stands outside the closed technical details.
    host.querySelector("details")?.remove();
    expect(host.textContent).toContain("The fictional abbey of Sonstwo.");
    expect(host.textContent).toContain("ASK { ?place a <urn:Place> }");
    // The test example it is asked over by its name, read at the version under review.
    expect(host.textContent).toContain("A place without a name");
    expect(vi.mocked(getItemVersionById).mock.lastCall?.slice(0, 3)).toEqual(["p", QUESTION.test_data, "h1"]);
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    vi.unstubAllGlobals();
  }
});

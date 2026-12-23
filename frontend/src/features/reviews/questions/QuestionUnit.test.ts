// @vitest-environment happy-dom
// Spec: curation-ui.md CU-3 and IM-THREAD ("what changes in readable terms"): a change set's question is read where it
// is reviewed, on the review page and on its Run's result card, without opening its stored file. Fictional data.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { getItemVersionById, getItemVersionPair, type ItemVersion } from "../../../api/content/itemsApi";
import type { QuestionContent } from "../../../api/content/questionContent";
import { BARE_QUESTION } from "../../../api/content/questionFixtures";
import type { ItemChange } from "../../../api/content/reviewDecoders";
import type { ProblemDetails } from "../../../api/http/problemDetails";
import { UiErrorException } from "../../../errors/uiError";
import i18n from "../../../i18n";
import { ShownReports } from "../../../shared/loading/shownToConfirm";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { ItemNameContext, type ItemNameCache } from "../../items";
import ItemUnit, { type ItemEdits } from "../focus/ItemUnit";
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

const EXAMPLE = {
  name: "A place without a name",
  reference: "0192f0c6-0000-7000-8000-0000000000e2@2222222222222222222222222222222222222222",
} as unknown as ItemVersion;
const NOT_FOUND = new UiErrorException({
  kind: "problem",
  problem: { code: "resource_not_found", status: 404, details: {} } as unknown as ProblemDetails,
});

let host: HTMLDivElement;
let root: Root;
const reports: (string | null)[] = [];
beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  host = document.createElement("div");
  root = createRoot(host);
  reports.length = 0;
  vi.mocked(getItemVersionById).mockReset().mockResolvedValue(EXAMPLE);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  vi.unstubAllGlobals();
});

/** The review of `item`, whose sides both hold QUESTION where they are, once its reads have answered. */
async function reviewed(item: ItemChange, edits: ItemEdits | null = null): Promise<void> {
  const held = { question: QUESTION } as unknown as ItemVersion;
  vi.mocked(getItemVersionPair).mockResolvedValue({
    before: item.oldReference === null ? null : held,
    after: item.newReference === null ? null : held,
  });
  const names = { nameOf: () => Promise.resolve(null) } as unknown as ItemNameCache;
  const unit = createElement(ItemUnit, { item, review: fictionalReview(), edits });
  const named = createElement(ItemNameContext.Provider, { value: names }, unit);
  const report = (_id: string, state: string | null) => reports.push(state);
  await act(async () => {
    root.render(
      withWorkspace(createElement(MemoryRouter, null, createElement(ShownReports.Provider, { value: report }, named))),
    );
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

it.each([
  ["on the review page", { canEdit: false, onChanged: () => undefined }],
  ["on its Run's result card", null],
])("reads a proposed question %s", async (_where, edits) => {
  await reviewed(ITEM, edits);
  // What stands outside the closed technical details.
  host.querySelector("details")?.remove();
  expect(host.textContent).toContain("The fictional abbey of Sonstwo.");
  expect(host.textContent).toContain("ASK { ?place a <urn:Place> }");
});

// Review round 1: the example is named at the version each side was asked in; one that is missing or could not be read
// is said to be, as the question's check cannot run without it, and what was not read cannot be confirmed.
it.each([
  ["added", { oldReference: null, newReference: REFERENCE }, "h1"],
  ["removed", { oldReference: REFERENCE, newReference: null }, "base"],
] as const)("names the test example of an %s question at that side's version", async (change, references, commit) => {
  await reviewed({ ...ITEM, change, ...references });
  expect(host.textContent).toContain("A place without a name");
  expect(vi.mocked(getItemVersionById).mock.lastCall?.slice(0, 3)).toEqual(["p", QUESTION.test_data, commit]);
});

it("says that the version holds no such test example", async () => {
  vi.mocked(getItemVersionById).mockRejectedValue(NOT_FOUND);
  await reviewed(ITEM);
  expect(host.textContent).toContain("A test example that is not there");
  expect(reports).not.toContain("failed");
});

it("offers to read again a test example that could not be read, which holds the step's Confirm back", async () => {
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  vi.mocked(getItemVersionById).mockRejectedValueOnce(new UiErrorException({ kind: "serverUnreachable" }));
  await reviewed(ITEM);
  expect(reports.at(-1)).toBe("failed");
  await act(async () => {
    [...host.querySelectorAll("button")].find((button) => button.textContent === i18n.t("errors.retry"))?.click();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  expect(host.textContent).toContain("A place without a name");
  expect(reports.at(-1)).toBe("shown");
});

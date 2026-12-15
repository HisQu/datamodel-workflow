// @vitest-environment happy-dom
// Spec: the image re-check of 15 Dec (R1) and the owner's "what does each element on this page cotnribute to my focus
// and actionability?!": per-term marks are optional, as no merge reads them, so the changed terms list them only when the
// viewer asks for them, when the viewer's own mark already exists at this head, or where an approval is due and would
// warn about unmarked terms. Fictional data.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";
import type { ReviewUnit } from "../../../api/content/curationApi";
import type { Review } from "../../../api/content/reviewDecoders";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import type { OutlineRow } from "../outline/reviewOutline";
import { EX, fictionalReview } from "../state/reviewFixtures";
import ReviewLead from "./ReviewLead";

// The terms' names in the reader's language are the term cards'; here the rows name their terms.
vi.mock("../conflicts/conflictTermNames", () => ({ useReviewTermNames: () => ({}) }));

beforeAll(async () => {
  await i18n.changeLanguage("en");
});

const key = `term:${EX}Monk`;
const unit: ReviewUnit = { key, kind: "term", digest: key, items: [{ kind: "ontology_module", itemId: "core" }], change: "changed", term: `${EX}Monk`, termKind: null, addedTriples: [], removedTriples: [], addedCount: 0, removedCount: 0, bulkRefusal: null } as unknown as ReviewUnit;
const row = (myMark: OutlineRow["myMark"]): OutlineRow => ({ key, unit, group: "terms", name: "Monk", level: null, candidatesToResolve: 0, myMark, markedBy: [], needsMe: true });
const mergeReady = fictionalReview({ openDecisions: { nextStep: "merge", approvalItems: [] } });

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

function show(review: Review, myMark: OutlineRow["myMark"] = null) {
  act(() => {
    root.render(withWorkspace(createElement(MemoryRouter, null, createElement(ReviewLead, {
      review, rows: [row(myMark)], canMark: true, onMarkUnit: () => undefined, onMarkAll: () => undefined, onOpenUnit: () => undefined,
    }))));
  });
}
const labels = () => [...container.querySelectorAll("button")].map((button) => button.textContent.trim());

it("hides the per-term marks until asked for, and shows them after Mark terms one by one", () => {
  show(mergeReady);
  expect(labels()).not.toContain("Reviewed");
  act(() => { [...container.querySelectorAll("button")].find((button) => button.textContent.trim() === "Mark terms one by one")?.click(); });
  expect(labels()).toContain("Reviewed");
  expect(labels()).not.toContain("Mark terms one by one");
});

it("shows the marks at once where the viewer's mark exists or an approval is due", () => {
  show(mergeReady, "ok");
  expect(labels()).not.toContain("Mark terms one by one");
  show(fictionalReview({ openDecisions: { nextStep: "approvals", approvalItems: [] } }));
  expect(labels()).toContain("Reviewed");
});

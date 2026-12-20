// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ReviewUnit } from "../../../api/content/curationApi";
import type { ReviewRequest } from "../../../api/content/reviewCollaborationApi";
import ReviewRequests from "./ReviewRequests";

/** The requests section hides from someone who can't ask while there is none to read (P-B, W-09e). Fictional data only. */

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));
vi.mock("../../../api/content/reviewCollaborationApi", () => ({
  askForReview: vi.fn(),
  declineReviewRequest: vi.fn(),
  withdrawReviewRequest: vi.fn(),
}));
vi.mock("../../../api/access/accessApi", () => ({ listItemReviewers: vi.fn().mockResolvedValue([]) }));

const UNIT: ReviewUnit = {
  key: "unit-1",
  kind: "conversation",
  digest: "d",
  items: [],
  change: null,
  term: null,
  termKind: null,
  addedTriples: [],
  removedTriples: [],
  addedCount: 0,
  removedCount: 0,
  bulkRefusal: null,
};
const REQUEST: ReviewRequest = {
  requestId: "request-1",
  changeSetId: "change-set-1",
  askedBy: "curator-1",
  asked: "curator-2",
  unitKeys: [],
  note: "Please look at the new term",
  state: "open",
  at: "2026-10-29T01:00:00Z",
  history: [],
};

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  host.remove();
  vi.unstubAllGlobals();
});

function show(requests: readonly ReviewRequest[], canAsk: boolean) {
  act(() => {
    root.render(
      createElement(ReviewRequests, {
        changeSetId: "change-set-1",
        projectId: "project",
        unit: UNIT,
        requests,
        people: { members: [], currentUserId: "reader-1", nameOf: (userId: string) => userId },
        itemName: (itemId: string) => itemId,
        canAsk,
        onChanged: () => undefined,
      }),
    );
  });
}

it("hides from someone who can't ask while there are no requests (P-B, W-09e)", () => {
  show([], false);
  expect(host.textContent).toBe("");
});

it("still shows that reader the requests there are", () => {
  show([REQUEST], false);
  expect(host.textContent).toContain("reviews.collaboration.requests.title");
  expect(host.textContent).toContain("Please look at the new term");
});

// Spec: F145 ("Empty sections go") and usability round 4 (P2): with no requests, someone who may ask gets the way to
// ask, not an empty section with a filler sentence.
it("gives someone who may ask only the way to ask while there are no requests", () => {
  show([], true);
  expect(host.textContent).toContain("reviews.collaboration.requests.ask");
  expect(host.textContent).not.toContain("reviews.collaboration.requests.none");
  expect(host.textContent).not.toContain("reviews.collaboration.requests.title");
});

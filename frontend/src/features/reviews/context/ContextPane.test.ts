// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ReviewMark, ReviewUnit } from "../../../api/content/curationApi";
import { fictionalReview } from "../state/reviewFixtures";
import ContextPane from "./ContextPane";

/** The Marks section hides from someone who can't mark while nobody has (P-B, W-09f). Fictional data only. */

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../threads/data/useMemberNames", () => ({ useMemberNames: () => ({ currentUserId: "reader-1", nameOf: (userId: string) => userId, members: [] }) }));
vi.mock("./ReviewRequests", () => ({ default: () => null }));
vi.mock("../../discussion/DiscussionPanel", () => ({ default: () => null }));

const UNIT: ReviewUnit = { key: "item:core", kind: "item", digest: "d", items: [], change: null, term: null, addedTriples: [], removedTriples: [], addedCount: 0, removedCount: 0, bulkRefusal: null };
const MARK: ReviewMark = { reviewer: "curator-1", unitKey: "item:core", verdict: "ok", commentId: null, head: "h", current: true, at: "2026-10-29T01:00:00Z" };

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  root = createRoot(host);
});
afterEach(() => {
  act(() => { root.unmount(); });
  vi.unstubAllGlobals();
});

function show(marks: readonly ReviewMark[], canMark: boolean) {
  act(() => {
    root.render(createElement(MemoryRouter, null, createElement(ContextPane, {
      unit: UNIT,
      review: fictionalReview(),
      marks,
      discussion: null,
      canEdit: false,
      canMark,
      requests: [],
      canAsk: false,
      onEdit: () => undefined,
      onDiscussionChanged: () => undefined,
      onRequestsChanged: () => undefined,
      discussionRef: null,
    })));
  });
}

it("hides the empty Marks section from someone who can't mark (P-B, W-09f)", () => {
  show([], false);
  expect(host.textContent).not.toContain("reviews.curation.context.marks");
  expect(host.textContent).not.toContain("reviews.curation.context.noMarks");
});

it("still shows that reader the marks there are", () => {
  show([MARK], false);
  expect(host.textContent).toContain("reviews.curation.context.marks");
  expect(host.textContent).toContain("curator-1");
});

it("shows someone who may mark that nobody has yet", () => {
  show([], true);
  expect(host.textContent).toContain("reviews.curation.context.noMarks");
});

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
const CONVERSATION: ReviewUnit = { ...UNIT, key: "conversation", kind: "conversation" };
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

function show(marks: readonly ReviewMark[], canMark: boolean, unit: ReviewUnit = UNIT) {
  act(() => {
    root.render(createElement(MemoryRouter, null, createElement(ContextPane, {
      unit,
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

// Spec: F145 ("Empty sections go") and usability round 4 (P2): no Marks section with a filler sentence, for anyone.
it("shows no empty Marks section, even to someone who may mark", () => {
  show([], true);
  expect(host.textContent).not.toContain("reviews.curation.context.marks");
  expect(host.textContent).not.toContain("reviews.curation.context.noMarks");
});

// Spec: usability round 4 (P2): "Who decides: Anyone who may comment can mark this" contradicted the step's "A curator
// of the changed items decides". The whole change set is decided by its changed items' curators, as the step says.
it("names who decides the whole change set by its changed items' curators, never 'anyone'", () => {
  show([], true, CONVERSATION);
  expect(host.textContent).toContain("reviews.curation.context.decides");
  expect(host.textContent).toContain("Fictional core");
  expect(host.textContent).toContain("reviews.curation.context.youCurate");
  expect(host.textContent).not.toContain("reviews.curation.context.anyone");
});

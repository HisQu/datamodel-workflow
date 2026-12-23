// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ReviewMark, ReviewUnit } from "../../../api/content/curationApi";
import type { Review } from "../../../api/content/reviewDecoders";
import { fictionalReview, servedActions } from "../state/reviewFixtures";
import ContextPane from "./ContextPane";

const MARK: ReviewMark = {
  reviewer: "curator-1",
  unitKey: "item:core",
  verdict: "ok",
  commentId: null,
  head: "h",
  current: true,
  at: "2026-10-29T01:00:00Z",
};

/** The context of the unit in focus: no empty sections, and who decides as the step says (usability round 4). Fictional data only. */

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../../projects/members/useMemberNames", () => ({
  useMemberNames: () => ({ currentUserId: "reader-1", nameOf: (userId: string) => userId, members: [] }),
}));
vi.mock("./ReviewRequests", () => ({ default: () => null }));
vi.mock("../../discussion/DiscussionPanel", () => ({ default: () => null }));

const UNIT: ReviewUnit = {
  key: "item:core",
  kind: "item",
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
const CONVERSATION: ReviewUnit = { ...UNIT, key: "conversation", kind: "conversation" };

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  root = createRoot(host);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
});

function show(
  marks: readonly ReviewMark[],
  unit: ReviewUnit = UNIT,
  name = "Fictional unit",
  review: Review = fictionalReview(),
) {
  act(() => {
    root.render(
      withWorkspace(
        createElement(
          MemoryRouter,
          null,
          createElement(ContextPane, {
            unit,
            name,
            review,
            marks,
            discussion: null,
            canEdit: false,
            requests: [],
            canAsk: false,
            onEdit: () => undefined,
            onDiscussionChanged: () => undefined,
            onRequestsChanged: () => undefined,
            discussionRef: null,
          }),
        ),
      ),
    );
  });
}

// Spec: P-B, W-09f, then F145 ("Empty sections go") and usability round 4 (P2): no Marks section with a filler
// sentence, whoever reads it; marking is done on the unit itself.
it("shows no empty Marks section", () => {
  show([]);
  expect(host.textContent).not.toContain("reviews.curation.context.marks");
  expect(host.textContent).not.toContain("reviews.curation.context.noMarks");
});

// Spec: #238: two classes of one module had the same context, so switching between them looked stuck.
it("names the unit its context is about", () => {
  show([], UNIT, "Fictional chapel");
  expect(host.querySelector("aside")?.firstElementChild?.textContent).toBe("Fictional chapel");
});

it("shows the marks there are", () => {
  show([MARK]);
  expect(host.textContent).toContain("reviews.curation.context.marks");
  expect(host.textContent).toContain("curator-1");
});

// Spec: usability round 4 (P2): "Who decides: Anyone who may comment can mark this" contradicted the step's "A curator
// of the changed items decides". The whole change set is decided by its changed items' curators, as the step says.
it("names who decides the whole change set by its changed items' curators, never 'anyone'", () => {
  show([], CONVERSATION);
  expect(host.textContent).toContain("reviews.curation.context.decides");
  expect(host.textContent).toContain("Fictional core");
  expect(host.textContent).toContain("reviews.curation.context.youCurate");
  expect(host.textContent).not.toContain("reviews.curation.context.anyone");
});

// Spec: the 14 Dec image check (F3): "you curate it · not approved yet" stood beside "You can merge it alone". An item of
// a change set one may merge alone, or of a merged one, waits for no approval and says none; once merged, its link opens
// the merged version.
it("says 'not approved yet' only while the merge waits for an approval, and opens the merged version once merged", () => {
  const base = fictionalReview();
  show([], UNIT, "Fictional unit", fictionalReview({ actions: servedActions({ merge: "approvals_missing" }) }));
  expect(host.textContent).toContain("reviews.item.notApproved");
  show([], UNIT, "Fictional unit", fictionalReview({ actions: servedActions({ merge: null }) }));
  expect(host.textContent).not.toContain("reviews.item.notApproved");
  expect(host.textContent).toContain("reviews.item.openNew");
  show([], UNIT, "Fictional unit", {
    ...base,
    actions: servedActions({ merge: "change_set_state" }),
    changeSet: { ...base.changeSet, state: "merged" },
  });
  expect(host.textContent).not.toContain("reviews.item.notApproved");
  expect(host.textContent).toContain("reviews.item.openMerged");
});

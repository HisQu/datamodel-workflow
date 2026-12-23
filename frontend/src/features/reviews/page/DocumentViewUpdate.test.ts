// @vitest-environment happy-dom
// Spec: #283 (18 Dec: an import's merge failed on the document view, which still named a term the release removes, after
// its checks had passed). Where renaming and leaving out removed terms clears every term the merge would refuse, the
// review offers that update of the view in this change set, in one button; it commits the server's new version of the
// view and the review is read again. Where it would not, the review says to revise the view, with no button. Fictional data.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";
import type { ApiSchema } from "../../../api/apiSchema";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { EX, fictionalBlockedReview, fictionalReview } from "../state/reviewFixtures";
import MergeBlocksNotice from "./MergeBlocksNotice";

const onOpenDecision = (): void => undefined;

const { commits } = vi.hoisted(() => ({ commits: [] as unknown[][] }));
vi.mock("../../../api/content/changeSetsApi", () => ({
  commitItemEdits: (...args: unknown[]) => {
    commits.push(args);
    return Promise.resolve();
  },
}));
vi.mock("../conflicts/conflictTermNames", () => ({ useReviewTermNames: () => ({}) }));

beforeAll(async () => {
  await i18n.changeLanguage("en");
});

let container: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  commits.length = 0;
  container = document.createElement("div");
  root = createRoot(container);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
});

const VIEW_ID = "019a0000-0000-7000-8000-000000000283";
const updated = {
  kind: "artifact",
  name: "Fictional view",
  media_type: "application/json",
  schema: "dmw-abox-view/1",
  derived_from: [],
  content: { evidence: { classes: [`${EX}Friar`] } },
} as unknown as ApiSchema<"ItemContent">;

function blockedOnTheView(
  documentViewUpdate: { itemId: string; basedOn: string; content: ApiSchema<"ItemContent"> } | null,
) {
  const base = fictionalReview();
  return fictionalReview({
    actions: fictionalBlockedReview().actions,
    mergeBlocks: {
      ...base.mergeBlocks,
      blocked: true,
      documentView: [{ field: "abox_view.evidence.classes.0", term: `${EX}Monk`, role: "class" }],
      documentViewUpdate,
    },
  });
}

it("updates the document view in this change set in one step, then reads the review again", async () => {
  const review = blockedOnTheView({ itemId: VIEW_ID, basedOn: "b283", content: updated });
  const changed = vi.fn();
  act(() => {
    root.render(
      withWorkspace(
        createElement(
          MemoryRouter,
          null,
          createElement(MergeBlocksNotice, { onOpenDecision, review, technical: false, onChanged: changed }),
        ),
      ),
    );
  });
  const button = [...container.querySelectorAll("button")].find(
    (each) => each.textContent === "Update the document view in this change",
  );
  expect(button).toBeDefined();
  expect(container.textContent).toContain("Renamed terms take their new names and removed terms leave their lists");
  expect(container.textContent).not.toContain(VIEW_ID);

  await act(async () => {
    button?.click();
    await Promise.resolve();
  });

  expect(commits).toEqual([
    [
      review.changeSet.changeSetId,
      review.head,
      [{ operation: "replace", item_id: VIEW_ID, based_on: "b283", content: updated }],
    ],
  ]);
  expect(changed).toHaveBeenCalledOnce();
});

it("says to revise the view where no update clears it", () => {
  act(() => {
    root.render(
      withWorkspace(
        createElement(
          MemoryRouter,
          null,
          createElement(MergeBlocksNotice, {
            onOpenDecision,
            review: blockedOnTheView(null),
            technical: false,
            onChanged: vi.fn(),
          }),
        ),
      ),
    );
  });
  expect(container.textContent).toContain("Change the document view in this change set");
  expect([...container.querySelectorAll("button")].map((each) => each.textContent)).not.toContain(
    "Update the document view in this change",
  );
});

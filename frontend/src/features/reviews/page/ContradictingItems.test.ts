// @vitest-environment happy-dom
// Spec: reviews.md R-3 as built on 16 Dec, and the owner's words of 19:27 and 19:28 ("THen this needs to be guided on the
// correct page after the checker ran i guess?"; "We need to inform the user first why it works"; "Can't let him randomly
// find IDs"): the blocked review first says why, naming each item that contradicts the new version and what in it does,
// then offers, by name, to retire an item that may be removed as it stands, in this change set. No ID is shown or asked.
// Fictional data.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";
import type { ContradictingItem } from "../../../api/content/mergeBlockDecoders";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { EX, fictionalBlockedReview } from "../state/reviewFixtures";
import ContradictingItems from "./ContradictingItems";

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

const ITEM_ID = "019a0000-0000-7000-8000-000000000323";
const contradiction = {
  message: `<${EX}gerold> is an instance of <${EX}Monk> and <${EX}LayBrother>, which are disjoint.`,
  focus: `<${EX}gerold>`,
  rule: "cax-dw",
  severity: "violation" as const,
};
const items: readonly ContradictingItem[] = [
  {
    item: { kind: "few_shot_example", itemId: ITEM_ID, name: "Gerold of Sonstwo", reference: `${ITEM_ID}@b10b` },
    findings: [contradiction],
    retirable: true,
  },
  {
    item: { kind: "label_list", itemId: "list-1", name: "Monastic labels", reference: "list-1@b20b" },
    findings: [contradiction],
    retirable: false,
  },
];

it("says why the merge is blocked, item by item, then retires an item by name in this change set", async () => {
  const blocked = fictionalBlockedReview();
  const review = { ...blocked, mergeBlocks: { ...blocked.mergeBlocks, contradictingItems: items } };
  const changed = vi.fn();
  act(() => {
    root.render(
      withWorkspace(
        createElement(
          MemoryRouter,
          null,
          createElement(ContradictingItems, { review, technical: false, onChanged: changed }),
        ),
      ),
    );
  });
  const text = container.textContent;
  expect(text).toContain("so the data model contradicts itself");
  expect(text.indexOf("Gerold of Sonstwo")).toBeLessThan(text.indexOf("Retire “Gerold of Sonstwo” in this change"));
  expect(text).toContain("gerold: gerold is an instance of Monk and LayBrother, which are disjoint.");
  expect(text).toContain("Revise it to fit the new version");
  expect(text).not.toContain(ITEM_ID);
  expect([...container.querySelectorAll("button")].map((button) => button.textContent)).toEqual([
    "Retire “Gerold of Sonstwo” in this change",
  ]);

  await act(async () => {
    container.querySelector("button")?.click();
    await Promise.resolve();
  });

  expect(commits).toEqual([
    [
      review.changeSet.changeSetId,
      review.head,
      [{ operation: "remove", kind: "few_shot_example", item_id: ITEM_ID, based_on: "b10b" }],
    ],
  ]);
  expect(changed).toHaveBeenCalledOnce();
});

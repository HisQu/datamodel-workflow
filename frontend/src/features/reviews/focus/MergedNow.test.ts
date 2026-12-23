// Spec: 14 Dec, an image check of a new user's walk (w10): after merging a step and a schema made by hand, the review
// offered nothing to do with them. A merged change says what now exists and offers the one next step for each through
// the existing links: a Workflow opens its page, where a Run starts; another item opens its page. Fictional data.
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeAll, expect, it } from "vitest";
import type { ItemChange, Review } from "../../../api/content/reviewDecoders";
import i18n from "../../../i18n";
import { appPaths } from "../../../shared/routing/appPaths";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { fictionalReview } from "../state/reviewFixtures";
import MergedNow from "./MergedNow";

beforeAll(async () => {
  await i18n.changeLanguage("en");
});

const item = (
  kind: ItemChange["kind"],
  name: string,
  change: ItemChange["change"],
  newReference: string | null,
): ItemChange =>
  ({ ...fictionalReview().items[0], kind, itemId: name, name, change, oldReference: null, newReference }) as ItemChange;

const shown = (review: Review) =>
  renderToStaticMarkup(withWorkspace(createElement(MemoryRouter, null, createElement(MergedNow, { review }))));

it("offers each item a merge made with its next step, and nothing before the merge", () => {
  const base = fictionalReview();
  const items = [
    item("workflow", "Names from letters", "added", "wf@1"),
    item("step", "Extract person names", "added", "st@1"),
    item("prompt", "An old prompt", "removed", null),
  ];
  const merged = shown({ ...base, items, changeSet: { ...base.changeSet, state: "merged" } });
  expect(merged).toContain(`href="${appPaths.workflow("wf@1")}"`);
  expect(merged).toContain("Open to start a Run");
  expect(merged).toContain(`href="${appPaths.item("st@1")}"`);
  expect(merged).not.toContain("An old prompt");
  expect(shown({ ...base, items })).toBe("");
});

// Spec: F7 (15 Dec): an item the change made differ from its upstream file, which DMW may still publish, is said where
// the merge is, not as a line the reviewer must weigh before it. Fictional data.
it("says on the merged card which items now differ from their upstream file", () => {
  const base = fictionalReview();
  const upstreamChanges = [
    {
      module: "019a0000-0000-7000-8000-000000000001",
      name: "Fictional core 0.2.0",
      licence: null,
      shareable: true,
      permission: null,
    },
  ];
  expect(shown({ ...base, upstreamChanges, changeSet: { ...base.changeSet, state: "merged" } })).toContain(
    "now differs from the upstream file it was taken from.",
  );
  expect(shown({ ...base, upstreamChanges })).toBe("");
});

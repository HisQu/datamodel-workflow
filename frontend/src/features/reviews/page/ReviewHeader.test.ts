import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { fictionalReview } from "../state/reviewFixtures";
import ReviewHeader from "./ReviewHeader";

vi.mock("../../../projects/members/useMemberNames", () => ({
  useMemberNames: () => ({ currentUserId: null, nameOf: () => "Someone (…629e3c)" }),
}));
const { projectsShown } = vi.hoisted(() => ({ projectsShown: { list: [] as { projectId: string; name: string }[] } }));
vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({ projects: { status: "loaded", value: projectsShown.list } }),
}));

// Spec: 29 Oct review-page finding: an installation proposal uses its account's display name, even outside the project's member list.
it("names the installation account as DMW instead of the unknown-member fallback", async () => {
  await i18n.changeLanguage("en");
  const review = { ...fictionalReview(), proposerName: "DMW" };
  const shown = renderToStaticMarkup(createElement(MemoryRouter, null, createElement(ReviewHeader, { review })));
  expect(shown).toContain("Proposed by DMW");
  expect(shown).not.toContain("Someone");
});

// Spec: IM-THREAD, the final review's content (Johannes, F95 and 4 Nov): "what merges where"; names over ids (IM-RULES).
it("says which project the change set merges into, by the project's name", async () => {
  await i18n.changeLanguage("en");
  const base = fictionalReview();
  const review = { ...base, changeSet: { ...base.changeSet, projectId: "01a1a578-0000-7000-8000-00000000000f" } };
  projectsShown.list = [{ projectId: review.changeSet.projectId, name: "Fictional Register" }];
  const shown = renderToStaticMarkup(createElement(MemoryRouter, null, createElement(ReviewHeader, { review })));
  projectsShown.list = [];
  expect(shown).toContain("Merges into Fictional Register");
  expect(shown).not.toContain(review.changeSet.projectId);
});

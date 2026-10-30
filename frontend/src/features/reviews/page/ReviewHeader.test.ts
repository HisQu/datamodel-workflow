import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { fictionalReview } from "../state/reviewFixtures";
import ReviewHeader from "./ReviewHeader";

vi.mock("../../threads/data/useMemberNames", () => ({ useMemberNames: () => ({ currentUserId: null, nameOf: () => "Someone (…629e3c)" }) }));

// Spec: 29 Oct review-page finding: an installation proposal uses its account's display name, even outside the project's member list.
it("names the installation account as DMW instead of the unknown-member fallback", async () => {
  await i18n.changeLanguage("en");
  const review = { ...fictionalReview(), proposerName: "DMW" };
  const shown = renderToStaticMarkup(createElement(MemoryRouter, null, createElement(ReviewHeader, { review })));
  expect(shown).toContain("Proposed by DMW");
  expect(shown).not.toContain("Someone");
});

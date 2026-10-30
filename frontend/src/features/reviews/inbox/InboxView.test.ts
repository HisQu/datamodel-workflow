import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import type { InboxEntry } from "../../../api/content/reviewCollaborationApi";
import i18n from "../../../i18n";
import { fictionalReview } from "../state/reviewFixtures";
import { InboxRows } from "./InboxView";

vi.mock("../../threads/data/useMemberNames", () => ({ useMemberNames: () => ({ currentUserId: null, nameOf: () => "Ada Fictional" }) }));

// Spec: F108 / 29 Oct inbox: each approval names its kind and effect before opening it.
it.each([
  ["en", "Review · Approve 3 changes", "DMW basis · Approve the library update"],
  ["de", "Prüfung · 3 Änderungen freigeben", "DMW-Basis · Bibliotheksaktualisierung freigeben"],
])("names review and basis-update effects in %s", async (language, reviewText, basisText) => {
  await i18n.changeLanguage(language);
  const review = fictionalReview();
  const entry: InboxEntry = { review: { changeSet: review.changeSet, head: review.head, touchedCount: 3, uncoveredCount: 1, checkStatus: "pass", conflictCounts: null, callerCanDecide: true, callerApprovedHead: false, lastDecisionAt: null, reviewSubject: null }, toApprove: true, requests: [], openCandidateCount: 0, sentBack: null };
  const render = (basisUpdateId: string | null) => renderToStaticMarkup(createElement(MemoryRouter, null, createElement(InboxRows, {
    projectId: "p", section: "waitingForMe", entries: [entry], basisUpdateId,
  }))).replace(/<[^>]+>/gu, " ");
  expect(render(null)).toContain(reviewText);
  expect(render(review.changeSet.changeSetId)).toContain(basisText);
});

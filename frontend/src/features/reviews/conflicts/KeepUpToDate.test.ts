import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, expect, it } from "vitest";
import type { MaintainOffer } from "../../../api/content/conflictCheckDecoders";
import i18n from "../../../i18n";
import { fictionalReview, servedActions } from "../state/reviewFixtures";
import KeepUpToDate from "./KeepUpToDate";

beforeEach(async () => {
  await i18n.changeLanguage("en");
});

const OFFER: MaintainOffer = { itemId: "guideline", role: "annotation_guideline", step: "step@b", problem: null };
const markup = (offer: MaintainOffer, mayEdit = true) =>
  renderToStaticMarkup(
    createElement(KeepUpToDate, {
      review: fictionalReview({ actions: servedActions(mayEdit ? {} : { edit: "missing_permission" }) }),
      offer,
      onChanged: () => undefined,
    }),
  );

// Spec: ADR-0044 and IM-THREAD (3 Nov 09:42): a tool-built part rebuilds with the change, never a card asking for a
// manual rebuild after the merge. The review offers it in one click to whoever may edit the change set.
it("offers to keep a tool-built artifact up to date to whoever may edit the change", () => {
  expect(markup(OFFER)).toContain(i18n.t("reviews.conflicts.keepUpToDate"));
  expect(markup(OFFER, false)).toBe("");
});

// Spec: P-B, a refused action says why and where.
it("says why the step that builds it can't keep it up to date, and offers nothing", () => {
  const html = markup({ ...OFFER, problem: "its step or its tool is not merged yet" });
  expect(html).toContain("its step or its tool is not merged yet");
  expect(html).not.toContain(i18n.t("reviews.conflicts.keepUpToDate"));
});

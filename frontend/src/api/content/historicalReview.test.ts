import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import i18n from "../../i18n";
import HistoricalDecisions from "../../features/reviews/page/HistoricalDecisions";
import { readHistoricalReview } from "./historicalReview";

it("shows unmatched external actors and original reviewed heads without implying local approval", async () => {
  // Spec: owner clarification: existing unverified emails remain unmatched external evidence.
  const actor = { display_name: "Fictional Reviewer", email: "reviewer@example.invalid", mapping: "unmatched" };
  const history = readHistoricalReview({ author: actor, decisions: [{ decision_id: "decision",
    kind: "approve", reviewer: actor, reviewed_head: "a".repeat(40), comment: "Checked.", at: "2026-10-25T12:00:00Z" }] });
  expect(history).not.toBeNull();
  if (history === null) return;
  await i18n.changeLanguage("en");
  const shown = renderToStaticMarkup(createElement(HistoricalDecisions, { history }));
  expect(shown).toContain("unmatched external reviewer");
  expect(shown).toContain("these decisions do not count as local approvals");
  expect(shown).toContain("a".repeat(40));
});

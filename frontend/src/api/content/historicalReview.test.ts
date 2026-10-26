import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import i18n from "../../i18n";
import HistoricalDecisions from "../../features/reviews/page/HistoricalDecisions";
import { readHistoricalReview } from "./historicalReview";

function shown(actor: Record<string, unknown>): string {
  const history = readHistoricalReview({
    author: actor,
    decisions: [
      {
        decision_id: "decision",
        kind: "approve",
        reviewer: actor,
        reviewed_head: "a".repeat(40),
        comment: "Checked.",
        at: "2026-10-25T12:00:00Z",
      },
    ],
  });
  expect(history).not.toBeNull();
  return history === null ? "" : renderToStaticMarkup(createElement(HistoricalDecisions, { history }));
}

it("shows administrators unmatched external actors and original heads without implying local approval", async () => {
  // Spec: owner clarification: existing unverified emails remain unmatched external evidence.
  await i18n.changeLanguage("en");
  const markup = shown({ display_name: "Fictional Reviewer", email: "reviewer@example.invalid", mapping: "unmatched" });
  expect(markup).toContain("reviewer@example.invalid");
  expect(markup).toContain("unmatched external reviewer");
  expect(markup).toContain("these decisions do not count as local approvals");
  expect(markup).toContain("a".repeat(40));
});

it("shows other readers historical display names only", async () => {
  // Spec: review of d1727b82: no emails or account mappings for non-administrators.
  await i18n.changeLanguage("en");
  const markup = shown({ display_name: "Fictional Reviewer", email: null, account_id: null, mapping: null });
  expect(markup).toContain("Fictional Reviewer");
  expect(markup).not.toContain("(");
  expect(markup).not.toContain("external reviewer");
});

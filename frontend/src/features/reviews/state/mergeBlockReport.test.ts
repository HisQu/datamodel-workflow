import { beforeEach, expect, it } from "vitest";
import i18n from "../../../i18n";
import { decisionComment } from "./mergeBlockReport";
import { fictionalBlockedReview, fictionalReview } from "./reviewFixtures";

beforeEach(async () => { await i18n.changeLanguage("en"); });

// Spec: curation-ui.md CU-7 / R-3: send-back carries the report to the producing step.
it("pre-fills send-back with checks, shapes, readable focus, messages, and the omitted count", () => {
  const review = fictionalBlockedReview();
  const comment = decisionComment("request_changes", review, "- Rename this item", i18n.t, "en");
  expect(comment).toContain("Inconsistent checks:\n- consistency");
  expect(comment).toContain("Fictional shapes — Benefice: Name a diocese.");
  expect(comment).toContain("and 2 more");
  expect(comment).toContain("Already in the base version; these do not block merging:\n- Fictional shapes — Abbey: Name a founder.");
  expect(comment).toContain("- Rename this item");
  expect(comment).not.toContain("http://example.invalid/");
});

// Spec: send-back defaults apply only to a blocked head; other comments stay as before.
it("keeps ordinary send-back notes and leaves other decisions empty", () => {
  expect(decisionComment("request_changes", fictionalReview(), "My note", i18n.t, "en")).toBe("My note");
  expect(decisionComment("approve", fictionalBlockedReview(), "My note", i18n.t, "en")).toBe("");
});

// Spec: plain German Sie-form report uses the same translated text as the page.
it("builds a German report with names of the inconsistent checks from either graph", async () => {
  await i18n.changeLanguage("de");
  const review = fictionalBlockedReview();
  const check = { checkId: "consistency", title: "Modellkonsistenz", kind: "consistency", status: "fail" as const, summary: "", findingMessages: [], findingCount: 0, ruleSet: null };
  const comment = decisionComment("request_changes", { ...review, checks: { checkRunId: "run", status: "fail", results: [], processResults: [check] } }, "", i18n.t, "de");
  expect(comment).toContain("Widersprüchliche Prüfungen:\n- Modellkonsistenz");
  expect(comment).toContain("und 2 weitere");
});

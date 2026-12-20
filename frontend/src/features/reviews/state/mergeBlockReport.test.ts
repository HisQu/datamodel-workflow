import { beforeEach, expect, it } from "vitest";
import i18n from "../../../i18n";
import { decisionComment } from "./mergeBlockReport";
import { NO_FINDINGS } from "../../../api/content/mergeBlockDecoders";
import { fictionalBlockedReview, fictionalReview } from "./reviewFixtures";

beforeEach(async () => {
  await i18n.changeLanguage("en");
});

// Spec: curation-ui.md CU-7 / R-3: send-back carries the report to the producing step.
it("pre-fills send-back with checks, shapes, readable focus, messages, and the omitted count", () => {
  const review = fictionalBlockedReview();
  const comment = decisionComment("request_changes", review, "- Rename this item", i18n.t, "en");
  expect(comment).toContain("Inconsistent checks:\n- Consistency");
  expect(comment).toContain("Fictional shapes — Benefice: Name a diocese.");
  expect(comment).toContain("1 violation was already in the base version; it does not block merging.");
  expect(comment).not.toContain("Name a founder.");
  expect(comment).toContain("- Rename this item");
  expect(comment).not.toContain("http://example.invalid/");
  // Spec: Sol R3 S7: names the item name cache read replace an item version's hash.
  // names an untouched item by the names it is given.
  {
    const review = fictionalBlockedReview();
    const [first] = review.mergeBlocks.shapeViolations.introduced;
    if (first === undefined) throw new Error("fixture");
    const iri = "https://dmw.example.invalid/id/items/01a1890c-9795-724a-85bd-1f1002477d10/versions/88e736fb";
    const onItem = { ...first, finding: { ...first.finding, focus: `<${iri}>` } };
    const shapeViolations = {
      introduced: [onItem],
      preExisting: [],
      upstream: [],
      unlistedIntroduced: 0,
      uncomparedCheckIds: [],
      nonBlocking: NO_FINDINGS,
    };
    const comment = decisionComment(
      "request_changes",
      { ...review, mergeBlocks: { ...review.mergeBlocks, shapeViolations } },
      "",
      i18n.t,
      "en",
      { [iri]: "Fiktive Notizvorlage" },
    );
    expect(comment).toContain("Fictional shapes — Fiktive Notizvorlage: Name a diocese.");
  }
});

// Spec: send-back defaults apply only to a blocked head; other comments stay as before.
it("keeps ordinary send-back notes and leaves other decisions empty", () => {
  expect(decisionComment("request_changes", fictionalReview(), "My note", i18n.t, "en")).toBe("My note");
  // R-3: an unchecked version has no findings, so a send-back never asks to revise it.
  const unchecked = fictionalReview({
    mergeBlocks: { ...fictionalReview().mergeBlocks, blocked: true, unchecked: true },
  });
  expect(decisionComment("request_changes", unchecked, "My note", i18n.t, "en")).toBe("My note");
  expect(decisionComment("approve", fictionalBlockedReview(), "My note", i18n.t, "en")).toBe("");
});

// Spec: plain German Sie-form report uses the same translated text as the page.
it("builds a German report with names of the inconsistent checks from either graph", async () => {
  await i18n.changeLanguage("de");
  const review = fictionalBlockedReview();
  const check = {
    checkId: "consistency",
    title: "Modellkonsistenz",
    kind: "consistency",
    status: "fail" as const,
    summary: "",
    findings: [],
    findingCount: 0,
    ruleSet: null,
    consolidation: null,
    answer: null,
    cannotRunReason: null,
    solutionCount: null,
  };
  const comment = decisionComment(
    "request_changes",
    { ...review, checks: { checkRunId: "run", status: "fail", results: [], processResults: [check] } },
    "",
    i18n.t,
    "de",
  );
  expect(comment).toContain("Widersprüchliche Prüfungen:\n- Modellkonsistenz");
  expect(comment).toContain("1 Verletzung war schon in der Ausgangsversion");
});

// Spec: the orchestrator's note of 4 Nov on the blocked banner ("• consistency"): a check without a title reads by
// its kind, as the conflicts panel and the checks list say it, never by its ID.
it.each([
  ["de", "Widersprüchliche Prüfungen:\n- Konsistenz"],
  ["en", "Inconsistent checks:\n- Consistency"],
])("names an inconsistent check without a title by its kind (%s)", async (language, expected) => {
  await i18n.changeLanguage(language);
  const review = fictionalBlockedReview();
  const check = {
    checkId: "consistency",
    title: null,
    kind: "consistency",
    status: "fail" as const,
    summary: "",
    findings: [],
    findingCount: 0,
    ruleSet: null,
    consolidation: null,
    answer: null,
    cannotRunReason: null,
    solutionCount: null,
  };
  expect(decisionComment("request_changes", review, "", i18n.t, language)).toContain(expected);
  expect(
    decisionComment(
      "request_changes",
      { ...review, checks: { checkRunId: "run", status: "fail", results: [check], processResults: [] } },
      "",
      i18n.t,
      language,
    ),
  ).toContain(expected);
  await i18n.changeLanguage("en");
});

// Spec: R-3, Sol R1 S3. The report lists 20 new violations and counts the rest, so a send-back
// stays far inside the server's comment limit however many the checks found.
it("lists at most 20 new violations and names the checks it could not compare", () => {
  const review = fictionalBlockedReview();
  const [first] = review.mergeBlocks.shapeViolations.introduced;
  if (first === undefined) throw new Error("fixture");
  const many = Array.from({ length: 150 }, (_, index) => ({
    ...first,
    finding: { ...first.finding, message: `Fictional violation ${String(index)} ${"x".repeat(80)}` },
  }));
  const shapeViolations = {
    introduced: many,
    preExisting: many,
    upstream: [],
    unlistedIntroduced: 0,
    uncomparedCheckIds: ["shapes@big"],
    nonBlocking: NO_FINDINGS,
  };
  const comment = decisionComment(
    "request_changes",
    { ...review, mergeBlocks: { ...review.mergeBlocks, shapeViolations } },
    "",
    i18n.t,
    "en",
  );
  expect(comment.match(/Fictional violation/g)).toHaveLength(20);
  expect(comment).toContain("and 130 more");
  expect(comment).toContain("Not compared with the base version");
  expect(comment.length).toBeLessThan(5000);
});

// Spec: Sol R2 S3's witness: 20 findings with 500-character messages; the report fits the
// server's comment limit, which the review carries, and counts what it leaves out.
it("fits the report to the server's comment limit", () => {
  const review = fictionalBlockedReview();
  const [first] = review.mergeBlocks.shapeViolations.introduced;
  if (first === undefined) throw new Error("fixture");
  const long = Array.from({ length: 20 }, (_, index) => ({
    ...first,
    finding: { ...first.finding, message: `Long ${String(index)} ${"y".repeat(500)}` },
  }));
  const shapeViolations = {
    introduced: long,
    preExisting: [],
    upstream: [],
    unlistedIntroduced: 0,
    uncomparedCheckIds: [],
    nonBlocking: NO_FINDINGS,
  };
  for (const limit of [10000, 3000]) {
    const comment = decisionComment(
      "request_changes",
      { ...review, maximumCommentCharacters: limit, mergeBlocks: { ...review.mergeBlocks, shapeViolations } },
      "My note",
      i18n.t,
      "en",
    );
    expect(comment.length).toBeLessThanOrEqual(limit);
    expect(comment).toMatch(/and \d+ more/);
    expect(comment).toContain("My note");
  }
});

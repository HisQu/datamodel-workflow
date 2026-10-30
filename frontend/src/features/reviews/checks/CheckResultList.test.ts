import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it } from "vitest";
import type { CheckResult } from "../../../api/content/reviewDecoders";
import i18n from "../../../i18n";
import CheckResultList from "./CheckResultList";

const text = (results: readonly CheckResult[]) =>
  renderToStaticMarkup(createElement(CheckResultList, { results }))
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ");

const question = (status: CheckResult["status"], title: string, summary: string): CheckResult => ({
  checkId: `${title}@v1`,
  kind: "competency_question",
  status,
  title,
  summary,
  findingMessages: [],
  findingCount: 0,
  ruleSet: null,
});

beforeEach(async () => {
  await i18n.changeLanguage("en");
});

describe("the one list of check results", () => {
  // Spec: 29 Oct review-page QP-4 finding: repeat messages once; preserve the engine's total findings.
  it("shows one warning when several focus nodes carry the same message, retaining the count", () => {
    const warning = "QP-4: no two current terms share a label in the same language.";
    const markup = text([{ ...question("fail", "Quality", "Label checks"), kind: "shapes", findingMessages: [warning, warning], findingCount: 2 }]);
    expect(markup.split(warning)).toHaveLength(2);
    expect(markup).toContain("1 shown · 2 listed · 2 in total");
  });
  it("names the question each result answers, and how many questions were checked (H-01)", () => {
    const markup = text([
      question("pass", "Which fictional petitions name a beneficiary?", "Gave exactly the 2 expected solutions."),
      question("not_checked", "Which fictional benefices fell vacant?", "No query yet, so nothing is checked."),
    ]);

    expect(markup).toContain("2 questions: 1 checked, 1 not checked.");
    expect(markup).toContain("Pass Question Which fictional petitions name a beneficiary? Gave exactly the 2 expected solutions.");
    expect(markup).toContain("Not checked Question Which fictional benefices fell vacant? No query yet");
  });

  it("shows no question line for a run without questions", () => {
    const consistency: CheckResult = { ...question("pass", "", "No rule fired."), kind: "consistency", title: null };

    expect(text([consistency])).not.toContain("questions:");
  });
});

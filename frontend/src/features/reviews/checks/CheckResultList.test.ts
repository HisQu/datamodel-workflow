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

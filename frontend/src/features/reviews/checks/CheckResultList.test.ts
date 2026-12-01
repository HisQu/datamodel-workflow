import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it } from "vitest";
import type { CheckResult, ResultFinding } from "../../../api/content/reviewDecoders";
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
  findings: [],
  findingCount: 0,
  ruleSet: null,
  consolidation: null,
  answer: null,
});

const violation = (message: string): ResultFinding => ({ message, severity: "violation" });

beforeEach(async () => {
  await i18n.changeLanguage("en");
});

describe("the one list of check results", () => {
  // Spec: 29 Oct review-page QP-4 finding: repeat messages once; preserve the engine's total findings.
  it("shows one warning when several focus nodes carry the same message, retaining the count", () => {
    const warning = "QP-4: no two current terms share a label in the same language.";
    const markup = text([{ ...question("fail", "Quality", "Label checks"), kind: "shapes", findings: [violation(warning), violation(warning)], findingCount: 2 }]);
    // Shown without its shape's code (usability round 6, P1).
    expect(markup.split("no two current terms share a label in the same language.")).toHaveLength(2);
    expect(markup).toContain("1 shown · 2 listed · 2 in total");
  });
  // Spec: Sol round 2 on Demo 1 (P3): a consolidation row relates a question to the data model's questions; its
  // pass is no query check, so the questions' count leaves it out ("1 checked" for a question nobody checked).
  it.each(["en", "de"])("counts only the questions a query checked, never a consolidation's rows (%s)", async (language) => {
    await i18n.changeLanguage(language);
    const consolidation = { ...question("pass", "Which benefices did a fictional cleric hold?", "A possible duplicate."), consolidation: "possible_duplicate" };
    expect(text([consolidation])).not.toContain(i18n.t("reviews.checks.questionCoverage", { count: 1, checked: 1, notChecked: 0 }));
    const markup = text([consolidation, question("not_checked", "Which fictional benefices fell vacant?", "No query yet.")]);
    expect(markup).toContain(i18n.t("reviews.checks.questionCoverage", { count: 1, checked: 0, notChecked: 1 }));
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

  // Spec: usability round 4 (P1, P-F): "PCQ-9" and "PCQ-10" in the Run's log are internal IDs; a question reads as
  // its sentence. The ID stays in the question's own text (its item), never on the screen.
  it("names a question by its sentence, without the ID its text starts with", () => {
    const markup = text([
      question("not_checked", "PCQ-9: Which fictional results came from a withdrawn item?", "Gave 0 results."),
      question("not_checked", "CQ-12a: Which fictional benefices fell vacant?", "Gave 0 results."),
    ]);
    expect(markup).toContain("Question Which fictional results came from a withdrawn item? Gave 0 results.");
    expect(markup).toContain("Question Which fictional benefices fell vacant?");
    expect(markup).not.toContain("PCQ-9");
    expect(markup).not.toContain("CQ-12a");
  });

  // Spec: usability round 6 on the b88 sandbox, P1 (4 Nov 21:30 brief, item 1): rule codes ("cax-dw", "AL-5") and full
  // IRIs showed on the check lines. A rule set reads by its name and count, its rules under "Technical details"; a
  // finding reads by its terms' names, without its shape's code.
  it("names a rule set's rules only under its technical details", () => {
    const consistency: CheckResult = { ...question("pass", "", "No contradiction found."), kind: "consistency", title: null, ruleSet: { name: "OWL 2 RL subset", rules: ["cax-dw", "prp-irp"] } };
    const markup = renderToStaticMarkup(createElement(CheckResultList, { results: [consistency] }));
    const folded = /<details[^>]*>.*<\/details>/su.exec(markup)?.[0] ?? "";
    const visible = markup.replace(folded, "");

    expect(visible).toContain("OWL 2 RL subset");
    expect(visible).not.toContain("cax-dw");
    expect(folded).toContain(i18n.t("reviews.curation.technical"));
    expect(folded).toContain("cax-dw, prp-irp");
  });

  it("shows a finding by its terms' names, without its shape's code or full IRIs", () => {
    const finding = "AL-5: term https://example.org/fictional/model#BirthImpedimentState has an exact/close mapping to reference concept http://example.org/fictional/reference/Eheliche_Geburt_Mangel but lacks trigger forms: def. natalium.";
    const markup = text([{ ...question("pass", "DMW term alignment shapes", "The checked graphs conform to the shapes."), kind: "shapes", findings: [{ message: finding, severity: "warning" }], findingCount: 1 }]);

    expect(markup).toContain("term BirthImpedimentState has an exact/close mapping to reference concept Eheliche_Geburt_Mangel but lacks trigger forms: def. natalium.");
    expect(markup).not.toContain("https://");
    expect(markup).not.toContain("AL-5");
  });

  it("shows no question line for a run without questions", () => {
    const consistency: CheckResult = { ...question("pass", "", "No rule fired."), kind: "consistency", title: null };

    expect(text([consistency])).not.toContain("questions:");
  });

  // Spec: #216 cut 2 (ADR-0045) and P-F: a question asked over an example for the version's readiness reads by its
  // sentence alone, as the question's own check does, and counts in no question line of the checks.
  it.each(["en", "de"])("names a readiness question by its sentence, without its ID (%s)", async (language) => {
    await i18n.changeLanguage(language);
    const asked = { ...question("pass", "CQ-8: Which fictional amount does the report state?", "Recovered its rows."), kind: "question" };

    const markup = text([asked]);

    expect(markup).toContain("Which fictional amount does the report state?");
    expect(markup).not.toContain("CQ-8");
    expect(markup).toContain(i18n.t("reviews.checks.kinds.competency_question"));
    expect(markup).not.toContain("question: ");
    expect(markup).not.toContain(i18n.t("reviews.checks.questionCoverage", { count: 1, checked: 1, notChecked: 0 }));
  });

  // Spec: Johannes, 30 Nov 10:40 (gap 1): a Run's check of its extraction says which of the data model's questions
  // this data answers, unanswered and could not run, with counts; none of them is a failure.
  it.each(["en", "de"])("shows how far a Run's extraction answers each question (%s)", async (language) => {
    await i18n.changeLanguage(language);
    const asked = (title: string, answer: CheckResult["answer"]): CheckResult => ({
      ...question(answer === "not_runnable" ? "cannot_run" : "not_checked", title, ""),
      answer,
    });

    const markup = text([
      asked("Which fictional abbeys are there?", "answered"),
      asked("Who founded them?", "unanswered"),
      asked("Where do they lie?", "not_runnable"),
    ]);

    expect(markup).toContain(i18n.t("reviews.checks.questionAnswers", { count: 3, answered: 1, unanswered: 1, notRunnable: 1 }));
    for (const answer of ["answered", "unanswered", "not_runnable"]) {
      expect(markup).toContain(i18n.t(`reviews.checks.answer.${answer}`));
    }
    expect(markup).not.toContain(i18n.t("reviews.checks.status.not_checked"));
  });
});

import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it } from "vitest";
import { readCheckResults, type CheckResult, type ResultFinding } from "../../../api/content/reviewDecoders";
import i18n from "../../../i18n";
import CheckResultList from "./CheckResultList";
import type { CheckSplit } from "./checkFindings";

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
  cannotRunReason: null,
  solutionCount: null,
});

const violation = (message: string): ResultFinding => ({ message, severity: "violation" });
const EX = "https://example.invalid/fictional/model#";
const splitText = (result: CheckResult, split: ReadonlyMap<string, CheckSplit>) =>
  renderToStaticMarkup(createElement(CheckResultList, { results: [result], split }))
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ");

beforeEach(async () => {
  await i18n.changeLanguage("en");
});

describe("the one list of check results", () => {
  // Spec: Johannes, 3 Dec 12:05 (replaces the 29 Oct "repeat messages once"): a finding shown only as its rule "is not
  // actionable"; each finding names the node it concerns, so two nodes breaking one rule are two lines.
  it("shows each finding with the node it concerns, retaining the count", () => {
    const warning = "QP-3: add a definition to this term.";
    const findings = [`${EX}Abbey`, `${EX}Priory`].map((iri) => ({
      ...violation(warning),
      severity: "warning" as const,
      focus: `<${iri}>`,
    }));
    const markup = text([
      { ...question("pass", "Quality", "Label checks"), kind: "shapes", findings, findingCount: 7 },
    ]);

    expect(markup).toContain("Abbey : add a definition to this term.");
    expect(markup).toContain("Priory : add a definition to this term.");
    expect(markup).not.toContain("QP-3");
    expect(markup).toContain("2 shown · 2 listed · 7 in total");
  });

  // Spec: Johannes, 3 Dec 12:05: findings the base already had never read as the change's; they are folded and counted
  // apart, as module B split them.
  it.each(["en", "de"])("lists what the change brought and folds what was already there (%s)", async (language) => {
    await i18n.changeLanguage(language);
    const entry = (iri: string) => ({
      checkId: "shapes@head",
      checkTitle: "Quality",
      finding: {
        message: "QP-3: add a definition to this term.",
        severity: "warning" as const,
        focus: `<${EX}${iri}>`,
        rule: null,
      },
    });
    const findings = ["Priory", "Abbey", "Grange"].map((iri) => entry(iri).finding);
    const result: CheckResult = {
      ...question("pass", "Quality", ""),
      kind: "shapes",
      checkId: "shapes@head",
      findings,
      findingCount: 3,
    };
    const split = new Map([
      ["shapes@head", { introduced: [entry("Priory")], preExisting: [entry("Abbey"), entry("Grange")], upstream: [] }],
    ]);

    const markup = renderToStaticMarkup(createElement(CheckResultList, { results: [result], split }));
    const folded = /<details[^>]*>.*<\/details>/su.exec(markup)?.[0] ?? "";
    const visible = markup.replace(folded, "");

    expect(visible).toContain("Priory");
    expect(visible).not.toContain("Abbey");
    expect(folded).toContain(i18n.t("reviews.checks.alreadyThere", { count: 2 }));
    expect(folded).toContain("Abbey");
    expect(folded).toContain("Grange");
    expect(markup).not.toContain(i18n.t("reviews.checks.nothingNew"));
  });

  // Spec: Sol r1 P2 witness: B placed one listed finding of two (a cut base list); the other is never hidden or
  // claimed, so the check shows its plain list.
  it("shows a check's plain list where B could not place every listed finding", () => {
    const finding = (iri: string) => ({
      message: "QP-3: add a definition to this term.",
      severity: "warning" as const,
      focus: `<${EX}${iri}>`,
      rule: null,
    });
    const result: CheckResult = {
      ...question("pass", "Quality", ""),
      kind: "shapes",
      checkId: "shapes@head",
      findings: [finding("Abbey"), finding("Grange")],
      findingCount: 4,
    };
    const split = new Map([
      [
        "shapes@head",
        {
          introduced: [],
          preExisting: [{ checkId: "shapes@head", checkTitle: "Quality", finding: finding("Abbey") }],
          upstream: [],
        },
      ],
    ]);

    const markup = splitText(result, split);

    expect(markup).toContain("Grange");
    expect(markup).not.toContain(i18n.t("reviews.checks.alreadyThere", { count: 1 }));
  });
  // Spec: Sol round 2 on Demo 1 (P3): a consolidation row relates a question to the data model's questions; its
  // pass is no query check, so the questions' count leaves it out ("1 checked" for a question nobody checked).
  it.each(["en", "de"])(
    "counts only the questions a query checked, never a consolidation's rows (%s)",
    async (language) => {
      await i18n.changeLanguage(language);
      const consolidation = {
        ...question("pass", "Which benefices did a fictional cleric hold?", "A possible duplicate."),
        consolidation: "possible_duplicate",
      };
      expect(text([consolidation])).not.toContain(
        i18n.t("reviews.checks.questionCoverage", { count: 1, checked: 1, notChecked: 0 }),
      );
      const markup = text([
        consolidation,
        question("not_checked", "Which fictional benefices fell vacant?", "No query yet."),
      ]);
      expect(markup).toContain(i18n.t("reviews.checks.questionCoverage", { count: 1, checked: 0, notChecked: 1 }));
    },
  );
  it("names the question each result answers, and how many questions were checked (H-01)", () => {
    const markup = text([
      {
        ...question("pass", "Which fictional petitions name a beneficiary?", "Gave exactly the 2 expected solutions."),
        solutionCount: 2,
      },
      question("not_checked", "Which fictional benefices fell vacant?", "No query yet, so nothing is checked."),
    ]);

    expect(markup).toContain("2 questions: 1 checked, 1 not checked.");
    expect(markup).toContain(
      "Pass Question Which fictional petitions name a beneficiary? Gave 2 results, as expected.",
    );
    expect(markup).toContain(
      `Not checked Question Which fictional benefices fell vacant? ${i18n.t("reviews.checks.summary.competency_question.not_checked")}`,
    );
    // shows no question line for a run without questions.
    {
      const consistency: CheckResult = { ...question("pass", "", "No rule fired."), kind: "consistency", title: null };

      expect(text([consistency])).not.toContain("questions:");
    }
  });

  // Spec: usability round 4 (P1, P-F): "PCQ-9" and "PCQ-10" in the Run's log are internal IDs; a question reads as
  // its sentence. The ID stays in the question's own text (its item), never on the screen.
  it("names a question by its sentence, without the ID its text starts with", async () => {
    const markup = text([
      {
        ...question("not_checked", "PCQ-9: Which fictional results came from a withdrawn item?", "Gave 0 results."),
        solutionCount: 0,
      },
      question("not_checked", "CQ-12a: Which fictional benefices fell vacant?", "Gave 0 results."),
    ]);
    expect(markup).toContain(
      `Question Which fictional results came from a withdrawn item? ${i18n.t("reviews.checks.summary.competency_question.not_checkedCounted")}`,
    );
    expect(markup).toContain("Question Which fictional benefices fell vacant?");
    expect(markup).not.toContain("PCQ-9");
    expect(markup).not.toContain("CQ-12a");
    // A readiness question too, in each language.
    for (const language of ["en", "de"]) {
      await i18n.changeLanguage(language);
      const asked = text([
        {
          ...question("pass", "CQ-8: Which fictional amount does the report state?", "Recovered its rows."),
          kind: "question",
        },
      ]);
      expect(asked).toContain("Which fictional amount does the report state?");
      expect(asked).not.toContain("CQ-8");
      expect(asked).toContain(i18n.t("reviews.checks.kinds.competency_question"));
      expect(asked).not.toContain("question: ");
      expect(asked).not.toContain(i18n.t("reviews.checks.questionCoverage", { count: 1, checked: 1, notChecked: 0 }));
    }
  });

  // Spec: usability round 6 on the b88 sandbox, P1 (4 Nov 21:30 brief, item 1): rule codes ("cax-dw", "AL-5") and full
  // IRIs showed on the check lines. A rule set reads by its name and count, its rules under "Technical details"; a
  // finding reads by its terms' names, without its shape's code.
  it("names a rule set's rules only under its technical details", () => {
    const consistency: CheckResult = {
      ...question("pass", "", "No contradiction found."),
      kind: "consistency",
      title: null,
      ruleSet: { name: "OWL 2 RL subset", rules: ["cax-dw", "prp-irp"] },
    };
    const markup = renderToStaticMarkup(createElement(CheckResultList, { results: [consistency] }));
    const folded = /<details[^>]*>.*<\/details>/su.exec(markup)?.[0] ?? "";
    const visible = markup.replace(folded, "");

    expect(visible).toContain("OWL 2 RL subset");
    expect(visible).not.toContain("cax-dw");
    expect(folded).toContain(i18n.t("reviews.curation.technical"));
    expect(folded).toContain("cax-dw, prp-irp");
  });

  it("shows a finding by its terms' names, without its shape's code or full IRIs", () => {
    const finding =
      "AL-5: term https://example.org/fictional/model#BirthImpedimentState has an exact/close mapping to reference concept http://example.org/fictional/reference/Eheliche_Geburt_Mangel but lacks trigger forms: def. natalium.";
    const markup = text([
      {
        ...question("pass", "DMW term alignment shapes", "The checked graphs conform to the shapes."),
        kind: "shapes",
        findings: [{ message: finding, severity: "warning" }],
        findingCount: 1,
      },
    ]);

    expect(markup).toContain(
      "term BirthImpedimentState has an exact/close mapping to reference concept Eheliche_Geburt_Mangel but lacks trigger forms: def. natalium.",
    );
    expect(markup).not.toContain("https://");
    expect(markup).not.toContain("AL-5");
  });

  // Spec: the orchestrator's brief of 8 Dec (walk dmw-sandbox-unchecked-head-dab340dd-a460, German shots): a German
  // reader read "No contradiction found by the OWL 2 RL subset (8 rules)." under "Prüfungen dieser Version". A check's
  // summary is worded in the reader's language from what the result states as data; the server's English sentence
  // never shows as the line itself.
  it("words a check's summary in the reader's language, not as the server's English sentence", async () => {
    await i18n.changeLanguage("de");
    const english = "No contradiction found by the OWL 2 RL subset (8 rules).";
    const consistency: CheckResult = {
      ...question("pass", "", english),
      kind: "consistency",
      checkId: "consistency",
      title: null,
      ruleSet: { name: "OWL 2 RL subset", rules: ["cax-dw"] },
    };
    const timedOut: CheckResult = {
      ...question("cannot_run", "", "The run used its 30 seconds before this check could start."),
      kind: "unsatisfiable_classes",
      checkId: "unsatisfiable_classes",
      title: null,
      cannotRunReason: "time_limit_exceeded",
    };

    const markup = renderToStaticMarkup(createElement(CheckResultList, { results: [consistency, timedOut] }));
    const visible = markup.replace(/<details[^>]*>.*?<\/details>/gsu, "").replace(/<[^>]+>/g, " ");

    expect(visible).not.toContain("No contradiction found");
    expect(visible).not.toContain("The run used its");
    expect(visible).toContain("Kein Widerspruch gefunden.");
    expect(visible).toContain(i18n.t("reviews.checks.cannotRun.time_limit_exceeded"));
    // The engine's own sentence may say more: on hover, and what stopped a check under its technical details.
    expect(markup).toContain(`title="${english}"`);
    expect(markup).toMatch(/<details[^>]*>.*The run used its 30 seconds/su);
  });

  // Spec: AUD-12 (a reasoning pass is only as wide as its rules) and Sol r1 P2 (8 Dec): a pass stored before results
  // named their rule set said "by OWL 2 RL"; worded, it keeps that scope.
  it.each(["en", "de"])("keeps a reasoning pass's scope where it names no rule set (%s)", async (language) => {
    await i18n.changeLanguage(language);
    const stored: CheckResult = {
      ...question("pass", "", "No contradiction found by OWL 2 RL."),
      kind: "consistency",
      checkId: "consistency",
      title: null,
    };
    expect(text([stored])).toContain(i18n.t("reviews.checks.summary.consistency.passWithoutRuleSet"));
    expect(i18n.t("reviews.checks.summary.consistency.passWithoutRuleSet")).toContain("OWL 2 RL");
  });

  // Spec: Sol r1 P2 (8 Dec): a tool's own check report may name its own reason (value_kinds.py CheckReportValue allows
  // extra fields); it is read, and shows the report's sentence as written, never a DMW reason it did not give; a report
  // that also names its rules keeps both.
  it.each([
    ["no rules", null, ""],
    ["its rules", { name: "Language checks", rules: ["fictional-rule"] }, "fictional-rule"],
  ])("reads a tool report with its own stop reason and %s, and shows its sentence", (_named, ruleSet, rules) => {
    const [result] = readCheckResults([
      {
        check_id: "tool-check",
        kind: "run",
        status: "cannot_run",
        summary: "Stopped after 60 s.",
        cannot_run_reason: "timeout",
        rule_set: ruleSet,
        finding_count: 0,
        findings: [],
      },
    ]);
    expect(result?.cannotRunReason).toBeNull();
    const shown = text(result === undefined ? [] : [result]);
    expect(shown.split("Stopped after 60 s.")).toHaveLength(2);
    expect(shown).toContain(rules);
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

    expect(markup).toContain(
      i18n.t("reviews.checks.questionAnswers", { count: 3, answered: 1, unanswered: 1, notRunnable: 1 }),
    );
    for (const answer of ["answered", "unanswered", "not_runnable"]) {
      expect(markup).toContain(i18n.t(`reviews.checks.answer.${answer}`));
    }
    expect(markup).not.toContain(i18n.t("reviews.checks.status.not_checked"));
  });
});

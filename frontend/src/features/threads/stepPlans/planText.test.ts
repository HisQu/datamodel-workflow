import { beforeAll, describe, expect, it } from "vitest";
import { literalType } from "../../../api/content/processTerms";
import { OPEN_DOMAIN, type PlannedInput } from "../../../api/content/stepPlans";
import i18n from "../../../i18n";
import { namesText, sourceNote, sourceText } from "./planText";

const stepName = (key: string) => ({ outline: "Outline the notes", draft: "Draft the text" })[key] ?? key;

function input(changes: Partial<PlannedInput>): PlannedInput {
  return {
    name: "feedback",
    label: "Feedback",
    description: "",
    accepts: [{ type: literalType("string"), many: false, segmentType: null, holds: [] }],
    required: true,
    source: "missing",
    value: null,
    default: null,
    wiredFrom: null,
    made: null,
    takesValue: true,
    takesItem: false, takesAnnotationSet: false,
    lineages: [],
    itemKinds: [],
    asksPerson: true,
    asksEntry: false, domain: OPEN_DOMAIN,
    ...changes,
  };
}

beforeAll(async () => {
  await i18n.changeLanguage("en");
});

describe("a planned input's source in words (Johannes, 27 Oct, point 8)", () => {
  const t = i18n.t.bind(i18n);

  it("names the step that fills a wired input when it runs, and the default it falls back to", () => {
    const pending = input({ source: "wired_pending", wiredFrom: { stepKey: "outline", part: "result" }, default: "Keep it short." });
    expect(sourceText(pending, t, stepName)).toBe("Filled by “Outline the notes” when it runs");
    expect(sourceNote(pending, t, stepName)).toBe("If it gives nothing: Keep it short.");
  });

  it("says a wired step gave nothing when its default fills the input", () => {
    const filled = input({ source: "workflow_default", value: "Keep it short.", wiredFrom: { stepKey: "draft", part: "result" } });
    expect(sourceText(filled, t, stepName)).toBe("The process schema’s default");
    expect(sourceNote(filled, t, stepName)).toBe("“Draft the text” gave nothing, so the default applies");
    expect(sourceNote(input({ source: "step_default" }), t, stepName)).toBeNull();
  });

  it("asks for a value only where one can be given; a missing binding is the Thread's", () => {
    expect(sourceText(input({ source: "missing" }), t, stepName)).toBe("Enter a value");
    expect(sourceText(input({ source: "missing", takesValue: false }), t, stepName)).toBe("Not set for this Run");
  });

  // Spec: the orchestrator, 3 Nov, 10:05 (taste round on Q1-A): a project's role reads as a real label, "Annotationsleitfaden
  // des Projekts" / "The project's annotation guideline"; a role without one keeps its key, spaced.
  it("names the project's item a step reads by its role's label", async () => {
    const guideline = input({ source: "project_item", default: { role: "annotation_guideline" } });
    const unlabelled = input({ source: "project_item", default: { role: "house_style" } });
    expect(sourceText(guideline, t, stepName)).toBe("The project's annotation guideline");
    try {
      await i18n.changeLanguage("de");
      expect(sourceText(guideline, t, stepName)).toBe("Annotationsleitfaden des Projekts");
      expect(sourceText(unlabelled, t, stepName)).toBe("house style des Projekts");
    } finally {
      await i18n.changeLanguage("en");
    }
  });

  it("joins step names", () => {
    expect(namesText(["A"], t)).toBe("A");
    expect(namesText(["A", "B", "C"], t)).toBe("A, B and C");
  });
});

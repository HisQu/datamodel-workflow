import { describe, expect, it } from "vitest";
import type { ToolInterface } from "../../../api/content/authoring/processContentDecoders";
import type {
  AgentStepDefinition,
  HumanStepDefinition,
  ToolStepDefinition,
} from "../../../api/content/authoring/stepDecoders";
import { newSelector } from "./selectorChoices";
import {
  choiceKeyFree,
  newStepDefinition,
  withChoiceRenamed,
  parameterProblem,
  placeholderNames,
  withHumanInput,
  withKind,
  withPlaceholderSource,
  withPlaceholdersOf,
  withTool,
  withToolInputSource,
} from "./stepDefinitions";

const GLOSSARY = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a";

// Spec: the designer's S2 amendment says choosing document-scoped accepted data keeps @2.
it("preserves version 2 when choosing accepted instance data", () => {
  expect(newSelector({ kind: "accepted_instance_data", version: 2 }, null, null)).toEqual({
    kind: "accepted_instance_data",
    version: 2,
  });
});

/** A fictional tool like the seed's "find candidate passages". */
const PASSAGE_TOOL: ToolInterface = {
  name: "find_passages",
  description: "Keep the passages that mention glossary terms.",
  inputs: {
    glossary: { accepts: ["item"], required: true, description: null },
    paragraphs: { accepts: ["text_units"], required: true, description: null },
    rows: { accepts: ["text_units"], required: false, description: null },
  },
  parameters: { minimum_hits: { type: "integer", minimum: 1, maximum: 10, default: 1, description: null } },
  outputs: { candidates: { kind: "text_units", description: null } },
};

function toolStep(): ToolStepDefinition {
  const step = newStepDefinition("tool", "Find passages", "Keep what mentions the glossary.");
  if (step.kind !== "tool") {
    throw new Error("expected a tool step");
  }
  return step;
}

function agentStep(): AgentStepDefinition {
  const step = newStepDefinition("agent", "Annotate");
  if (step.kind !== "agent") {
    throw new Error("expected an agent step");
  }
  return step;
}

describe("placeholderNames", () => {
  it("finds placeholders in order of first use and skips escapes", () => {
    expect(
      placeholderNames("Labels: {labels}\nText {{literal}} and {{ and {labels} then {candidates}. {Not} {x-y}"),
    ).toEqual(["labels", "candidates"]);
  });
});

describe("tool steps", () => {
  it("wires every required input of a new tool to an input slot accepting its kinds", () => {
    const step = withTool(toolStep(), "tool-id@v1", PASSAGE_TOOL);
    expect(step.tool).toBe("tool-id@v1");
    expect(step.inputs).toEqual({
      glossary: { source: "input", input: "glossary" },
      paragraphs: { source: "input", input: "paragraphs" },
    });
    expect(step.input_slots).toEqual({
      glossary: { accepts: ["item"], required: true },
      paragraphs: { accepts: ["text_units"], required: true },
    });
  });

  it("keeps sources and declared parameters when the tool changes version", () => {
    let step = withTool(toolStep(), "tool-id@v1", PASSAGE_TOOL);
    step = withToolInputSource(
      step,
      "glossary",
      { source: "selector", selector: { kind: "item", version: 1, item: { item: GLOSSARY } } },
      ["item"],
      true,
    );
    step = { ...step, parameters: { minimum_hits: 2, dropped: true } };
    const next = withTool(step, "tool-id@v2", PASSAGE_TOOL);
    expect(next.inputs["glossary"]).toEqual({
      source: "selector",
      selector: { kind: "item", version: 1, item: { item: GLOSSARY } },
    });
    expect(next.parameters).toEqual({ minimum_hits: 2 });
    // The glossary is read by a selector now: its input slot is gone.
    expect(Object.keys(next.input_slots)).toEqual(["paragraphs"]);
  });

  it("unwires an optional input and drops its slot", () => {
    let step = withToolInputSource(
      withTool(toolStep(), "t@1", PASSAGE_TOOL),
      "rows",
      { source: "input", input: "rows" },
      ["text_units"],
      false,
    );
    expect(step.input_slots["rows"]).toEqual({ accepts: ["text_units"], required: false });
    step = withToolInputSource(step, "rows", null, ["text_units"], false);
    expect(step.inputs["rows"]).toBeUndefined();
    expect(step.input_slots["rows"]).toBeUndefined();
  });

  it("checks parameter values against their declaration", () => {
    const declared = PASSAGE_TOOL.parameters["minimum_hits"];
    if (declared === undefined) {
      throw new Error("missing parameter");
    }
    expect(parameterProblem(declared, 3)).toBeNull();
    expect(parameterProblem(declared, 0)).toBe("belowMinimum");
    expect(parameterProblem(declared, 11)).toBe("aboveMaximum");
    expect(parameterProblem(declared, 2.5)).toBe("notInteger");
    expect(parameterProblem({ type: "enum", values: ["plain"], default: null, description: null }, "rich")).toBe(
      "notAllowed",
    );
    expect(parameterProblem({ type: "string", pattern: "^[a-z]+$", default: null, description: null }, "Abc")).toBe(
      "patternMismatch",
    );
  });
});

describe("agent steps", () => {
  it("follows the prompt's placeholders: new ones become text input slots, gone ones are dropped", () => {
    let step = withPlaceholdersOf(agentStep(), "Labels {labels}, passages {candidates}");
    step = withPlaceholderSource(step, "labels", {
      source: "selector",
      selector: {
        kind: "label_list",
        version: 1,
        label_list: { item: GLOSSARY },
        include_guidelines: true,
        include_examples: "matching_subject",
      },
    });
    step = withPlaceholderSource(
      step,
      "candidates",
      { source: "input", input: "candidates" },
      { accepts: ["text_units"], required: true },
    );
    expect(step.inputs).toEqual({ candidates: { accepts: ["text_units"], required: true } });

    const shorter = withPlaceholdersOf(step, "Only {labels} and {guideline}");
    expect(Object.keys(shorter.placeholders)).toEqual(["labels", "guideline"]);
    expect(shorter.placeholders["labels"]?.source).toBe("selector");
    expect(shorter.inputs).toEqual({ guideline: { accepts: ["text"], required: true } });
  });

  it("keeps name and description when the kind changes", () => {
    const human = withKind({ ...agentStep(), description: "Check it." }, "human");
    expect(human).toEqual({
      kind: "human",
      name: "Annotate",
      description: "Check it.",
      instructions: "",
      inputs: {},
      response: { kind: "text" },
    });
    // Sol 4c r1 C1: a new step's kind change keeps its name and description in every language.
    // keeps the translated name and description when the kind changes, and drops what belongs to one kind.
    {
      const translated = {
        ...agentStep(),
        translations: {
          de: {
            name: "Annotieren",
            description: "Markiert Orte.",
            instructions: "Prüfen.",
            choice_labels: { yes: "Ja" },
          },
        },
      };
      expect(withKind(translated, "human").translations).toEqual({
        de: { name: "Annotieren", description: "Markiert Orte." },
      });
    }
  });
});

describe("human steps", () => {
  it("falls back to a text answer when the reviewed input is removed", () => {
    const base = newStepDefinition("human", "Review") as HumanStepDefinition;
    let step = withHumanInput(base, "annotations", { accepts: ["annotations"], required: true });
    step = { ...step, response: { kind: "review_output", input: "annotations", comment: "optional" } };
    expect(withHumanInput(step, "annotations", null).response).toEqual({ kind: "text" });
  });

  // Sol 4c r1 C2: a key typed through another choice's key never takes that choice's labels.
  it("renames a choice only to a free key, its labels in every language moving with it", () => {
    const base = newStepDefinition("human", "Review") as HumanStepDefinition;
    const step: HumanStepDefinition = {
      ...base,
      response: {
        kind: "choice",
        options: [
          { key: "yes", label: "Yes" },
          { key: "no", label: "No" },
        ],
      },
      translations: { de: { name: "Prüfen", description: "Prüft.", choice_labels: { yes: "Ja", no: "Nein" } } },
    };

    expect(choiceKeyFree(step, 0, "no")).toBe(false);
    expect(choiceKeyFree(step, 0, "Accept")).toBe(false);
    expect(choiceKeyFree(step, 0, "accept")).toBe(true);
    const renamed = withChoiceRenamed(step, 0, "accept");
    expect(renamed.response).toEqual({
      kind: "choice",
      options: [
        { key: "accept", label: "Yes" },
        { key: "no", label: "No" },
      ],
    });
    expect(renamed.translations?.["de"]?.choice_labels).toEqual({ accept: "Ja", no: "Nein" });
  });
});

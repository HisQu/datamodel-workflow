import { beforeAll, describe, expect, it } from "vitest";
import { holdProcessTerms } from "../../../api/content/processTermWords";
import { literalType, processTerm } from "../../../api/content/processTerms";
import type { DataTypeRef } from "../../../api/content/workflowsApi";
import i18n from "../../../i18n";
import { itemKindText, stepKindText, typesHint, typesText } from "./typeWords";

const english = i18n.getFixedT("en");
const german = i18n.getFixedT("de");
const ref = (type: string, many = false): DataTypeRef => ({ type, many, segmentType: null, holds: [] });
const words = (iri: string, en: string, de: string | null = null, definition: string | null = null) => ({
  iri,
  labels: [{ text: en, language: "en" }, ...(de === null ? [] : [{ text: de, language: "de" }])],
  definitions: definition === null ? [] : [{ text: definition, language: "en" }],
});

// Fictional words in the shape of `GET /content/process-terms`: the ontology serves them, the web app keeps no copy (V23).
beforeAll(() => {
  holdProcessTerms({
    core: "dmw-process 1.0.0",
    terms: [
      words(literalType("integer"), "integer", "ganze Zahl", "A whole number."),
      words(literalType("boolean"), "boolean"),
      words(processTerm("LlmRoute"), "LLM route", "LLM-Route"),
      words(processTerm("StepDefinition"), "step definition", "Schrittdefinition"),
      words(processTerm("HumanStepDefinition"), "human step definition", "Personen-Schrittdefinition"),
    ],
    itemKinds: { step: processTerm("StepDefinition") },
    stepKinds: { human: processTerm("HumanStepDefinition") },
    stepKindAxes: {},
  });
});

describe("typesText (ADR-0032 D1, V23)", () => {
  it("names a core type by the ontology's label in the user's language, English where it has none", () => {
    const types = [ref(literalType("integer")), ref(literalType("boolean")), ref(processTerm("LlmRoute"))];
    expect(typesText(types, english)).toBe("Integer, Boolean or LLM route");
    expect(typesText(types, german)).toBe("Ganze Zahl, Boolean oder LLM-Route");
  });

  it("names a project's class by its local name in words", () => {
    expect(typesText([ref("https://example.org/fictional/reports#AnnualReport", true)], english)).toBe("Several: Annual report");
  });
});

describe("typesHint (V23)", () => {
  it("hints a type in the ontology's plain words, beside the standard's name", () => {
    expect(typesHint([ref(literalType("integer")), ref(literalType("boolean"))], english)).toBe("A whole number.");
    expect(typesHint([ref(literalType("boolean"))], english)).toBeNull();
  });
});

describe("item and step kinds (V23)", () => {
  it("names a kind by its class's label", () => {
    expect(itemKindText("step", german)).toBe("Schrittdefinition");
    expect(stepKindText("human", english)).toBe("Human step definition");
  });

  it("names a kind the ontology has no class for by its own word", () => {
    expect(itemKindText("knowledge_data", english)).toBe("Knowledge data");
  });
});

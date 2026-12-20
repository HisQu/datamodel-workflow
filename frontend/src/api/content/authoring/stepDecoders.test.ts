import { expect, it } from "vitest";
import { decodeStepDefinition } from "./stepDecoders";
import { newStepDefinition, stepContentOf } from "../../../features/processAuthoring/steps/stepDefinitions";
import { itemEditAt } from "../../../features/processAuthoring/draft/itemEdits";

// A fictional human step in the server's shape (`server/src/dmw/content/process/steps.py`).
const humanStep = (response: Record<string, unknown>) => ({
  kind: "human",
  name: "Fictional step",
  description: "",
  instructions: "",
  inputs: {},
  response,
});

// Spec: ADR-0032 D8: step edits keep lifecycle, vocabulary types and explicit declarations.
it.each(["agent", "human", "tool", "talk"] as const)(
  "keeps the whole %s step when saving a description edit",
  async (kind) => {
    const stored = {
      ...newStepDefinition(kind, "Fictional step", "Stored description."),
      lifecycle: { state: "deprecated", replaced_by: "none", reason: "Fictional reason. " },
      kind_of: "general-step@1",
      translations: {
        de: {
          name: "Fiktiver Schritt",
          description: "Gespeicherte Beschreibung.",
          input_labels: { letters: "Briefe" },
          ...(kind === "human" ? { instructions: "Prüfen Sie den Text.", choice_labels: { done: "Fertig" } } : {}),
        },
      },
      types: ["urn:fictional:SpecialStep"],
      declared_inputs: [
        {
          name: "letters",
          label: "Letters",
          description: "Fictional letters.",
          accepts: [{ type: "urn:fictional:Letter", many: true, holds: [], segment_type: null }],
          required: true,
          default: { lines: ["A", "B"] },
          parameter: { type: "string", default: "A", pattern: "^[AB]$" },
        },
      ],
      declared_outputs: [{ name: "result", produces: [{ type: "urn:fictional:Text" }] }],
    };
    const content = stepContentOf({ ...decodeStepDefinition(stored), description: "Changed description." });
    const edit = await itemEditAt("fictional-project", null, { itemId: "fictional-step", base: null }, content);
    expect(edit).toEqual({
      operation: "create",
      intent: "new",
      item_id: "fictional-step",
      content: { kind: "step", definition: { ...stored, description: "Changed description." } },
    });
  },
);

it("reads the memory steps the DMW library ships (ADR-0031 D5)", () => {
  // Spec: HumanResponse includes keep_memory and review_memory; the web app rejected both, so
  // every memory Thread and the "Keep a memory" graph failed to read their steps.
  expect(decodeStepDefinition(humanStep({ kind: "keep_memory", origin: "origin" }))).toMatchObject({
    response: { kind: "keep_memory", origin: "origin" },
  });
  expect(decodeStepDefinition(humanStep({ kind: "keep_memory" }))).toMatchObject({ response: { kind: "keep_memory" } });
  expect(decodeStepDefinition(humanStep({ kind: "review_memory", input: "memory" }))).toMatchObject({
    response: { kind: "review_memory", input: "memory" },
  });
});

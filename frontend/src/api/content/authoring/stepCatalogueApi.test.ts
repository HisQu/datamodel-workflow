import { describe, expect, it } from "vitest";
import type { ApiSchema } from "../../apiSchema";
import { decodeStepCatalogue } from "./stepCatalogueApi";

/** A small catalogue in the server's contract; the compiler checks the fixture against it. */
const CATALOGUE = {
  selectors: [
    { kind: "subject_text", versions: [{ version: 1, value_kind: "text_units" }], definition_schema: {} },
    { kind: "ontology_terms", versions: [{ version: 1, value_kind: null }, { version: 2, value_kind: "term_cards" }], definition_schema: {} },
  ],
  value_kinds: ["text", "text_units", "item", "change_set", "check_report"],
  compaction_methods: [{ method: "none", version: 1, description: "Fail when over budget.", parameters_schema: {} }],
  dmw_tools: [
    { name: "read_source_text", description: "Read the subject text.", submits: null, resource: "corpus", writes: false },
    { name: "submit_annotations", description: "Submit annotations.", submits: "annotations", resource: "step_output", writes: true },
  ],
  builtin_tools: [
    {
      reference: "builtin:run_checks@1",
      description: "Run the checks on a change set's head.",
      interface: { inputs: { change_set: { accepts: ["change_set"], required: true } }, parameters: {}, outputs: { report: "check_report" }, model_use: "none" },
    },
  ],
} satisfies ApiSchema<"StepCatalogueBody">;

describe("decodeStepCatalogue", () => {
  it("flattens selector kinds into one entry per version, with the value each gives a tool input", () => {
    const catalogue = decodeStepCatalogue(CATALOGUE);
    expect(catalogue.selectors).toEqual([
      { kind: "subject_text", version: 1, valueKind: "text_units" },
      { kind: "ontology_terms", version: 1, valueKind: null },
      { kind: "ontology_terms", version: 2, valueKind: "term_cards" },
    ]);
    expect(catalogue.dmwTools.map((tool) => [tool.name, tool.submits])).toEqual([
      ["read_source_text", null],
      ["submit_annotations", "annotations"],
    ]);
  });

  it("reads a built-in tool's interface as a tool item's", () => {
    const [runChecks] = decodeStepCatalogue(CATALOGUE).builtInTools;
    expect(runChecks?.reference).toBe("builtin:run_checks@1");
    expect(runChecks?.interface.inputs).toEqual({ change_set: { accepts: ["change_set"], required: true, description: null } });
    expect(runChecks?.interface.outputs).toEqual({ report: { kind: "check_report", description: null } });
  });

  it("rejects a value kind outside the contract", () => {
    expect(() => decodeStepCatalogue({ ...CATALOGUE, value_kinds: ["pictures"] })).toThrow();
  });
});

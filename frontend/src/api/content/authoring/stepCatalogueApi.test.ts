import { describe, expect, it } from "vitest";
import type { ApiSchema } from "../../apiSchema";
import { decodeStepCatalogue } from "./stepCatalogueApi";
import { selectorChoices } from "../../../features/processAuthoring/steps/selectorChoices";

/** A small catalogue in the server's contract; the compiler checks the fixture against it. */
const CATALOGUE = {
  selectors: [
    {
      kind: "subject_text",
      versions: [{ version: 1, value_kind: "text_units", renders_text: true }],
      definition_schema: {},
    },
    {
      kind: "ontology_terms",
      versions: [
        { version: 1, value_kind: null, renders_text: true },
        { version: 2, value_kind: "term_cards", renders_text: true },
      ],
      definition_schema: {},
    },
    {
      kind: "source_scope",
      versions: [{ version: 1, value_kind: "text_units", renders_text: false }],
      definition_schema: {},
    },
    {
      kind: "source_version",
      versions: [{ version: 1, value_kind: "source_version", renders_text: false }],
      definition_schema: {},
    },
    {
      kind: "accepted_instance_data",
      versions: [
        { version: 1, value_kind: "text_units", renders_text: false },
        { version: 2, value_kind: "text_units", renders_text: false },
      ],
      definition_schema: {},
    },
    {
      kind: "reference_vocabularies",
      versions: [{ version: 1, value_kind: "text_units", renders_text: false }],
      definition_schema: {},
    },
  ],
  value_kinds: ["text", "text_units", "item", "change_set", "check_report"],
  compaction_methods: [{ method: "none", version: 1, description: "Fail when over budget.", parameters_schema: {} }],
  dmw_tools: [
    {
      name: "read_source_text",
      title: "Read a document",
      description: "Read the subject text.",
      submits: null,
      resource: "corpus",
      writes: false,
    },
    {
      name: "submit_annotations",
      title: "Submit annotations",
      description: "Submit annotations.",
      submits: "annotations",
      resource: "step_output",
      writes: true,
    },
  ],
  builtin_tools: [
    {
      reference: "builtin:run_checks@1",
      description: "Run the checks on a change set's head.",
      interface: {
        inputs: { change_set: { accepts: ["change_set"], required: true } },
        parameters: {},
        outputs: { report: "check_report" },
        model_use: "none",
      },
    },
  ],
} satisfies ApiSchema<"StepCatalogueBody">;

describe("decodeStepCatalogue", () => {
  // Spec: S2 eligibility design offers only catalogue versions that render prompt text.
  it("leaves every tool-only selector version out of prompt placeholder choices", () => {
    const catalogue = decodeStepCatalogue(CATALOGUE);
    expect(selectorChoices(catalogue, null, null).map(({ kind, version }) => [kind, version])).toEqual([
      ["subject_text", 1],
      ["ontology_terms", 1],
      ["ontology_terms", 2],
    ]);
  });

  // Spec (rehearsal of 14 Dec, w24): a placeholder's first selector reads the document the Run works on, wherever the server lists it.
  it("offers a placeholder the Run's document text first", () => {
    const [subject, ...rest] = CATALOGUE.selectors;
    const catalogue = decodeStepCatalogue({ ...CATALOGUE, selectors: [...rest, subject] });
    expect(selectorChoices(catalogue, null, null)[0]?.kind).toBe("subject_text");
    expect(selectorChoices(catalogue, ["text_units"], null).map(({ kind }) => kind)).toEqual([
      "source_scope",
      "accepted_instance_data",
      "accepted_instance_data",
      "reference_vocabularies",
      "subject_text",
    ]);
  });

  it("flattens selector kinds into one entry per version, with the value each gives a tool input", () => {
    const catalogue = decodeStepCatalogue(CATALOGUE);
    expect(catalogue.selectors).toEqual([
      { kind: "subject_text", version: 1, valueKind: "text_units", rendersText: true },
      { kind: "ontology_terms", version: 1, valueKind: null, rendersText: true },
      { kind: "ontology_terms", version: 2, valueKind: "term_cards", rendersText: true },
      { kind: "source_scope", version: 1, valueKind: "text_units", rendersText: false },
      { kind: "source_version", version: 1, valueKind: "source_version", rendersText: false },
      { kind: "accepted_instance_data", version: 1, valueKind: "text_units", rendersText: false },
      { kind: "accepted_instance_data", version: 2, valueKind: "text_units", rendersText: false },
      { kind: "reference_vocabularies", version: 1, valueKind: "text_units", rendersText: false },
    ]);
    expect(catalogue.dmwTools.map((tool) => [tool.name, tool.submits])).toEqual([
      ["read_source_text", null],
      ["submit_annotations", "annotations"],
    ]);
  });

  it("reads a built-in tool's interface as a tool item's", () => {
    const [runChecks] = decodeStepCatalogue(CATALOGUE).builtInTools;
    expect(runChecks?.reference).toBe("builtin:run_checks@1");
    expect(runChecks?.interface.inputs).toEqual({
      change_set: { accepts: ["change_set"], required: true, description: null },
    });
    expect(runChecks?.interface.outputs).toEqual({ report: { kind: "check_report", description: null } });
  });

  it("rejects a value kind outside the contract", () => {
    expect(() => decodeStepCatalogue({ ...CATALOGUE, value_kinds: ["pictures"] })).toThrow();
  });
});

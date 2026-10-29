import { describe, expect, it } from "vitest";
import type { JsonObject } from "../../http/jsonDecoding";
import { decodeWorkflowContent } from "./processContentDecoders";

/** A fictional Workflow with every optional member the server may send set. */
const FULL_WORKFLOW: JsonObject = {
  kind: "workflow",
  name: "Fictional keep",
  description: "Keeps fictional passages.",
  structure: { kind: "sequence" },
  steps: [
    { key: "keep", role: "main", step: "step-keep@1", start: "automatic", input_bindings: {} },
    { key: "prepare", role: "input", workflow: "workflow-prepare@1" },
  ],
  exports: { kept: { from_step: "keep", part: "result" } },
  derived_from: ["workflow-older@1"],
  lifecycle: { state: "deprecated", replaced_by: "none" },
  types: ["dmwp:FictionalWorkflow"],
  declared_inputs: [{ name: "passages", label: "Passages", description: "The passages to keep.", destination: "keep.passages", required: true, accepts: [] }],
  purpose: "keep_memory",
  theme: "memories",
  translations: { de: { name: "Fiktiv festhalten", description: "Hält fiktive Textstellen fest." } },
};

describe("decodeWorkflowContent", () => {
  // The editor saves what it decoded (ADR-0032 D8): a member dropped here is lost on save.
  it("keeps every member of the Workflow, the optional ones included", () => {
    expect(decodeWorkflowContent(FULL_WORKFLOW)).toEqual(FULL_WORKFLOW);
  });
});

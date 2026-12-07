import { describe, expect, it } from "vitest";
import { JsonContractError } from "../http/jsonDecoding";
import { processVocabulary } from "../generated/processVocabulary";
import { literalType } from "./processTerms";
import { decodeStepListing, decodeWorkflowListing } from "./workflowsApi";

// A fictional body in the shape of `GET /projects/{project_id}/content/steps`.
const P = processVocabulary.namespace;
const STRING = literalType("string");
const LISTING = {
  version: "c0ffee1",
  steps: [
    {
      reference: "0192f0e2-aaaa-7000-8000-00000000000a@b10b0001",
      name: "Annotate candidate claims",
      search_text: "Annotate candidate claims\nAussagen annotieren",
      description: "Marks the claims an entry makes.",
      step_kind: "agent",
      library: null,
      inputs: [
        { name: "candidate_claims", accepts: [{ type: STRING }, { type: `${P}Annotation`, many: true }], required: true, default: null, label: "Candidate claims", description: "The claims to check." },
        { name: "guideline", accepts: [{ type: `${P}Artifact` }, { type: `${P}Segment`, segment_type: "entry" }], required: false, default: { item: "fictional-guideline" }, label: "Guideline", description: "" },
      ],
      outputs: [{ name: "result", produces: [{ type: `${P}ChangeSet`, holds: [`${P}Prompt`] }] }],
    },
    {
      reference: "0192f0e2-aaaa-7000-8000-00000000000b@b10b0002",
      name: "Review the claims",
      search_text: "Review the claims\nDie Aussagen prüfen",
      description: "",
      step_kind: "human",
      library: "fictional-dmw-library",
      inputs: [],
      outputs: [{ name: "comment", produces: [{ type: STRING }] }],
    },
  ],
};

describe("decodeStepListing", () => {

  it("refuses a step kind outside the contract", () => {
    expect(() => decodeStepListing({ ...LISTING, steps: [{ ...LISTING.steps[1], step_kind: "robot" }] })).toThrow(JsonContractError);
  });
});

describe("decodeWorkflowListing", () => {

  // Spec: ADR-0043 D1, the listing says which Workflows leave a required step for the nesting Workflow to bind.
  it("reads whether a Workflow is abstract, and refuses a listing that does not say", () => {
    const workflow = { reference: "0192f0e2-aaaa-7000-8000-00000000000e@b10b0005", name: "Develop a result", description: "", step_count: 4, reads_source_version: false, runs_in_project: false, starts_new_work: true, inputs: [], purpose: null, kind_class: `${P}Workflow`, search_text: "" };
    expect(decodeWorkflowListing({ version: "c0ffee1", workflows: [{ ...workflow, abstract: true }] }).workflows[0]?.abstract).toBe(true);
    expect(() => decodeWorkflowListing({ version: "c0ffee1", workflows: [workflow] })).toThrow(JsonContractError);
  });
});

import { describe, expect, it } from "vitest";
import { JsonContractError } from "../http/jsonDecoding";
import { decodeStepListing } from "./workflowsApi";

// A fictional body in the shape of `GET /projects/{project_id}/content/steps`.
const LISTING = {
  version: "c0ffee1",
  steps: [
    {
      reference: "0192f0e2-aaaa-7000-8000-00000000000a@b10b0001",
      name: "Annotate candidate claims",
      description: "Marks the claims an entry makes.",
      step_kind: "agent",
      library: null,
      inputs: [
        { name: "candidate_claims", kinds: ["text", "annotations"], required: true, default: null, label: "Candidate claims", description: "The claims to check.", segment_type: "entry", item_kind: null },
        { name: "guideline", kinds: ["item", "document"], required: false, default: { item: "fictional-guideline" }, label: "Guideline", description: "" },
      ],
      outputs: [{ name: "result", kind: "annotations" }],
    },
    {
      reference: "0192f0e2-aaaa-7000-8000-00000000000b@b10b0002",
      name: "Review the claims",
      description: "",
      step_kind: "human",
      library: "fictional-dmw-library",
      inputs: [],
      outputs: [{ name: "comment", kind: "text" }],
    },
  ],
};

describe("decodeStepListing", () => {
  it("reads each step with its kind, source library, typed inputs and outputs", () => {
    const listing = decodeStepListing(LISTING);
    expect(listing.version).toBe("c0ffee1");
    expect(listing.steps.map((step) => [step.name, step.stepKind, step.library])).toEqual([
      ["Annotate candidate claims", "agent", null],
      ["Review the claims", "human", "fictional-dmw-library"],
    ]);
    expect(listing.steps[0]?.inputs).toEqual([
      { name: "candidate_claims", kinds: ["text", "annotations"], required: true, defaultValue: null, label: "Candidate claims", description: "The claims to check.", segmentType: "entry", itemKind: null },
      { name: "guideline", kinds: ["item", "document"], required: false, defaultValue: { item: "fictional-guideline" }, label: "Guideline", description: "", segmentType: null, itemKind: null },
    ]);
    expect(listing.steps[0]?.outputs).toEqual([{ name: "result", kind: "annotations" }]);
  });

  it("refuses a step kind outside the contract", () => {
    expect(() => decodeStepListing({ ...LISTING, steps: [{ ...LISTING.steps[1], step_kind: "robot" }] })).toThrow(JsonContractError);
  });
});

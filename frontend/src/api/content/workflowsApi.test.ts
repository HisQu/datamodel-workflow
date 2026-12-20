import { describe, expect, it } from "vitest";
import { JsonContractError } from "../http/jsonDecoding";
import { processVocabulary } from "../generated/processVocabulary";
import { literalType, processTerm } from "./processTerms";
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
        {
          name: "candidate_claims",
          accepts: [{ type: STRING }, { type: `${P}Annotation`, many: true }],
          required: true,
          default: null,
          label: "Candidate claims",
          description: "The claims to check.",
        },
        {
          name: "guideline",
          accepts: [{ type: `${P}CuratedFile` }, { type: `${P}Segment`, segment_type: "entry" }],
          required: false,
          default: { item: "fictional-guideline" },
          label: "Guideline",
          description: "",
        },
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
  it("reads each step with its kind, source library, typed inputs and outputs", () => {
    const listing = decodeStepListing(LISTING);
    expect(listing.version).toBe("c0ffee1");
    expect(listing.steps[0]?.searchText).toContain("Aussagen annotieren");
    expect(listing.steps.map((step) => [step.name, step.stepKind, step.library])).toEqual([
      ["Annotate candidate claims", "agent", null],
      ["Review the claims", "human", "fictional-dmw-library"],
    ]);
    expect(listing.steps[0]?.inputs).toEqual([
      {
        name: "candidate_claims",
        accepts: [
          { type: STRING, many: false, segmentType: null, holds: [] },
          { type: `${P}Annotation`, many: true, segmentType: null, holds: [] },
        ],
        required: true,
        defaultValue: null,
        label: "Candidate claims",
        description: "The claims to check.",
      },
      {
        name: "guideline",
        accepts: [
          { type: `${P}CuratedFile`, many: false, segmentType: null, holds: [] },
          { type: `${P}Segment`, many: false, segmentType: "entry", holds: [] },
        ],
        required: false,
        defaultValue: { item: "fictional-guideline" },
        label: "Guideline",
        description: "",
      },
    ]);
    expect(listing.steps[0]?.outputs).toEqual([
      { name: "result", produces: [{ type: `${P}ChangeSet`, many: false, segmentType: null, holds: [`${P}Prompt`] }] },
    ]);
  });

  it("refuses a step kind outside the contract", () => {
    expect(() => decodeStepListing({ ...LISTING, steps: [{ ...LISTING.steps[1], step_kind: "robot" }] })).toThrow(
      JsonContractError,
    );
  });
});

describe("decodeWorkflowListing", () => {
  it("reads each Workflow's class and the general Workflow it is a kind of, in the shape the server sends", () => {
    const listing = decodeWorkflowListing({
      version: "c0ffee1",
      workflows: [
        {
          reference: "0192f0e2-aaaa-7000-8000-00000000000c@b10b0003",
          name: "Release the dataset",
          description: "",
          step_count: 2,
          reads_source_version: false,
          runs_in_project: true,
          abstract: false,
          lifecycle: {
            state: "retired",
            reason: "Fictional: merged.",
            replaced_by: "0192f0e2-aaaa-7000-8000-00000000000d",
          },
          starts_new_work: false,
          inputs: [],
          outputs: [
            { name: "release", produces: [{ type: `${P}Release` }] },
            { name: "page", produces: [{ type: `${P}HtmlPage`, many: true }] },
            { name: "summary", produces: [{ type: STRING }] },
          ],
          purpose: null,
          kind_class: `${P}Workflow`,
          search_text: "Fictional release",
          general_items: [
            { reference: "0192f0e2-aaaa-7000-8000-00000000000d@b10b0004", name: "Publish a dataset" },
            { reference: "0192f0e2-aaaa-7000-8000-00000000000e@b10b0005", name: "Publish" },
          ],
        },
      ],
    });
    // Spec: P-19, its class and every general Workflow it is a kind of, nearest first.
    expect([listing.workflows[0]?.kindClass, listing.workflows[0]?.generalWorkflows]).toEqual([
      processTerm("Workflow"),
      [
        { reference: "0192f0e2-aaaa-7000-8000-00000000000d@b10b0004", name: "Publish a dataset" },
        { reference: "0192f0e2-aaaa-7000-8000-00000000000e@b10b0005", name: "Publish" },
      ],
    ]);
    expect(listing.workflows[0]?.abstract).toBe(false);
    // Spec: #251, PG-6: a retired one, what replaces it, and that it starts no new Run.
    expect([listing.workflows[0]?.lifecycle, listing.workflows[0]?.startsNewWork]).toEqual([
      { state: "retired", reason: "Fictional: merged.", replacedBy: "0192f0e2-aaaa-7000-8000-00000000000d" },
      false,
    ]);
  });

  // Spec: ADR-0043 D1, the listing says which Workflows leave a required step for the nesting Workflow to bind.
  it("reads whether a Workflow is abstract, and refuses a listing that does not say", () => {
    const workflow = {
      reference: "0192f0e2-aaaa-7000-8000-00000000000e@b10b0005",
      name: "Develop a result",
      description: "",
      step_count: 4,
      reads_source_version: false,
      runs_in_project: false,
      starts_new_work: true,
      inputs: [],
      purpose: null,
      kind_class: `${P}Workflow`,
      search_text: "",
    };
    expect(
      decodeWorkflowListing({ version: "c0ffee1", workflows: [{ ...workflow, abstract: true }] }).workflows[0]
        ?.abstract,
    ).toBe(true);
    expect(() => decodeWorkflowListing({ version: "c0ffee1", workflows: [workflow] })).toThrow(JsonContractError);
  });
});

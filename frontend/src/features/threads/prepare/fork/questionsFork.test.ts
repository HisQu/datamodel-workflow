import { describe, expect, it } from "vitest";
import type { WorkflowListing } from "../../../../api/content/workflowsApi";
import type { ThreadEntry } from "../../../../api/threads/liveMessages";
import type { ForkVersions } from "../../hosting/forkVersions";
import { forkOntoQuestions, holdsReviewedAnnotations } from "./questionsFork";
import { processTerm } from "../../../../api/content/processTerms";

const QUESTIONS = "0192f0e2-aaaa-7000-8000-000000000003";

const CURRENT: ForkVersions = {
  bindings: {
    content_version: "0192f0e2-cccc-7000-8000-000000000001@c0ffee1",
    corpus_version: "0192f0e2-dddd-7000-8000-000000000001@d0c0001",
    subject: "0192f0e2-eeee-7000-8000-000000000001@e0e0001",
  },
  workflow: "0192f0e2-aaaa-7000-8000-000000000001@0001",
};

const LATEST: WorkflowListing = {
  version: "0192f0e2-cccc-7000-8000-000000000001@c0ffee2",
  workflows: [
    {
      reference: `${QUESTIONS}@0004`,
      name: "Draft competency questions",
      description: "",
      stepCount: 5,
      readsSourceVersion: false,
      runsInProject: true,
      abstract: false,
      lifecycle: { state: "active", reason: null, replacedBy: null },
      startsNewWork: true,
      inputs: [],
      purpose: "draft_questions",
      library: null,
      fromBasis: false,
      partOf: [],
      kindClass: processTerm("Workflow"),
      generalWorkflows: [],
      theme: null,
      searchText: "",
    },
  ],
};

function answer(result: unknown): ThreadEntry {
  return { number: 7, payload: { kind: "human_input", result } } as unknown as ThreadEntry;
}

describe("drafting questions from reviewed entries (D-05)", () => {
  it("is offered only at an answer that sent a reviewed annotation set", () => {
    expect(holdsReviewedAnnotations(answer({ output_kind: "annotations" }))).toBe(true);
    expect(holdsReviewedAnnotations(answer({ output_kind: "change_set" }))).toBe(false);
    expect(holdsReviewedAnnotations(answer(null))).toBe(false);
    expect(holdsReviewedAnnotations(undefined)).toBe(false);
  });

  it("forks onto the shipped questions Workflow at the newest model version, on the same entries", () => {
    expect(forkOntoQuestions(CURRENT, LATEST)).toEqual({
      bindings: { ...CURRENT.bindings, content_version: LATEST.version },
      workflow: `${QUESTIONS}@0004`,
    });
    expect(forkOntoQuestions(CURRENT, { ...LATEST, workflows: [] })).toBeNull();
  });
});

import { describe, expect, it } from "vitest";
import { ALLOWED } from "../../../api/access/decisionFixtures";
import type { WorkflowListing } from "../../../api/content/workflowsApi";
import type { ForkPreview } from "../../../api/threads/forkReads";
import {
  boundCorpusId,
  changesVersions,
  forkOntoNewest,
  keptNotesOf,
  otherCorpusVersion,
  previewStepName,
  stepOutcome,
  type ForkVersions,
} from "./forkVersions";
import { processTerm } from "../../../api/content/processTerms";

const MODELLING = "0192f0e2-aaaa-7000-8000-000000000001";
const OTHER = "0192f0e2-aaaa-7000-8000-000000000002";

const CURRENT: ForkVersions = {
  bindings: {
    content_version: "0192f0e2-cccc-7000-8000-000000000001@c0ffee1",
    corpus_version: "0192f0e2-dddd-7000-8000-000000000001@d0c0001",
    subject: "0192f0e2-eeee-7000-8000-000000000001@e0e0001",
  },
  workflow: `${MODELLING}@0001`,
};

const LATEST: WorkflowListing = {
  version: "0192f0e2-cccc-7000-8000-000000000001@c0ffee2",
  workflows: [
    {
      reference: `${OTHER}@0007`,
      name: "Other",
      description: "",
      stepCount: 1,
      readsSourceVersion: false,
      runsInProject: true,
      abstract: false,
      lifecycle: { state: "active", reason: null, replacedBy: null },
      startsNewWork: true,
      inputs: [],
      purpose: null,
      library: null,
      fromBasis: false,
      partOf: [],
      kindClass: processTerm("Workflow"),
      generalWorkflows: [],
      theme: null,
      searchText: "",
    },
    {
      reference: `${MODELLING}@0002`,
      name: "Modelling",
      description: "",
      stepCount: 6,
      readsSourceVersion: false,
      runsInProject: true,
      abstract: false,
      lifecycle: { state: "active", reason: null, replacedBy: null },
      startsNewWork: true,
      inputs: [],
      purpose: null,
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

describe("forking onto the newest versions", () => {
  it("keeps document and corpus, and takes the newest model and the same Workflow's version in it", () => {
    const chosen = forkOntoNewest(CURRENT, LATEST);

    expect(chosen).toEqual({
      bindings: { ...CURRENT.bindings, content_version: LATEST.version },
      workflow: `${MODELLING}@0002`,
    });
    expect(chosen === null ? false : changesVersions(CURRENT, chosen)).toBe(true);
    // changes nothing when the Thread is already on the newest versions.
    {
      const upToDate: ForkVersions = {
        workflow: `${MODELLING}@0002`,
        bindings: { ...CURRENT.bindings, content_version: LATEST.version },
      };

      expect(forkOntoNewest(upToDate, LATEST)).toEqual(upToDate);
      expect(changesVersions(upToDate, upToDate)).toBe(false);
    }
  });

  it("cannot follow a Workflow the newest model no longer has", () => {
    const withoutModelling = LATEST.workflows.filter((workflow) => !workflow.reference.startsWith(MODELLING));

    expect(forkOntoNewest(CURRENT, { ...LATEST, workflows: withoutModelling })).toBeNull();
  });
});

describe("forking onto another corpus version (D6)", () => {
  const NEWER_CORPUS = "0192f0e2-dddd-7000-8000-000000000001@d0c0002";

  it("offers the versions of the corpus the Thread is bound to", () => {
    expect(boundCorpusId(CURRENT)).toBe("0192f0e2-dddd-7000-8000-000000000001");
    expect(
      boundCorpusId({ ...CURRENT, bindings: { ...CURRENT.bindings, corpus_version: null, subject: null } }),
    ).toBeNull();
  });

  it("names a corpus version only when it is not the Thread's own", () => {
    expect(otherCorpusVersion(CURRENT, NEWER_CORPUS)).toBe(NEWER_CORPUS);
    expect(otherCorpusVersion(CURRENT, CURRENT.bindings.corpus_version)).toBeUndefined();
    expect(otherCorpusVersion(CURRENT, null)).toBeUndefined();
  });
});

describe("the fork preview (D37)", () => {
  const preview: ForkPreview = {
    atEntry: 9,
    workflow: `${MODELLING}@0002`,
    continueWithStep: "confirm",
    steps: [
      { stepKey: "describe", step: "describe-step@v1", state: "done", kept: true },
      { stepKey: "confirm", step: "confirm-step@v2", state: "due", kept: false },
      { stepKey: "quality_check", step: "check-step@v1", state: "not_due", kept: false },
    ],
    notes: [
      {
        stepKey: "describe",
        input: "labels",
        read: "0192f0e2-aaaa-7000-8000-000000000001@1111111111",
        now: "0192f0e2-aaaa-7000-8000-000000000001@2222222222",
      },
    ],
    decision: ALLOWED,
    permissionSource: null,
  };

  it("names which steps keep their results and which run from the fork point", () => {
    expect(preview.steps.map((step) => stepOutcome(preview, step))).toEqual(["kept", "continues", "later"]);
  });

  it("names each step as the fork's Workflow version does, never by its key (R3-02)", () => {
    // The fork's Workflow renamed `confirm` and added `quality_check`; the Thread's own names are older.
    const target = {
      byReference: new Map([
        ["confirm-step@v2", "Confirm the description twice"],
        ["check-step@v1", "Check the result"],
      ]),
      byKey: new Map([["describe", "Describe the entry"]]),
    };
    expect(preview.steps.map((step) => previewStepName(target, step))).toEqual([
      "Describe the entry",
      "Confirm the description twice",
      "Check the result",
    ]);
    expect(
      previewStepName(
        { byReference: new Map(), byKey: new Map() },
        { stepKey: "quality_check", step: "check-step@v1", state: "not_due", kept: false },
      ),
    ).toBeNull();
  });

  it("shows a kept step's note in the Thread only while it holds the kept result (R3-03)", () => {
    expect(keptNotesOf(preview.notes, "describe", "done")).toEqual(preview.notes);
    expect(keptNotesOf(preview.notes, "describe", "in_progress")).toEqual([]);
    expect(keptNotesOf(preview.notes, "confirm", "done")).toEqual([]);
  });
});

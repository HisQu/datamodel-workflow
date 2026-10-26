import { describe, expect, it } from "vitest";
import type { WorkflowListing } from "../../../api/content/workflowsApi";
import type { ForkPreview } from "../../../api/threads/threadsApi";
import { boundCorpusId, changesVersions, forkOntoNewest, otherCorpusVersion, shortVersion, stepOutcome, type ForkVersions } from "./forkVersions";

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
    { reference: `${OTHER}@0007`, name: "Other", description: "", stepCount: 1 },
    { reference: `${MODELLING}@0002`, name: "Modelling", description: "", stepCount: 6 },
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
  });

  it("cannot follow a Workflow the newest model no longer has", () => {
    const withoutModelling = LATEST.workflows.filter((workflow) => !workflow.reference.startsWith(MODELLING));

    expect(forkOntoNewest(CURRENT, { ...LATEST, workflows: withoutModelling })).toBeNull();
  });

  it("changes nothing when the Thread is already on the newest versions", () => {
    const upToDate: ForkVersions = { workflow: `${MODELLING}@0002`, bindings: { ...CURRENT.bindings, content_version: LATEST.version } };

    expect(forkOntoNewest(upToDate, LATEST)).toEqual(upToDate);
    expect(changesVersions(upToDate, upToDate)).toBe(false);
  });
});

describe("forking onto another corpus version (D6)", () => {
  const NEWER_CORPUS = "0192f0e2-dddd-7000-8000-000000000001@d0c0002";

  it("offers the versions of the corpus the Thread is bound to", () => {
    expect(boundCorpusId(CURRENT)).toBe("0192f0e2-dddd-7000-8000-000000000001");
    expect(boundCorpusId({ ...CURRENT, bindings: { ...CURRENT.bindings, corpus_version: null, subject: null } })).toBeNull();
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
    continueWithStep: "confirm",
    steps: [
      { stepKey: "describe", state: "done", kept: true },
      { stepKey: "confirm", state: "due", kept: false },
      { stepKey: "publish", state: "not_due", kept: false },
    ],
    notes: [{ stepKey: "describe", input: "labels", read: "0192f0e2-aaaa-7000-8000-000000000001@1111111111", now: "0192f0e2-aaaa-7000-8000-000000000001@2222222222" }],
  };

  it("names which steps keep their results and which run from the fork point", () => {
    expect(preview.steps.map((step) => stepOutcome(preview, step))).toEqual(["kept", "continues", "later"]);
  });

  it("shows a version by its short form", () => {
    expect(shortVersion("0192f0e2-aaaa-7000-8000-000000000001@1111111111")).toBe("11111111");
  });
});

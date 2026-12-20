import { expect, it } from "vitest";
import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import { retirementSaves, retired } from "./workflowRetirement";

const ACTIVE: WorkflowContent = {
  kind: "workflow",
  name: "Old",
  description: "",
  structure: { kind: "sequence" },
  steps: [],
  exports: {},
  derived_from: null,
};
const NEWER = "01a15806-0000-7000-8000-000000000009";

// Spec: #251 ("Alte Workflows ausmustern, mit verlinktem Ersatz") and PG-6's state machine (active → deprecated → retired,
// each step a commit checked against the version before): retiring an active Workflow saves it deprecated first, with the
// same reason and replacement (PS-8), then retired, in one change set; a deprecated one is retired at once.
it("retires an active Workflow through deprecated, with its replacement and reason", () => {
  const draft = retired(ACTIVE, NEWER, "Merged into the newer one");
  expect(draft.lifecycle).toEqual({ state: "retired", reason: "Merged into the newer one", replaced_by: NEWER });
  expect(retirementSaves(ACTIVE, draft).map((save) => save.lifecycle?.state)).toEqual(["deprecated", "retired"]);
  expect(retirementSaves(ACTIVE, draft)[0]?.lifecycle).toEqual({
    state: "deprecated",
    reason: "Merged into the newer one",
    replaced_by: NEWER,
  });
  const deprecated = { ...ACTIVE, lifecycle: { state: "deprecated" as const, reason: "Old", replaced_by: "none" } };
  expect(retirementSaves(deprecated, retired(deprecated, "none", "Old")).map((save) => save.lifecycle?.state)).toEqual([
    "retired",
  ]);
  // Any other draft is one save.
  expect(retirementSaves(ACTIVE, { ...ACTIVE, name: "Renamed" })).toEqual([{ ...ACTIVE, name: "Renamed" }]);
});

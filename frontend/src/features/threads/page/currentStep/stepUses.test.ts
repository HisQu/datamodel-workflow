import { expect, it } from "vitest";
import { ANNOTATE_AND_MODEL, fixtureCatalogue, fixtureWorkflow, PREPARE_SUBJECT } from "../../../workflows/model/processFixtures";
import { stepsInWorkflow } from "./stepUses";

const steps = stepsInWorkflow({ workflow: fixtureWorkflow(ANNOTATE_AND_MODEL), catalogue: fixtureCatalogue() });

it("keys steps by progress key, with their own key in the Workflow that pins them", () => {
  const expand = steps.get("prepare_subject.expand");
  expect(expand?.stepKey).toBe("expand");
  expect(expand?.inWorkflow).toBe(PREPARE_SUBJECT);
  expect(steps.get("annotate")?.inWorkflow).toBe(ANNOTATE_AND_MODEL);
});

it("resolves a slot fed through a sub-workflow's export to the step inside that makes it", () => {
  expect(steps.get("annotate")?.producers).toEqual({ expanded: { fromStep: "prepare_subject.expand", part: "expanded" } });
  expect(steps.get("propose")?.producers).toEqual({
    annotations: { fromStep: "annotate", part: "result" },
    decision: { fromStep: "review_annotations", part: "result" },
  });
});

import { describe, expect, it } from "vitest";
import type { StepPlan } from "../../../api/content/stepPlans";
import { draftWithDefault, draftWithStepRoute, needsRoutes } from "./startRouteDraft";

const DEFAULT = { kind: "agent", agent_id: "codex", model_id: null } as const;
const OWN = { kind: "agent", agent_id: "codex", model_id: "fictional-small" } as const;


describe("the LLMs a start chooses (F106, TR-A2-04)", () => {
  it("chooses LLMs only for a Workflow with an agent step", () => {
    const step = (runsWith: boolean) => ({ stepKey: "s", runsWith: runsWith ? { routeType: "LlmRoute", requirements: [] } : null }) as unknown as StepPlan;

    expect(needsRoutes([step(false), step(true)])).toBe(true);
    expect(needsRoutes([step(false)])).toBe(false);
  });

  // Spec: Sol S3: nothing the person chose is dropped unasked; the step's row says when the PC doesn't offer it.
  it("keeps a step's own LLM when the default changes, on any PC, until the person takes it off", () => {
    const draft = draftWithStepRoute({ connectorId: "pc-a", route: DEFAULT, stepRoutes: {} }, "tag", OWN);

    expect(draftWithDefault(draft, { connectorId: "pc-a", route: OWN }).stepRoutes).toEqual({ tag: OWN });
    expect(draftWithDefault(draft, { connectorId: "pc-b", route: DEFAULT }).stepRoutes).toEqual({ tag: OWN });
    expect(draftWithStepRoute(draft, "tag", null).stepRoutes).toEqual({});
  });
});

import { expect, it } from "vitest";
import { workflowEventKey } from "./workflowEventWords";
import type { WorkflowEventPayload } from "../../../api/threads/liveMessages";

// ADR-0047 D3 (the orchestrator, 19 Nov 19:41): a review the outline takes up is deferred, not
// skipped, in its log line as in its state; a skip of any other step still reads skipped.
it("words a skip of a step the Run shows as deferred as deferred, and any other skip as skipped", () => {
  const skip: WorkflowEventPayload = { kind: "workflow_event", event: "skipped", step_key: "review", workflow: null };
  expect(workflowEventKey(skip, false, true)).toBe("deferred");
  expect(workflowEventKey(skip, true, true)).toBe("deferred");
  expect(workflowEventKey(skip, false, false)).toBe("skipped");
  expect(workflowEventKey(skip, true, false)).toBe("skippedOnTheWay");
});

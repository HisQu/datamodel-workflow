import { expect, it } from "vitest";
import { ALLOWED, refused } from "../../../api/access/decisionFixtures";
import { releaseStartDecision } from "./releasePermission";

// Spec: Johannes, 12 Nov 10:38 (todo 3.1.2): a Run whose first step its starter cannot answer
// says so before it starts. A Workflow that gives a release asks releasing of its person steps.
it("refuses the start of a releasing Workflow to whoever may not release, and nothing else", () => {
  const refusal = refused({ needs: "release", holders: [], deciders: [], canRequest: false }, "fictional-project");
  expect(releaseStartDecision(refusal, true)).toBe(refusal);
  expect(releaseStartDecision(refusal, false)).toBeNull();
  expect(releaseStartDecision(ALLOWED, true)).toBeNull();
});

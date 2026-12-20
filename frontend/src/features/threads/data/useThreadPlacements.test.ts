import { expect, it } from "vitest";
import type { SettledRun } from "../../../api/threads/placementsApi";
import type { UiError } from "../../../errors/uiError";
import { settleFailures } from "./useThreadPlacements";

const refusal: UiError = { kind: "unexpected", cause: new Error("fictional refusal") };

// Spec: WEB-1 (the orchestrator, 20 Dec) on Johannes's 1 Dec 13:07 and 15 Dec words: module C's one Settle says per Run
// what it did. A Run it refused, and one it settled but could not end, are each named; a settled or ended one is not.
// A refused end is never dropped (it used to be swallowed in the browser).
it("names each Run the Settle refused or settled without ending, in order", () => {
  const settled: readonly SettledRun[] = [
    { threadId: "run-a", outcome: "settled", problem: null },
    { threadId: "run-b", outcome: "end_refused", problem: refusal },
    { threadId: "run-c", outcome: "ended", problem: null },
    { threadId: "run-d", outcome: "refused", problem: refusal },
  ];
  expect(settleFailures(settled)).toEqual([
    { threadId: "run-b", outcome: "end_refused", error: refusal },
    { threadId: "run-d", outcome: "refused", error: refusal },
  ]);
});

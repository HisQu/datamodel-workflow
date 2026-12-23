import { expect, it } from "vitest";
import { transitionSubmission, type SubmissionState } from "./useSubmission";

const failure: SubmissionState = { status: "failed", error: { kind: "serverUnreachable" } };

// Spec: SubmissionHandle.reset: "Forget a failure once what was sent has changed". A caller resets on every edit, as the
// project name field does on each key; with no failure to forget, nothing changes. 19 Dec: renaming a project crashed
// at the first key ("Something went wrong in the app"), since reset was allowed only from a failure.
it.each<SubmissionState>([{ status: "idle" }, { status: "submitting" }, { status: "succeeded" }])(
  "reset from $status keeps the state",
  (state) => {
    expect(transitionSubmission(state, { type: "reset" })).toBe(state);
  },
);

it("reset forgets a failure", () => {
  expect(transitionSubmission(failure, { type: "reset" })).toEqual({ status: "idle" });
});

// @vitest-environment happy-dom
// Spec: SubmissionHandle.submit: an action's signal "aborts once the component unmounts, so an action's later steps
// can stop for a person who left" (#335 review B2: an accepted invitation's late answer signed in after the person
// had left the page). The 111 callers that take no signal run and settle as before.
import { act, createElement, StrictMode, useEffect } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it } from "vitest";
import { useSubmission, type SubmissionHandle } from "./useSubmission";

let container: HTMLDivElement;
let root: Root;
let handle: SubmissionHandle | null = null;

/** Hands each render's handle out after it commits, as a caller's event handler would hold it. */
function Harness({ onHandle }: { onHandle: (submission: SubmissionHandle) => void }) {
  const submission = useSubmission();
  useEffect(() => {
    onHandle(submission);
  });
  return null;
}

const keep = (submission: SubmissionHandle) => {
  handle = submission;
};

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(() => {
  container.remove();
  handle = null;
});

function mount(strict: boolean) {
  act(() => {
    const harness = createElement(Harness, { onHandle: keep });
    root.render(strict ? createElement(StrictMode, null, harness) : harness);
  });
  if (handle === null) throw new Error("The hook did not render");
  return handle;
}

it("aborts a running action's signal when its component unmounts", () => {
  let held: AbortSignal | null = null;
  mount(false).submit((unmounted) => {
    held = unmounted;
    return new Promise<void>(() => undefined);
  });
  expect(held).not.toBeNull();
  expect((held as AbortSignal | null)?.aborted).toBe(false);
  act(() => {
    root.unmount();
  });
  expect((held as AbortSignal | null)?.aborted).toBe(true);
});

it("gives the next submission a live signal after a development remount", () => {
  let held: AbortSignal | null = null;
  mount(true).submit((unmounted) => {
    held = unmounted;
    return Promise.resolve();
  });
  expect((held as AbortSignal | null)?.aborted).toBe(false);
  act(() => {
    root.unmount();
  });
});

it.each([
  { outcome: "succeeded", action: () => Promise.resolve() },
  { outcome: "failed", action: () => Promise.reject(new Error("fictional refusal")) },
])("settles an action that takes no signal as $outcome, as before", async ({ outcome, action }) => {
  const submission = mount(false);
  await act(async () => {
    await submission.run(action);
  });
  expect(handle?.state.status).toBe(outcome);
  act(() => {
    root.unmount();
  });
});

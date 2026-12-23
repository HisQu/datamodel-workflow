// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import type { PreparedWorkflow } from "../../../api/content/stepPlans";
import type { ThreadBindings } from "../../../api/threads/liveMessages";
import { prepareStart, readStepPlans } from "../../../api/threads/threadsApi";
import { TYPING_PAUSE_MILLISECONDS } from "../../../shared/loading/afterTypingPause";
import { DRAFT_PLAN_DEADLINE_MS, useDraftStepPlan } from "../page/currentStep/useDraftStepPlan";
import { preparedWorkflow } from "../prepare/preparedFixtures";
import { usePreparedStart } from "../prepare/run/usePreparedStart";

vi.mock("../../../api/threads/threadsApi", () => ({ prepareStart: vi.fn(), readStepPlans: vi.fn() }));

// Spec: ADR-0032 D7: both plans follow the current draft; a cancelled request can never replace it.
it("keeps the latest start and step plans when an older transport answers despite cancellation", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.useFakeTimers();
  const host = document.createElement("div");
  const root = createRoot(host);
  let first: (value: PreparedWorkflow) => void = () => undefined;
  let second: (value: PreparedWorkflow) => void = () => undefined;
  const old = new Promise<PreparedWorkflow>((resolve) => {
    first = resolve;
  });
  const latest = new Promise<PreparedWorkflow>((resolve) => {
    second = resolve;
  });
  vi.mocked(prepareStart).mockImplementation(({ inputValues }) => (inputValues["note"] === "a" ? old : latest));
  vi.mocked(readStepPlans).mockImplementation((_thread, draft) =>
    (draft?.values["note"] === "a" ? old : latest).then((plan) =>
      plan.steps.map((step) => ({ ...step, runsWith: null })),
    ),
  );
  const bindings: ThreadBindings = {
    content_version: "project@version",
    corpus_version: null,
    source_version: null,
    subject: null,
  };
  function Plans({ values }: { values: Readonly<Record<string, unknown>> }) {
    const start = usePreparedStart({ projectId: "project", workflow: "wf@1", bindings, values });
    const step = useDraftStepPlan("thread", "step", values, 1);
    return createElement(
      "output",
      null,
      JSON.stringify({ start: start.status === "loaded" ? start.value.ready : null, step: step.plan?.ready ?? null }),
    );
  }
  const render = async (note: string) => {
    await act(async () => {
      root.render(createElement(Plans, { values: { note } }));
      await Promise.resolve();
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS);
    });
  };
  try {
    await render("a");
    await render("b");
    const ready = preparedWorkflow("step");
    await act(async () => {
      second(ready);
      await Promise.resolve();
    });
    expect(host.textContent).toBe('{"start":true,"step":true}');
    await act(async () => {
      first({ ...ready, ready: false, steps: ready.steps.map((step) => ({ ...step, ready: false })) });
      await Promise.resolve();
    });
    expect(host.textContent).toBe('{"start":true,"step":true}');
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    vi.useRealTimers();
    vi.unstubAllGlobals();
  }
});

// Spec: the #230/#231 review of 25 Nov, R2-01: a plan read that fails, or doesn't answer within its deadline, says
// so instead of staying pending, and the person reads the same values again; the answer then clears the failure.
it("fails a step plan read that errs or stalls, and reads the same values again when asked", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.useFakeTimers();
  const host = document.createElement("div");
  const root = createRoot(host);
  const ready = preparedWorkflow("step");
  let calls = 0;
  vi.mocked(readStepPlans).mockImplementation(() => {
    calls += 1;
    if (calls === 1) return Promise.reject(new Error("fictional outage"));
    if (calls === 2) return new Promise(() => undefined);
    return Promise.resolve(ready.steps.map((step) => ({ ...step, runsWith: null })));
  });
  let retry: () => void = () => undefined;
  const values = { note: "a" };
  function Plan() {
    const step = useDraftStepPlan("thread", "step", values, 1);
    retry = step.retry;
    return createElement(
      "output",
      null,
      JSON.stringify({ failed: step.failed !== null, ready: step.plan?.ready ?? null }),
    );
  }
  try {
    await act(async () => {
      root.render(createElement(Plan));
      await Promise.resolve();
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS);
    });
    expect(host.textContent).toBe('{"failed":true,"ready":null}');

    await act(async () => {
      retry();
      await Promise.resolve();
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS);
    });
    expect(host.textContent).toBe('{"failed":false,"ready":null}');
    await act(async () => {
      await vi.advanceTimersByTimeAsync(DRAFT_PLAN_DEADLINE_MS);
    });
    expect(host.textContent).toBe('{"failed":true,"ready":null}');

    await act(async () => {
      retry();
      await Promise.resolve();
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS);
    });
    expect(host.textContent).toBe('{"failed":false,"ready":true}');
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    vi.useRealTimers();
    vi.unstubAllGlobals();
  }
});

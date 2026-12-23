// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../../../i18n";
import { useStepPlans } from "./useStepPlans";

const readStepPlans = vi.fn();
vi.mock("../../../../api/threads/threadsApi", () => ({
  readStepPlans: (...args: unknown[]) => readStepPlans(...args) as unknown,
}));

let container: HTMLDivElement;
let root: Root;

/** What the plans read says, and its retry as a button, as a step shows them. */
function Probe({ revision = "r1", entries = 12 }: { revision?: string; entries?: number }) {
  const { plans, failed, retry } = useStepPlans("thread-1", revision, true);
  return createElement(
    "button",
    { type: "button", onClick: retry, "data-entries": entries },
    `${failed === null ? "read" : "failed"}:${[...plans.keys()].join(",")}`,
  );
}

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  readStepPlans.mockReset();
  container = document.createElement("div");
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  vi.unstubAllGlobals();
});

// Spec: usability audit A3-11 (the orchestrator's run-recovery brief, 26 Nov): a failed read of the step plans says
// why, and the person reads them again, rather than the step waiting on plans that never come.
it("says the step plans couldn't be read, and reads them again on retry", async () => {
  readStepPlans.mockRejectedValueOnce(new TypeError("Failed to fetch"));
  await act(async () => {
    root.render(createElement(Probe));
    await Promise.resolve();
  });
  expect(container.textContent).toBe("failed:");
  readStepPlans.mockResolvedValueOnce([{ stepKey: "review" }]);
  await act(async () => {
    container.querySelector("button")?.click();
    await Promise.resolve();
  });
  expect(readStepPlans).toHaveBeenCalledTimes(2);
  expect(container.textContent).toBe("read:review");
});

// Spec: M4 P3 (the orchestrator's design, 3 Dec, design note §1): the plans are read again when module C's plan revision
// moves, not for each entry the log receives while it stays.
it("reads the step plans again only when the plan revision moves", async () => {
  readStepPlans.mockResolvedValue([{ stepKey: "review" }]);
  await act(async () => {
    root.render(createElement(Probe, { revision: "r1", entries: 12 }));
    await Promise.resolve();
  });
  await act(async () => {
    root.render(createElement(Probe, { revision: "r1", entries: 13 }));
    await Promise.resolve();
  });
  expect(readStepPlans).toHaveBeenCalledTimes(1);
  await act(async () => {
    root.render(createElement(Probe, { revision: "r2", entries: 14 }));
    await Promise.resolve();
  });
  expect(readStepPlans).toHaveBeenCalledTimes(2);
});

// Spec: M4 P3, Sol r1 P2-2: the server words the plans in the reader's language, so a change of language reads them
// again although the revision stays.
it("reads the step plans again in the reader's new language", async () => {
  readStepPlans.mockResolvedValue([{ stepKey: "review" }]);
  await act(async () => {
    await i18n.changeLanguage("de");
  });
  await act(async () => {
    root.render(createElement(Probe, { revision: "r1" }));
    await Promise.resolve();
  });
  await act(async () => {
    await i18n.changeLanguage("en");
  });
  expect(readStepPlans).toHaveBeenCalledTimes(2);
});

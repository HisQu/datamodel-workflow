// @vitest-environment happy-dom
// Spec: Run-history hill climb, round 1 (4 Nov, Sol 5/10, change C2; Johannes 21:52: "how the inputs and outputs are
// defined and what data is present at a given step"): a step's result that the current step shows read only "Zum
// aktuellen Schritt ↓". It says what it is at a glance beside that link, such as "3 Aussagen".
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";
import type { StepOutputPayload } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { StepOutputBody } from "./TurnEntries";

const context = vi.hoisted(() => ({
  threadId: "fictional-thread",
  overview: { projectId: "fictional-project", viewer: { actions: [] }, projection: {} },
  outputsInStep: new Set<number>([9]),
  requestInStep: 12,
  currentStep: { current: null },
  changeSetReviewAt: () => null,
  changeSetOutputAt: () => null,
}));
vi.mock("../page/threadPageContext", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  useThreadContext: () => context,
}));

const statement = { subject: "s", predicate: "p", object: "o" };
const EXTRACTED = {
  kind: "step_output",
  turn_id: "turn-extract",
  part: "result",
  output: { output_kind: "instance_data", statements: [statement, statement, statement], documents: [] },
} as unknown as StepOutputPayload;

let host: HTMLDivElement;
let root: Root;

beforeAll(async () => {
  await i18n.changeLanguage("de");
});
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  host.remove();
});

it("says what a result the current step shows is, beside the link to it", async () => {
  await act(async () => {
    root.render(createElement(MemoryRouter, null, createElement(StepOutputBody, { payload: EXTRACTED, entry: 9 })));
    await Promise.resolve();
  });

  expect(host.textContent).toContain("3 Aussagen");
  expect(host.querySelector("button")?.textContent).toBe(i18n.t("threads.current.goTo"));
});

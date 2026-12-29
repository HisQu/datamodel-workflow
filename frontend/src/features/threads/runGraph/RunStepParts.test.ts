// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { PromptPart } from "../../../api/threads/promptPartsApi";
import type { ThreadStepPlan } from "../../../api/threads/threadsApi";
import i18n from "../../../i18n";
import RunStepParts from "./RunStepParts";

/**
 * Spec: a part of a step's prompt that cannot be filled says why, as its run would (F148), on the run graph as in the
 * Run view; only a part that waits for its input says it is not filled yet. Fictional data only.
 */

const PART: PromptPart = {
  name: "note",
  source: "input",
  selectorKind: null,
  input: "note",
  text: null,
  referencesRead: [],
  referencesShown: [],
  problem: null,
};
const REFUSED: PromptPart = {
  ...PART,
  name: "earlier",
  source: "selector",
  selectorKind: "earlier_results",
  input: null,
  problem: {
    code: "invalid_value",
    title: "Invalid value",
    status: 422,
    detail: "Refused.",
    details: { reason: "earlier_results_unavailable" },
  },
};
const PLAN: ThreadStepPlan = {
  stepKey: "extract",
  name: "Extract",
  stepKind: "agent",
  ready: true,
  waitsFor: [],
  reasons: [],
  inputs: [],
  asked: [],
  prompt: null,
  llmRequirements: null,
  needsPerson: false,
  usesLlm: true,
  runsWith: null,
};
vi.mock("../stepPlans/usePromptParts", () => ({ usePromptParts: () => ({ prompt: null, parts: [PART, REFUSED] }) }));

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
});
afterEach(() => {
  vi.unstubAllGlobals();
});

it.each(["en", "de"])("says why a part is refused, apart from one that waits: %s", async (language) => {
  await i18n.changeLanguage(language);
  const container = document.createElement("div");
  const root = createRoot(container);
  act(() => {
    root.render(
      createElement(RunStepParts, {
        threadId: "run",
        projectId: "project",
        plan: PLAN,
        beforeItRuns: true,
        lastEntryNumber: 1,
      }),
    );
  });

  const [waiting, refused] = [...container.querySelectorAll("li")].map((line) => line.textContent);
  const notFilled = i18n.t("threads.plan.parts.notFilled");
  expect(waiting).toContain(notFilled);
  expect(refused).not.toContain(notFilled);
  expect(refused).toContain(i18n.t("errors.problem.invalid_value.reasons.earlier_results_unavailable.title"));
  act(() => {
    root.unmount();
  });
});

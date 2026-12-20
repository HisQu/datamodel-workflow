// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { AgentStepDefinition } from "../../../api/content/authoring/stepDecoders";
import { newStepDefinition } from "./stepDefinitions";
import StepLimitsFields from "./StepLimitsFields";

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));

const STEP = newStepDefinition("agent", "Extract") as AgentStepDefinition;

let root: Root;
let container: HTMLDivElement;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
  vi.unstubAllGlobals();
});

async function type(field: HTMLInputElement | undefined, value: string) {
  if (field === undefined) throw new Error("no such field");
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field, value);
    field.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
}

// Spec: threads.md T-3c, editor gaps (PRV-122): a user sets an agent step's own limits,
// its turn's time limit among them, in the step's form. All three or none: none leaves the installation's defaults.
describe("an agent step's own limits", () => {
  it("sets the step's limits once all three are whole numbers, and goes back to the defaults when all are cleared", async () => {
    const drafts: AgentStepDefinition[] = [];
    await act(async () => {
      root.render(
        createElement(StepLimitsFields, {
          step: STEP,
          onChange: (next: AgentStepDefinition) => {
            drafts.push(next);
          },
        }),
      );
      await Promise.resolve();
    });
    const [timeout, rounds, runs] = [...container.querySelectorAll("input")];

    await type(timeout, "3600");
    await type(rounds, "80");
    expect(drafts).toEqual([]);
    expect(container.textContent).toContain("authoring.step.agent.limitsPartial");

    await type(runs, "0");
    expect(drafts.at(-1)?.limits).toEqual({ timeout_seconds: 3600, maximum_tool_rounds: 80, maximum_tool_runs: 0 });

    await type(timeout, "");
    await type(rounds, "");
    await type(runs, "");
    expect(drafts.at(-1)?.limits).toBeNull();
  });

  // Sol review at 68ec54ebf, P2: the form never saves limits other than the fields show, so it is told while they are
  // incomplete, also after valid ones, and saves nothing until they are whole again.
  it("tells the form while the limits are incomplete, also after valid ones were set", async () => {
    const incomplete: boolean[] = [];
    const limited: AgentStepDefinition = {
      ...STEP,
      limits: { timeout_seconds: 900, maximum_tool_rounds: 12, maximum_tool_runs: 0 },
    };
    await act(async () => {
      root.render(
        createElement(StepLimitsFields, {
          step: limited,
          onChange: () => undefined,
          onIncomplete: (value: boolean) => {
            incomplete.push(value);
          },
        }),
      );
      await Promise.resolve();
    });
    const [, rounds] = [...container.querySelectorAll("input")];

    await type(rounds, "");
    expect(incomplete.at(-1)).toBe(true);
    expect(container.textContent).toContain("authoring.step.agent.limitsPartial");
    await type(rounds, "20");
    expect(incomplete.at(-1)).toBe(false);
  });
});

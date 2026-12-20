// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { HumanStepDefinition } from "../../../api/content/authoring/stepDecoders";
import type { AuthoringOptions } from "../draft/authoringOptions";
import HumanStepFields from "./HumanStepFields";
import { newStepDefinition } from "./stepDefinitions";

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));

const OPTIONS: AuthoringOptions = {
  projectId: "fictional-project",
  items: [],
  mainVersion: null,
  catalogue: { status: "failed", error: { kind: "serverUnreachable" } },
  talkSteps: { status: "loaded", value: [] },
};
const STEP: HumanStepDefinition = {
  ...(newStepDefinition("human", "Review") as HumanStepDefinition),
  response: {
    kind: "choice",
    options: [
      { key: "yes", label: "Yes" },
      { key: "no", label: "No" },
    ],
  },
  translations: { de: { name: "Prüfen", description: "Prüft.", choice_labels: { yes: "Ja", no: "Nein" } } },
};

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

async function type(field: HTMLInputElement, value: string) {
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field, value);
    field.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
}

describe("a person step's choice keys (WD-1+3 4c, Sol r1 C2, r2 C6)", () => {
  it("puts a typed free key into the draft at once, its labels with it, and holds back another choice's key", async () => {
    const drafts: HumanStepDefinition[] = [];
    await act(async () => {
      root.render(
        createElement(HumanStepFields, {
          step: STEP,
          options: OPTIONS,
          check: { status: "checking" },
          onChange: (next: HumanStepDefinition) => {
            drafts.push(next);
          },
        }),
      );
      await Promise.resolve();
    });
    const [firstKey] = [
      ...container.querySelectorAll<HTMLInputElement>('input[aria-label="authoring.step.human.optionKey"]'),
    ];
    if (firstKey === undefined) throw new Error("Missing the first choice's key");

    await type(firstKey, "no");
    expect(drafts).toEqual([]);
    expect(firstKey.getAttribute("aria-invalid")).toBe("true");

    await type(firstKey, "accept");
    expect(drafts.at(-1)?.response).toEqual({
      kind: "choice",
      options: [
        { key: "accept", label: "Yes" },
        { key: "no", label: "No" },
      ],
    });
    expect(drafts.at(-1)?.translations?.["de"]?.choice_labels).toEqual({ accept: "Ja", no: "Nein" });
  });
});

// Spec: the brief of 4 Nov for Johannes's 06:59 words, "the same flexibility to add an optional review step at any point":
// a "Review output" response offers Talk with the agent; on, it pins the talk step the project's library offers; off, it has none.
describe("Talk with the agent on a person step's review (F105)", () => {
  const TALK = { reference: "fictional-talk-step@b1", name: "Fictional talk" };
  const WITH_TALK: AuthoringOptions = { ...OPTIONS, talkSteps: { status: "loaded", value: [TALK] } };
  const REVIEW: HumanStepDefinition = {
    ...STEP,
    inputs: { annotations: { accepts: ["annotations"], required: true } },
    response: { kind: "review_output", input: "annotations", comment: "optional" },
  };

  async function show(step: HumanStepDefinition, onChange: (next: HumanStepDefinition) => void = () => undefined) {
    await act(async () => {
      root.render(
        createElement(HumanStepFields, { step, options: WITH_TALK, check: { status: "checking" }, onChange }),
      );
      await Promise.resolve();
    });
  }
  function talkBox(): HTMLInputElement | undefined {
    const label = [...container.querySelectorAll("label")].find(
      (candidate) => candidate.textContent === "authoring.step.human.talk",
    );
    return label?.querySelector<HTMLInputElement>('input[type="checkbox"]') ?? undefined;
  }
  async function click(box: HTMLInputElement) {
    await act(async () => {
      box.click();
      await Promise.resolve();
    });
  }

  it("pins the offered talk step when turned on, and leaves no talk when turned off", async () => {
    const drafts: HumanStepDefinition[] = [];
    await show(REVIEW, (next) => {
      drafts.push(next);
    });
    const off = talkBox();
    if (off === undefined) throw new Error("Missing the Talk choice");
    expect(off.checked).toBe(false);
    await click(off);
    const on = drafts.at(-1);
    expect(on?.response).toStrictEqual({
      kind: "review_output",
      input: "annotations",
      comment: "optional",
      talk: "fictional-talk-step@b1",
    });

    if (on === undefined) throw new Error("No draft");
    await show(on, (next) => {
      drafts.push(next);
    });
    const box = talkBox();
    if (box === undefined) throw new Error("Missing the Talk choice");
    await click(box);
    expect(drafts.at(-1)?.response).toStrictEqual({ kind: "review_output", input: "annotations", comment: "optional" });
    // opens a review that already offers a talk with Talk on.
    await show({
      ...REVIEW,
      response: { kind: "review_output", input: "annotations", comment: "optional", talk: "fictional-talk-step@a0" },
    });
    expect(talkBox()?.checked).toBe(true);
  });

  it("offers Talk only for a review of an input", async () => {
    await show({ ...REVIEW, response: { kind: "text" } });
    expect(talkBox()).toBeUndefined();
    await show({ ...REVIEW, response: { kind: "choice", options: [{ key: "yes", label: "Yes" }] } });
    expect(talkBox()).toBeUndefined();
    await show(REVIEW);
    expect(talkBox()).toBeDefined();
  });
});

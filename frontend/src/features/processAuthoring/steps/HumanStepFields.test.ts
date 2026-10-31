// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { HumanStepDefinition } from "../../../api/content/authoring/stepDecoders";
import type { AuthoringOptions } from "../draft/authoringOptions";
import HumanStepFields from "./HumanStepFields";
import { newStepDefinition } from "./stepDefinitions";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }) }));

const OPTIONS: AuthoringOptions = { projectId: "fictional-project", items: [], mainVersion: null, catalogue: { status: "failed", error: { kind: "serverUnreachable" } } };
const STEP: HumanStepDefinition = {
  ...(newStepDefinition("human", "Review") as HumanStepDefinition),
  response: { kind: "choice", options: [{ key: "yes", label: "Yes" }, { key: "no", label: "No" }] },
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
  await act(async () => { root.unmount(); await Promise.resolve(); });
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
      root.render(createElement(HumanStepFields, { step: STEP, options: OPTIONS, check: { status: "checking" }, onChange: (next: HumanStepDefinition) => { drafts.push(next); } }));
      await Promise.resolve();
    });
    const [firstKey] = [...container.querySelectorAll<HTMLInputElement>('input[aria-label="authoring.step.human.optionKey"]')];
    if (firstKey === undefined) throw new Error("Missing the first choice's key");

    await type(firstKey, "no");
    expect(drafts).toEqual([]);
    expect(firstKey.getAttribute("aria-invalid")).toBe("true");

    await type(firstKey, "accept");
    expect(drafts.at(-1)?.response).toEqual({ kind: "choice", options: [{ key: "accept", label: "Yes" }, { key: "no", label: "No" }] });
    expect(drafts.at(-1)?.translations?.["de"]?.choice_labels).toEqual({ accept: "Ja", no: "Nein" });
  });
});

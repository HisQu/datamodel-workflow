// @vitest-environment happy-dom
// Spec: F164 (Johannes, 13:02: "when i click im aktuellen Shritt anzeigen …, where do these links lead … its
// confusing"; decided 14:30) and IM-THREAD "Moving through the Run page": the log's link to the current step says
// where it leads, "Zum aktuellen Schritt ↓" (the step is below the log: the downward cue, theme
// `app-link-cue-down`), and following it moves keyboard focus to the current step.
import { act, createElement, createRef } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it } from "vitest";
import i18n from "../../../../i18n";
import { ThreadContext, type ThreadContextValue } from "../threadPageContext";
import CurrentStepLink, { type CurrentStepLinkPurpose } from "./CurrentStepLink";

let container: HTMLDivElement;
let root: Root;
let step: HTMLElement;

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  container = document.createElement("div");
  step = document.createElement("section");
  step.scrollIntoView = () => undefined;
  document.body.append(container, step);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
  step.remove();
});

async function render(purpose: CurrentStepLinkPurpose, language: string): Promise<HTMLButtonElement> {
  await i18n.changeLanguage(language);
  const currentStep = createRef<HTMLElement>();
  (currentStep as { current: HTMLElement | null }).current = step;
  const context = { currentStep } as unknown as ThreadContextValue;
  await act(async () => { root.render(createElement(ThreadContext.Provider, { value: context }, createElement(CurrentStepLink, { purpose }))); await Promise.resolve(); });
  const link = container.querySelector("button");
  if (link === null) throw new Error("no link");
  return link;
}

it("says it leads down to the current step, in German and English", async () => {
  const german = await render("look", "de");
  expect(german.textContent).toBe("Zum aktuellen Schritt");
  expect(german.classList.contains("app-link-cue-down")).toBe(true);

  const english = await render("answer", "en");
  expect(english.textContent).toBe("Answer in the current step");
  expect(english.classList.contains("app-link-cue-down")).toBe(true);
});

it("moves keyboard focus to the current step", async () => {
  const link = await render("look", "en");
  await act(async () => { link.click(); await Promise.resolve(); });
  expect(document.activeElement).toBe(step);
});

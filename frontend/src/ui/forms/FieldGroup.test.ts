// @vitest-environment happy-dom
// Spec: IM-RULES and P-C (details on demand): a group of choices with an explanation is named
// by its legend alone; the explanation is the hint mark's description, not part of the name
// screen readers announce for the group (Rules taste round 1, finding 1).
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it } from "vitest";
import i18n from "../../i18n";
import FieldGroup from "./FieldGroup";

const EXPLANATION = "A release makes the accepted results the next version of the dataset.";
let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
});

it("names a group by its legend alone and keeps the explanation as its mark's description", async () => {
  const option = createElement("input", { type: "checkbox", "aria-label": "reader" });
  await act(async () => {
    root.render(
      createElement(FieldGroup, { legend: "Who may make releases", explanation: EXPLANATION, children: option }),
    );
    await Promise.resolve();
  });
  const group = container.querySelector("fieldset");
  expect(document.getElementById(group?.getAttribute("aria-labelledby") ?? "")?.textContent).toBe(
    "Who may make releases",
  );
  const mark = group?.querySelector("button");
  expect(mark?.getAttribute("aria-label")).toBe("About Who may make releases");
  expect(document.getElementById(mark?.getAttribute("aria-describedby") ?? "")?.textContent).toBe(EXPLANATION);
});

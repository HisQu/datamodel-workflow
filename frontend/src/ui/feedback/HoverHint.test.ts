// @vitest-environment happy-dom
// Spec: IM-RULES: hints are subtle, on hover or focus, the same everywhere; P-C: details on
// demand. A setting's explanation is off the page until its mark is hovered or focused, and
// screen readers hear it as the mark's description.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it } from "vitest";
import i18n from "../../i18n";
import HoverHint from "./HoverHint";

const EXPLANATION = "Members of these groups run their agents on the server's keys.";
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

it("names the setting it explains, says it to screen readers, and shows it only on focus", async () => {
  await act(async () => {
    root.render(createElement(HoverHint, { name: "Server keys", children: EXPLANATION }));
    await Promise.resolve();
  });
  const mark = container.querySelector("button");
  expect(mark?.getAttribute("aria-label")).toBe("About Server keys");
  expect(document.getElementById(mark?.getAttribute("aria-describedby") ?? "")?.textContent).toBe(EXPLANATION);
  expect(document.querySelector(".app-tooltip")).toBeNull();

  await act(async () => {
    mark?.focus();
    await Promise.resolve();
  });
  expect(document.querySelector(".app-tooltip")?.textContent).toBe(EXPLANATION);
});

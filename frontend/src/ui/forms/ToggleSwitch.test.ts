// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import { refused } from "../../api/access/decisionFixtures";
import i18n from "../../i18n";
import ToggleSwitch from "./ToggleSwitch";

// Spec: P-B, P-C and C-B27 (the same class as a refused segment): a switch refused for the person says why on keyboard
// focus and to screen readers, as every unavailable control does, and a press changes nothing.
it("keeps a refused switch focusable, says why on focus, and doesn't flip it", async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const container = document.createElement("div");
  document.body.append(container);
  const root = createRoot(container);
  const onChange = vi.fn();
  try {
    await act(async () => {
      root.render(
        createElement(ToggleSwitch, { checked: true, label: "Stop before agent steps", onChange, requires: refused() }),
      );
      await Promise.resolve();
    });
    const toggle = container.querySelector<HTMLButtonElement>('[role="switch"]');
    expect(toggle?.disabled).toBe(false);
    expect(toggle?.getAttribute("aria-disabled")).toBe("true");
    expect(toggle?.getAttribute("aria-checked")).toBe("true");
    expect(toggle?.getAttribute("aria-label")).toBe("Stop before agent steps");
    await act(async () => {
      toggle?.focus();
      await Promise.resolve();
    });
    const reason = document.querySelector(".app-anchored-tooltip")?.textContent ?? "";
    expect(reason).not.toBe("");
    expect(document.getElementById(toggle?.getAttribute("aria-describedby") ?? "")?.textContent).toBe(reason);
    await act(async () => {
      toggle?.click();
      await Promise.resolve();
    });
    expect(onChange).not.toHaveBeenCalled();
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    container.remove();
  }
});

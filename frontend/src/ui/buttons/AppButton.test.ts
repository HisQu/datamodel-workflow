// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import AppButton from "./AppButton";

/** An unavailable action stays visible and says why: on hover, on focus and to screen readers (P-B, F107). */

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  host.remove();
  vi.unstubAllGlobals();
});

it("keeps an unavailable button focusable, describes it by its reason, shows the reason on focus and hover, and ignores a press", () => {
  const pressed = vi.fn();
  act(() => {
    root.render(createElement(AppButton, { onClick: pressed, unavailable: "Fictional reason" }, "Act"));
  });
  const button = host.querySelector("button");
  expect(button?.disabled).toBe(false);
  expect(button?.getAttribute("aria-disabled")).toBe("true");
  expect(document.getElementById(button?.getAttribute("aria-describedby") ?? "")?.textContent).toBe("Fictional reason");

  act(() => {
    button?.focus();
  });
  expect(document.querySelector(".app-anchored-tooltip")?.textContent).toBe("Fictional reason");
  act(() => {
    button?.blur();
  });
  expect(document.querySelector(".app-anchored-tooltip")).toBeNull();
  act(() => {
    button?.dispatchEvent(new MouseEvent("mouseover", { bubbles: true }));
  });
  expect(document.querySelector(".app-anchored-tooltip")?.textContent).toBe("Fictional reason");

  act(() => {
    button?.click();
  });
  expect(pressed).not.toHaveBeenCalled();
});

it("stays focusable and says why when its caller also disables it (W-22)", () => {
  act(() => {
    root.render(createElement(AppButton, { disabled: true, unavailable: "Fictional reason" }, "Run"));
  });
  const button = host.querySelector("button");
  expect(button?.disabled).toBe(false);
  expect(document.querySelector(".app-anchored-tooltip")).toBeNull();
  act(() => {
    button?.focus();
  });
  expect(document.querySelector(".app-anchored-tooltip")?.textContent).toBe("Fictional reason");
});

it("acts as before without a reason", () => {
  const pressed = vi.fn();
  act(() => {
    root.render(createElement(AppButton, { onClick: pressed }, "Act"));
  });
  const button = host.querySelector("button");
  expect(button?.hasAttribute("aria-disabled")).toBe(false);
  expect(button?.hasAttribute("aria-describedby")).toBe(false);
  act(() => {
    button?.click();
  });
  expect(pressed).toHaveBeenCalledOnce();
});

it("doesn't submit its form while unavailable (Sol r1 S2)", () => {
  const submitted = vi.fn((event: Event) => {
    event.preventDefault();
  });
  act(() => {
    root.render(
      createElement(
        "form",
        { onSubmit: submitted },
        createElement(AppButton, { type: "submit", unavailable: "Fictional reason" }, "Send"),
      ),
    );
  });
  act(() => {
    host.querySelector("button")?.click();
  });
  expect(submitted).not.toHaveBeenCalled();
});

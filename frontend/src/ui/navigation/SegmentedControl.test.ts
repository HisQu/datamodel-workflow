// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import "../../i18n";
import SegmentedControl from "./SegmentedControl";

// Spec: IM-RULES "hints are subtle, on hover or focus, the same everywhere" and H-22 (28 Oct): an option's hint
// shows on keyboard focus too, in the app's one tooltip; a native title shows on hover only (Sol r1 S2 on the
// Data model page's term kinds).
it("shows an option's hint when it gets keyboard focus, in the shared tooltip", async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const container = document.createElement("div");
  document.body.append(container);
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(createElement(SegmentedControl<string>, {
        label: "Kind of entity",
        selected: "classes",
        onSelect: vi.fn(),
        options: [{ key: "classes", label: "Classes" }, { key: "data", label: "Data properties", title: "Values a thing has, such as a date or a name" }],
      }));
      await Promise.resolve();
    });
    const data = [...container.querySelectorAll("button")].find((button) => button.textContent === "Data properties");
    await act(async () => { data?.focus(); await Promise.resolve(); });
    expect(document.querySelector(".app-anchored-tooltip")?.textContent).toBe("Values a thing has, such as a date or a name");
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    container.remove();
  }
});

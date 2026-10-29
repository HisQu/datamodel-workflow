// @vitest-environment happy-dom
import i18n from "i18next";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, it, vi } from "vitest";
import { useLoad } from "./useLoad";

afterEach(() => { vi.unstubAllGlobals(); });

// Spec: P-21 (Sol German names S1): requests carry the person's language, so a pane reads its data again when the
// language changes, keeping the current value in view until the new one arrives.
it("reads the data again when the person's language changes", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const load = vi.fn(() => Promise.resolve("fictional"));
  const shown: string[] = [];
  function Pane() {
    const { state } = useLoad(load);
    shown.push(state.status);
    return null;
  }
  const container = document.createElement("div");
  const root = createRoot(container);
  await act(async () => { root.render(createElement(Pane)); await Promise.resolve(); });
  expect(load).toHaveBeenCalledTimes(1);
  await act(async () => { i18n.emit("languageChanged", "de"); await Promise.resolve(); });
  expect(load).toHaveBeenCalledTimes(2);
  expect(shown.at(-1)).toBe("loaded");
  await act(async () => { root.unmount(); await Promise.resolve(); });
});

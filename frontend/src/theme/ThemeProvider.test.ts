// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import ThemeProvider from "./ThemeProvider";
import { THEME_STORAGE_KEY } from "./themeTypes";

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  window.localStorage.setItem(THEME_STORAGE_KEY, "light");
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

const changedInAnotherTab = (key: string, newValue: string) => new StorageEvent("storage", { key, newValue });

// Spec: web-app.md WA-6: a help tab follows the app's theme, also when it changes in another tab.
describe("the theme across tabs", () => {
  it("shows a theme chosen in another tab", async () => {
    await act(async () => {
      root.render(createElement(ThemeProvider, null, null));
      await Promise.resolve();
    });
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
    await act(async () => {
      window.dispatchEvent(changedInAnotherTab(THEME_STORAGE_KEY, "dark"));
      await Promise.resolve();
    });
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
  });
});

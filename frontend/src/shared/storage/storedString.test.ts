// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { setStoredString, useStoredString } from "./storedString";

const KEY = "dmw.test.storedString";
let host: HTMLDivElement;
let root: Root;

function Reader() {
  return createElement("p", null, useStoredString(KEY) ?? "none");
}

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  window.localStorage.clear();
  host = document.createElement("div");
  root = createRoot(host);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
});

// Spec: local storage is a convenience (storedString.ts): with Sol S2 (2 Nov), a choice set while the
// browser refuses to store it still reaches every view of this page, as the split pane's width did
// before it shared the store; another window's change still arrives.
it("passes a choice to every view even when the browser refuses to store it, and follows other windows", async () => {
  await act(async () => {
    root.render(createElement("div", null, createElement(Reader), createElement(Reader)));
    await Promise.resolve();
  });
  const refused = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
    throw new Error("quota");
  });
  await act(async () => {
    setStoredString(KEY, "320");
    await Promise.resolve();
  });
  expect([...host.querySelectorAll("p")].map((reader) => reader.textContent)).toEqual(["320", "320"]);

  refused.mockRestore();
  window.localStorage.setItem(KEY, "480");
  await act(async () => {
    window.dispatchEvent(new StorageEvent("storage", { key: KEY, newValue: "480" }));
    await Promise.resolve();
  });
  expect([...host.querySelectorAll("p")].map((reader) => reader.textContent)).toEqual(["480", "480"]);
});

// Spec: Sol S3 (2 Nov): another window's change counts even while no view here reads the key, so a
// sidebar opened again shows that window's width, not the one this page set before it closed.
it("follows another window's change made while no view here reads the key", async () => {
  await act(async () => {
    root.render(createElement(Reader));
    await Promise.resolve();
  });
  await act(async () => {
    setStoredString(KEY, "320");
    await Promise.resolve();
  });
  act(() => {
    root.unmount();
  });

  window.localStorage.setItem(KEY, "480");
  window.dispatchEvent(new StorageEvent("storage", { key: KEY, newValue: "480" }));
  root = createRoot(host);
  await act(async () => {
    root.render(createElement(Reader));
    await Promise.resolve();
  });
  expect(host.querySelector("p")?.textContent).toBe("480");
});

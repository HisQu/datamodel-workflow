// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../i18n";
import NewerBuildNotice from "./NewerBuildNotice";

// Spec: F164 item 3 (decided 4 Nov 14:30): an open tab learns that a newer version is deployed and offers to reload;
// the brief: one quiet line with a "Neu laden" button, no explanation (IM-RULES), and no check more often than about
// once a minute. Whether the served build is newer is appBuild's rule (F89, appBuild.test.ts); here it is the seam.
const appBuild = vi.hoisted(() => {
  const listeners: (() => void)[] = [];
  return {
    listeners,
    servedBuildIsNewer: vi.fn(() => Promise.resolve(false)),
    onNewerBuild: vi.fn((listener: () => void) => {
      listeners.push(listener);
      return () => undefined;
    }),
  };
});
vi.mock("./appBuild", () => ({ servedBuildIsNewer: appBuild.servedBuildIsNewer, onNewerBuild: appBuild.onNewerBuild }));

let host: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  vi.useFakeTimers();
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  appBuild.servedBuildIsNewer.mockClear();
  appBuild.listeners.length = 0;
  await i18n.changeLanguage("de");
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  await act(async () => {
    root.render(createElement(NewerBuildNotice));
    await Promise.resolve();
  });
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  host.remove();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

it("shows one quiet line, the update and a reload button, once a newer build is found", async () => {
  expect(host.textContent).toBe("");
  const reload = vi.fn();
  vi.stubGlobal("location", { reload });
  await act(async () => {
    for (const listener of appBuild.listeners) listener();
    await Promise.resolve();
  });
  const line = host.querySelector("[role=status]");
  expect(line?.textContent).toBe(`${i18n.t("errors.appOutdated.title")}${i18n.t("connection.reload")}`);
  expect(i18n.t("connection.reload")).toBe("Neu laden");
  const button = line?.querySelector("button");
  await act(async () => {
    button?.click();
    await Promise.resolve();
  });
  expect(reload).toHaveBeenCalledTimes(1);
});

it("looks again when the tab gets the focus back, at most once a minute", async () => {
  expect(appBuild.servedBuildIsNewer).toHaveBeenCalledTimes(1);
  await act(async () => {
    vi.advanceTimersByTime(10_000);
    window.dispatchEvent(new Event("focus"));
    await Promise.resolve();
  });
  expect(appBuild.servedBuildIsNewer).toHaveBeenCalledTimes(1);
  await act(async () => {
    vi.advanceTimersByTime(55_000);
    window.dispatchEvent(new Event("focus"));
    await Promise.resolve();
  });
  expect(appBuild.servedBuildIsNewer).toHaveBeenCalledTimes(2);
});
